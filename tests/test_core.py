"""Core contract tests: python -m unittest discover -s tests"""
import datetime
import json
import os
import re
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import history, i18n, packs, plugins, project, widgets  # noqa: E402
from core.context import POINTS, Context, Series  # noqa: E402
from core.paths import Paths  # noqa: E402
from core.tools import Tools  # noqa: E402

ACME_RULES = [
    {'after': 'acme', 'skip': ['shop', 'unit'], 'depth': 2, 'prefix': 'java:', 'empty': '(root)'},
    {'after': 'pages', 'requires': 'js', 'depth': 1, 'prefix': 'js:', 'empty': 'pages'},
    {'after': 'modules', 'depth': 1, 'prefix': 'web:'},
    {'regex': '^shop-web/web/([^/]+)/', 'label': 'web:{1}'},
]


def _paths(**modules):
    return project.load(None, {}).paths if not modules else Paths(project.DEFAULTS['paths'], modules)


class PathsTest(unittest.TestCase):
    def test_after_rule_drops_skipped_segments_and_takes_depth(self):
        path = 'shop-web/src/java/com/acme/shop/web/controllers/orders/OrderController.java'

        self.assertEqual(_paths(rules=ACME_RULES).module_of(path), 'java:web/controllers')

    def test_after_rule_empty_label_and_test_prefix(self):
        path = 'core/src/test/com/acme/unit/RootTest.java'

        self.assertEqual(_paths(rules=ACME_RULES).module_of(path), 'test:java:(root)')

    def test_requires_and_fall_through_to_next_rules(self):
        paths = _paths(rules=ACME_RULES)

        self.assertEqual(paths.module_of('shop-web/web/js/pages/cart/cart.js'), 'js:cart')
        self.assertEqual(paths.module_of('shop-web/web/modules/cart/x.xhtml'), 'web:cart')
        self.assertEqual(paths.module_of('shop-web/web/modules/x.xhtml'), 'web:modules')  # nothing after: regex rule

    def test_fallback_is_first_folders(self):
        paths = _paths(rules=[], depth=1)

        self.assertEqual(paths.module_of('backend/api/routes.py'), 'backend')
        self.assertEqual(paths.module_of('setup.py'), '(root)')

    def test_default_fallback_skips_build_folders_and_package_root(self):
        paths = _paths()

        self.assertEqual(paths.module_of('src/main/java/com/acme/shop/orders/Order.java'), 'shop/orders')
        self.assertEqual(paths.module_of('core/src/main/java/org/acme/core/Util.java'), 'core/core')
        self.assertEqual(paths.module_of('core/src/test/java/org/acme/core/UtilTest.java'), 'test:core/core')
        self.assertEqual(paths.module_of('packages/ui/src/button.ts'), 'packages/ui')
        self.assertEqual(paths.module_of('src/flask/app.py'), 'flask')
        self.assertEqual(paths.module_of('com/acme/A.java'), 'com/acme')  # no skipped folder before: kept
        self.assertEqual(paths.module_of('src/x.py'), 'src')  # nothing left: plain folders

    def test_default_classification_is_generic(self):
        paths = _paths()

        self.assertTrue(paths.is_test('src/app/cart.spec.ts'))
        self.assertTrue(paths.is_test('tests/test_cart.py'))
        self.assertTrue(paths.is_vendor('web/node_modules/x/index.js'))
        self.assertFalse(paths.is_code('docs/guide/x.py'))
        self.assertFalse(paths.is_code('web/vendor/lib.js'))
        self.assertTrue(paths.is_code('backend/api/routes.py'))


