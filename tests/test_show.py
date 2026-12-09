"""Console view tests: python -m unittest discover -s tests"""
import contextlib
import io
import json
import os
import re
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

import show  # noqa: E402
from core import i18n, widgets  # noqa: E402

NOW = 1_800_000_000


def _view(width=60, show_details=False, color=False, language='en'):
    return show.View(show.Style(color), show.Numbers(language), width, show_details)


def _row(label, value, deltas, good=None, unit='', spark=None, hint=''):
    return widgets.metric(label, value, deltas=deltas, good=good, unit=unit, spark=spark, hint=hint)


def _snapshot(name='shop', sections=(), generated=NOW - 3600):
    return {'generated': generated, 'project': name, 'ref': 'origin/main', 'language': 'en',
            'head': {'sha': 'abc1234', 'date': ''}, 'took': 1.5, 'sections': list(sections)}


def _section(title, *items, error=None):
    return {'id': title.lower(), 'title': title, 'order': 10, 'took': 0.1, 'error': error, 'widgets': list(items)}


class NumbersTest(unittest.TestCase):
    def test_english_groups_thousands_and_keeps_one_decimal(self):
        numbers = show.Numbers('en')

        self.assertEqual(numbers.fmt(1234567), '1,234,567')
        self.assertEqual(numbers.fmt(12.25, '%'), '12.3%')
        self.assertEqual(numbers.fmt(3.0), '3')

    def test_russian_groups_from_five_digits_with_comma_decimal(self):
        numbers = show.Numbers('ru')

        self.assertEqual(numbers.fmt(7163), '7163')
        self.assertEqual(numbers.fmt(849691), '849 691')
        self.assertEqual(numbers.fmt(9.2, '%'), '9,2%')

    def test_signed_uses_the_minus_sign_and_no_sign_for_zero(self):
        numbers = show.Numbers('en')

        self.assertEqual(numbers.signed(-1500), '−1,500')
        self.assertEqual(numbers.signed(2, '%'), '+2%')
        self.assertEqual(numbers.signed(0), '0')


class WidgetsViewTest(unittest.TestCase):
    def test_rows_align_numbers_right_and_cut_long_labels(self):
        widget = widgets.rows([_row('commits 7d', 30, [-39, 4]), _row('a very long label ' * 4, 1234, [None, 0])])

        lines = _view(width=40).rows(widget)

        self.assertEqual([len(line) for line in lines], [40, 40, 40])
        self.assertTrue(lines[0].endswith('now      24h       7d'))
        self.assertTrue(lines[1].startswith('commits 7d') and lines[1].endswith('30      −39       +4'))
        self.assertTrue(lines[2].endswith('…  1,234        —        0'))

    def test_details_print_the_tooltip_hint_trend_and_pace(self):
        row = _row('god classes', 10, [0, -1], good='down', spark=[14, 13, 12, 11, 10], hint='30d: −4')

        lines = _view(show_details=True).rows(widgets.rows([row]))

        self.assertEqual([line.strip() for line in lines[2:]],
                         ['30d: −4', 'weekly (4 wk): 14 → 13 → 12 → 11 → 10',
                          'pace: −1 per week · zero in ~10 wk', 'better when lower'])

    def test_heatmap_sums_bands_and_bars_show_unit_and_note(self):
        cells = [[1] * 24, [0] * 24]
        heatmap = _view().heatmap(widgets.heatmap(['Mo', 'Tu'], [str(hour) for hour in range(24)], cells))
        bars = _view(width=20).bars(widgets.bars([('core', 81.5, 'hint')], unit='%', note='modules'))

        self.assertEqual(heatmap[0].split(), ['0–4', '4–8', '8–12', '12–16', '16–20', '20–24'])
        self.assertEqual(heatmap[1].split(), ['Mo', '4', '4', '4', '4', '4', '4'])
        self.assertEqual(bars, ['core           81.5%', '# modules'])

    def test_text_tones_become_ansi_colours_only_when_colour_is_on(self):
        widget = widgets.text(widgets.line('worse', 'bad'), 'plain')

        self.assertEqual(_view().text(widget), ['worse', 'plain'])
        self.assertEqual(_view(color=True).text(widget), ['\033[91mworse\033[0m', 'plain'])

    def test_unknown_widget_type_is_a_red_line_not_a_crash(self):
        self.assertEqual(_view().widget({'type': 'pie'}), ['unknown widget: pie'])


class SummaryTest(unittest.TestCase):
    def test_changes_split_by_good_direction_and_sorted_by_relative_size(self):
        rows = widgets.rows([_row('tests', 110, [0, 10], good='up'), _row('todo', 4, [0, 2], good='down'),
                             _row('lines', 5000, [0, 100]), _row('fixed', 3, [0, -3], good='down')])

        better, worse = show.summarize([_section('Q', rows)])

        self.assertEqual([change['row']['label'] for change in better], ['fixed', 'tests'])
        self.assertEqual([change['row']['label'] for change in worse], ['todo'])

    def test_summary_without_changes_says_so(self):
        self.assertEqual(show.summary_lines(_view(), [], []), ['SUMMARY', 'no changes'])


class PagesTest(unittest.TestCase):
    def tearDown(self):
        i18n.set_language('en')

    def test_project_page_has_header_summary_sections_and_footer(self):
        data = _snapshot(sections=[_section('FILES', widgets.rows([_row('test files', 5, [0, 1], good='up')]))])

        lines = show.project_lines(data, _view(), NOW)

        self.assertEqual(lines[0], 'shop:main$ repo-pulse --today')
        self.assertTrue(lines[1].startswith('better 1  worse 0  '))
        self.assertTrue(any(line.startswith('FILES') and line.endswith('0.1s') for line in lines))
        self.assertEqual(lines[-1], 'origin/main @ abc1234 · 1.5s · 1 sections')

    def test_old_data_is_marked_stale_and_errors_are_counted(self):
        data = _snapshot(generated=NOW - 27 * 3600,
                         sections=[_section('BROKEN', widgets.text(widgets.line('ERROR: boom', 'bad')), error='boom')])

        status = show.project_lines(data, _view(), NOW)[1]

        self.assertIn('errors 1', status)
        self.assertTrue(status.endswith(' stale'))

    def test_every_console_text_is_translated_to_russian(self):
        with open(os.path.join(HERE, 'show.py'), encoding='utf-8') as file:
            texts = set(re.findall(r"\bt\('([^']+)'", file.read()))
        texts |= {'better when higher', 'better when lower'}

        missing = sorted(texts - set(i18n.table('ru')))

        self.assertEqual(missing, [])


class MainTest(unittest.TestCase):
    def tearDown(self):
        i18n.set_language('en')

    def _run(self, directory, *arguments):
        output, errors = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            code = show.main(['--data-dir', directory, '--color', 'never', '--width', '60', *arguments], now=NOW)
        return code, output.getvalue(), errors.getvalue()

    def _write(self, directory, slug, data):
        os.makedirs(os.path.join(directory, slug))
        with open(os.path.join(directory, slug, 'latest.json'), 'w', encoding='utf-8') as file:
            json.dump(data, file)

    def test_one_project_is_shown_directly_and_more_give_the_list(self):
        with tempfile.TemporaryDirectory() as directory:
            self._write(directory, 'shop', _snapshot('Shop', generated=NOW - 100))
            single = self._run(directory)
            self._write(directory, 'blog', _snapshot('Blog', generated=NOW - 50))
            listing = self._run(directory)
            by_name = self._run(directory, 'shop')
            last = self._run(directory, '--last')

        self.assertTrue(single[1].startswith('Shop:main$'))
        self.assertIn('PROJECTS', listing[1])
        self.assertEqual([line.split()[0] for line in listing[1].splitlines()[3:5]], ['blog', 'shop'])
        self.assertTrue(by_name[1].startswith('Shop:main$'))
        self.assertTrue(last[1].startswith('Blog:main$'))

    def test_unknown_project_and_missing_data_exit_with_2(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(self._run(directory)[0], 2)
            self._write(directory, 'shop', _snapshot())
            code, _, errors = self._run(directory, 'nope')

        self.assertEqual(code, 2)
        self.assertIn('unknown project nope (available: shop)', errors)


if __name__ == '__main__':
    unittest.main()