class ProjectTest(unittest.TestCase):
    def _config(self, directory, body):
        path = os.path.join(directory, 'project.json')
        with open(path, 'w', encoding='utf-8') as file:
            file.write(body if isinstance(body, str) else json.dumps(body))
        return path

    def test_defaults_without_file_and_cli_override(self):
        loaded = project.load(None, {'repo': 'some/where', 'ref': None})

        self.assertEqual(loaded.ref, 'HEAD')
        self.assertEqual(loaded.name, 'where')
        self.assertEqual(loaded.commits['bug_types'], ['fix'])

    def test_file_merges_with_defaults_and_resolves_repo_from_its_folder(self):
        with tempfile.TemporaryDirectory() as directory:
            loaded = project.load(self._config(directory, {'repo': 'repo', 'commits': {'bug_types': ['BUG']},
                                                          'options': {'quality': {'god_class_lines': 900}}}))

            self.assertEqual(loaded.repo, os.path.join(directory, 'repo'))
        self.assertEqual(loaded.commits['bug_types'], ['BUG'])
        self.assertEqual(loaded.commits['pull_request'], project.DEFAULTS['commits']['pull_request'])
        self.assertEqual(loaded.option('quality', 'god_class_lines', 2000), 900)
        self.assertEqual(loaded.option('quality', 'missing', 7), 7)

    def test_task_and_type_regexes_come_from_config(self):
        loaded = project.load(None, {})

        self.assertEqual(loaded.type_re.match('fix(ui): button').group(1), 'fix')
        self.assertEqual(loaded.task_re.findall('feat: ABC-12 and XY2-7'), ['ABC-12', 'XY2-7'])

    def test_plugin_folders_resolve_from_config_folder_and_slug_is_safe(self):
        with tempfile.TemporaryDirectory() as directory:
            os.makedirs(os.path.join(directory, 'plugins'))
            loaded = project.load(self._config(directory, {'name': 'My Shop/API', 'plugins': ['plugins'],
                                                          'packs': ['java'], 'disable': ['80_heatmap']}))

            self.assertEqual(loaded.plugins, [os.path.join(directory, 'plugins')])
        self.assertEqual((loaded.packs, loaded.disable, loaded.slug), (['java'], ['80_heatmap'], 'my-shop-api'))

    def test_config_errors_are_reported(self):
        cases = [{'colour': 1}, {'paths': {'tests': 'x'}}, {'commits': {'type': '^no group'}},
                 {'commits': {'task': '('}}, {'modules': {'rules': [{'regex': 'x'}]}}, '[1]', '{broken',
                 {'plugins': ['no-such-folder']}, {'packs': 'java'}]
        with tempfile.TemporaryDirectory() as directory:
            for body in cases:
                with self.subTest(body=body), self.assertRaises(project.ConfigError):
                    project.load(self._config(directory, body))


class I18nTest(unittest.TestCase):
    def tearDown(self):
        i18n.set_language('en')

    def test_english_is_the_source_and_placeholders_are_filled(self):
        i18n.set_language('en')

        self.assertEqual(i18n.t('{count} commits', count=3), '3 commits')

    def test_translation_and_fallback_to_english(self):
        i18n.set_language('ru')

        self.assertEqual(i18n.t('{count} commits', count=3), '3 коммитов')
        self.assertEqual(i18n.t('not translated yet'), 'not translated yet')
        self.assertEqual(widgets.rows([])['columns'], ['24ч', '7д'])

    def test_unknown_language_is_reported(self):
        with self.assertRaisesRegex(ValueError, 'unknown language: xx'):
            i18n.set_language('xx')

    def test_every_placeholder_survives_in_the_russian_file(self):
        for english, russian in i18n.table('ru').items():
            self.assertEqual(sorted(re.findall(r'\{(\w+)\}', english)), sorted(re.findall(r'\{(\w+)\}', russian)),
                             english)


class PacksTest(unittest.TestCase):
    def test_auto_picks_packs_whose_detect_rule_matches(self):
        with tempfile.TemporaryDirectory() as root:
            for name, rule in (('java', {'extensions': ['.java'], 'min_files': 2}), ('go', {'extensions': ['.go']}),
                               ('manual', None)):
                os.makedirs(os.path.join(root, name))
                if rule:
                    with open(os.path.join(root, name, 'detect.json'), 'w', encoding='utf-8') as file:
                        json.dump(rule, file)
            files = ['a/A.java', 'a/B.java', 'vendor/x.go', 'b/C.java']
            ctx = Context(FakeGit(files), 'HEAD', now=1)

            self.assertEqual(packs.detect(root, ['go', 'java', 'manual'], ctx), ['java'])  # vendor .go ignored
            ctx.close()

    def test_packs_must_be_auto_or_list(self):
        with self.assertRaisesRegex(project.ConfigError, 'packs must be'):
            project.load(None, {'packs': 'java'})


class WidgetsTest(unittest.TestCase):
    def test_series_metric_has_two_deltas_and_weekly_spark(self):
        series = Series({point: 100 - days for point, days in POINTS.items()})

        row = widgets.series_metric('x', series, good='up')

        self.assertEqual(row['value'], 100)
        self.assertEqual(row['deltas'], [1, 7])
        self.assertEqual(len(row['spark']), 12)
        self.assertEqual(widgets.validate(widgets.rows([row])), [])

    def test_validate_reports_delta_column_mismatch(self):
        widget = widgets.rows([widgets.metric('x', 1, deltas=(1,))], columns=('a', 'b'))

        self.assertEqual(len(widgets.validate(widget)), 1)

    def test_validate_rejects_unknown_type_and_non_numeric_value(self):
        self.assertTrue(widgets.validate({'type': 'pie'}))
        self.assertTrue(widgets.validate(widgets.rows([widgets.metric('x', 'many', deltas=(1, 2))])))


    def test_snapshot_metric_waits_for_history_and_is_valid(self):
        row = widgets.snapshot_metric('x', 5, good='down')

        self.assertEqual(row['deltas'], [None, None])
        self.assertEqual(row['history'], [1, 7])
        self.assertEqual(widgets.validate(widgets.rows([row])), [])

    def test_validate_reports_history_column_mismatch(self):
        widget = widgets.rows([widgets.snapshot_metric('x', 5, days=(1, 7))], columns=('a',))

        self.assertTrue(any('history' in problem for problem in widgets.validate(widget)))


TODAY = datetime.date(2026, 12, 8)


def _section(*rows):
    return {'id': 'p', 'widgets': [widgets.rows(list(rows))]}


class HistoryTest(unittest.TestCase):
    def test_past_takes_exact_day_and_falls_back_at_most_half_the_span(self):
        snapshots = {TODAY - datetime.timedelta(days=9): {'p/x': 3}, TODAY - datetime.timedelta(days=2): {'p/x': 9}}

        self.assertIsNone(history.past(snapshots, 'p/x', TODAY, 1))   # yesterday missing: 24h is exact
        self.assertEqual(history.past(snapshots, 'p/x', TODAY, 7), 3)  # 9 days ago is within 7 + 3
        self.assertIsNone(history.past(snapshots, 'p/y', TODAY, 7))

    def test_fill_puts_deltas_and_contiguous_weekly_trend(self):
        snapshots = {TODAY - datetime.timedelta(days=days): {'p/x': value}
                     for days, value in ((1, 9), (7, 8), (14, 6), (28, 1))}  # week 3 missing: trend stops at week 2
        row = widgets.snapshot_metric('x', 10, good='up')

        history.fill([_section(row)], snapshots, TODAY)

        self.assertEqual(row['deltas'], [1, 2])
        self.assertEqual(row['spark'], [6, 8, 10])

    def test_fill_leaves_none_without_history_and_skips_series_rows(self):
        snapshot_row = widgets.snapshot_metric('x', 10)
        series_row = widgets.metric('y', 1, deltas=(4, 5))

        history.fill([_section(snapshot_row, series_row)], {}, TODAY)

        self.assertEqual(snapshot_row['deltas'], [None, None])
        self.assertIsNone(snapshot_row['spark'])
        self.assertEqual(series_row['deltas'], [4, 5])

    def test_load_skips_today_foreign_and_broken_files(self):
        with tempfile.TemporaryDirectory() as directory:
            for name, body in (('2026-12-07.json', {'values': {'p/x': 1}}), ('2026-12-08.json', {'values': {'p/x': 2}}),
                               ('notes.json', {}), ('2026-12-06.json', None)):
                with open(os.path.join(directory, name), 'w', encoding='utf-8') as file:
                    file.write('{broken' if body is None else json.dumps(body))

            snapshots = history.load(directory, TODAY)

        self.assertEqual(snapshots, {datetime.date(2026, 12, 7): {'p/x': 1}})

    def test_entry_is_flat_section_label_values(self):
        values = history.entry([_section(widgets.metric('x', 1, deltas=(0, 0))), {'id': 'q', 'widgets': [widgets.text('t')]}])

        self.assertEqual(values, {'p/x': 1})


class ToolsTest(unittest.TestCase):
    def test_missing_tool_raises_with_its_path(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(FileNotFoundError) as raised:
                Tools(directory).run('nope', 'nope.py')

        self.assertIn('nope.py', str(raised.exception))

    def test_failed_tool_raises_with_stderr_tail(self):
        with tempfile.TemporaryDirectory() as directory:
            os.makedirs(os.path.join(directory, 'tool'))
            with open(os.path.join(directory, 'tool', 'run.py'), 'w', encoding='utf-8') as file:
                file.write("import sys\nprint('broken input', file=sys.stderr)\nsys.exit(3)\n")

            with self.assertRaises(RuntimeError) as raised:
                Tools(directory).run('tool', 'run.py')

        self.assertIn('exit 3', str(raised.exception))
        self.assertIn('broken input', str(raised.exception))


class FakeGit:
    def __init__(self, files):
        self.file_list, self.archived = files, []

    def ls_tree(self, revision):
        return self.file_list

    def archive(self, revision, pathspecs, directory):
        self.archived.append(list(pathspecs))

    def run(self, *args):
        return ''  # rev-list: no commit before that moment

    def empty_tree(self):
        return 'empty-tree-id'


class ExportTest(unittest.TestCase):
    def test_export_skips_pathspecs_missing_in_revision_and_is_cleaned_on_close(self):
        git = FakeGit(['core/test/ATest.java', 'core/src/B.java'])
        ctx = Context(git, 'origin/develop', now=1)

        directory = ctx.export('abc', ('core/test', 'web/test'))
        same = ctx.export('abc', ('core/test', 'web/test'))
        ctx.close()

        self.assertEqual(git.archived, [['core/test']])
        self.assertEqual(directory, same)
        self.assertFalse(os.path.exists(directory))

    def test_revision_before_first_commit_is_empty_tree(self):
        ctx = Context(FakeGit([]), 'HEAD', now=1)

        self.assertEqual(ctx.revision('w11'), 'empty-tree-id')
        ctx.close()


class PluginIsolationTest(unittest.TestCase):
    def _plugin(self, directory, name, body):
        with open(os.path.join(directory, name), 'w', encoding='utf-8') as file:
            file.write(body)

    def test_failing_and_invalid_plugins_become_error_sections_others_survive(self):
        with tempfile.TemporaryDirectory() as directory:
            self._plugin(directory, 'a_ok.py', "from core import widgets\nTITLE='OK'\nORDER=1\n"
                                               "def collect(ctx):\n    return [widgets.text('hi')]\n")
            self._plugin(directory, 'b_boom.py', "def collect(ctx):\n    raise RuntimeError('boom')\n")
            self._plugin(directory, 'c_bad.py', "def collect(ctx):\n    return [{'type': 'pie'}]\n")
            self._plugin(directory, '_off.py', "raise SystemExit('must not load')\n")

            sections = {plugin_id: plugins.run(plugin_id, path, ctx=None)
                        for plugin_id, path in plugins.discover([directory])}

        self.assertEqual(sorted(sections), ['a_ok', 'b_boom', 'c_bad'])
        self.assertIsNone(sections['a_ok']['error'])
        self.assertIn('boom', sections['b_boom']['error'])
        self.assertIn('unknown widget type', sections['c_bad']['error'])
        self.assertEqual(sections['b_boom']['widgets'][0]['type'], 'text')

    def test_later_folder_replaces_same_id_and_disable_drops(self):
        with tempfile.TemporaryDirectory() as builtin, tempfile.TemporaryDirectory() as profile:
            for name in ('10_size.py', '20_heat.py', '30_age.py'):
                self._plugin(builtin, name, '')
            self._plugin(profile, '10_size.py', '')
            self._plugin(profile, '40_own.py', '')

            found = dict(plugins.discover([builtin, profile], disable={'20_heat'}))
            only = dict(plugins.discover([builtin, profile], only={'30_age'}))

        self.assertEqual(sorted(found), ['10_size', '30_age', '40_own'])
        self.assertTrue(found['10_size'].startswith(profile))
        self.assertEqual(sorted(only), ['30_age'])


if __name__ == '__main__':
    unittest.main()
