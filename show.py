#!/usr/bin/env python3
"""Console view: the same page as site/<project>.html, printed in the terminal.

  python show.py                    the only project, or the list of projects when there are more
  python show.py gson               one project (folder name in data/ or the project's name)
  python show.py gson --details     plus what the page shows in tooltips: hints, 12-week trend, pace

Usage: python show.py [project] [--last] [--details] [--data-dir data] [--language en] [--width N]
                      [--color auto|always|never]
Reads data/<project>/latest.json written by collect.py; draws widget TYPES like template.html, knows no metric.
Colours follow the page and are only a hint: the sign (+/−) and the group labels carry the meaning.
NO_COLOR=1 or --color never prints plain text.
"""
import argparse
import datetime
import json
import math
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from core import i18n  # noqa: E402
from core.i18n import t  # noqa: E402

STALE_HOURS = 26
GAP = '  '
DELTA_WIDTH = 7
MIN_LABEL = 12
MAX_WIDTH = 80  # like the page's max-width: wider lines are harder to read

# number format of the page (Intl.NumberFormat): thousands separator, decimal mark, minimum digits to group
NUMBER_FORMATS = {'en': (',', '.', 4), 'ru': (' ', ',', 5)}

ANSI = {'good': '92', 'bad': '91', 'warn': '93', 'dim': '90', 'faint': '2;90', 'accent': '96'}


# ---------- formatting ----------

class Style:
    """Colours of the page's CSS classes as ANSI codes; plain text when off."""

    def __init__(self, color):
        self.color = color

    def __call__(self, text, tone=None):
        code = ANSI.get(tone)
        return f'\033[{code}m{text}\033[0m' if self.color and code and text else text


class Numbers:
    def __init__(self, language):
        self.group, self.decimal, self.min_digits = NUMBER_FORMATS.get(language, NUMBER_FORMATS['en'])

    def fmt(self, value, unit=''):
        rounded = _round(abs(value), 1)
        whole, _, fraction = f'{rounded:.1f}'.partition('.')
        if len(whole) >= self.min_digits:
            whole = f'{int(whole):,}'.replace(',', self.group)
        text = whole + (self.decimal + fraction if fraction != '0' else '')
        return ('-' if value < 0 and rounded else '') + text + unit

    def signed(self, value, unit=''):
        return ('+' if value > 0 else '−' if value < 0 else '') + self.fmt(abs(value), unit)


def _round(value, digits=0):
    """Math.round of JavaScript (half up), not Python's half to even: the same numbers as on the page."""
    factor = 10 ** digits
    return math.floor(value * factor + 0.5) / factor


def tone(delta, good):
    """Tone of a change from the metric's "good" direction: good / bad / dim (neutral or zero)."""
    if not delta or not good:
        return 'dim'
    return 'good' if (delta > 0) == (good == 'up') else 'bad'


def fit(text, width):
    return text if len(text) <= width else text[:max(0, width - 1)] + '…'


class Table:
    """Columns of fixed width; the first one takes the rest of the line and is cut with an ellipsis."""

    def __init__(self, style, width, widths, align=None):
        self.style, self.widths = style, widths
        self.align = align or ['<'] + ['>'] * (len(widths) - 1)
        rest = sum(widths[1:]) + len(GAP) * (len(widths) - 1)
        self.first = max(MIN_LABEL, width - rest) if widths[0] is None else widths[0]

    def line(self, cells, tones=()):
        tones = list(tones) + [None] * (len(cells) - len(tones))
        widths = [self.first] + self.widths[1:]
        parts = []
        for index, (cell, width, align) in enumerate(zip(cells, widths, self.align)):
            text = fit(str(cell), width) if index == 0 else str(cell)
            padded = f'{text:{align}{width}}' if index < len(cells) - 1 or align == '>' else text
            parts.append(self.style(padded, tones[index]))
        return GAP.join(parts).rstrip()


# ---------- forecast for --details: weekly pace from the 12-week series (least squares), as on the page ----------

def forecast(row, numbers):
    values = row.get('spark')
    if not values or len(values) < 4:
        return ''
    count = len(values)
    mean_x, mean_y = (count - 1) / 2, sum(values) / count
    numerator = sum((x - mean_x) * (value - mean_y) for x, value in enumerate(values))
    denominator = sum((x - mean_x) ** 2 for x in range(count))
    pace = _round(numerator / denominator, 1)
    if not pace:
        return t('pace: no change in {weeks} wk', weeks=count - 1)
    unit = row.get('unit', '')
    pace_text = t('pace: {value} per week', value=numbers.signed(pace, unit))

    def weeks_text(weeks):
        years = ' ' + t('(~{years} yr)', years=numbers.fmt(_round(weeks / 52, 1))) if weeks >= 52 else ''
        return t('~{weeks} wk', weeks=int(_round(weeks))) + years

    weeks_to_zero = row['value'] / -pace
    if row.get('good') == 'down' and not unit and pace < 0 and weeks_to_zero <= 520:
        return f'{pace_text} · ' + t('zero in {when}', when=weeks_text(weeks_to_zero))
    if row.get('good') and tone(pace, row['good']) == 'bad':
        return f'{pace_text} · ' + t('getting worse')
    return pace_text


def details(row, numbers):
    """What the page shows in the row's tooltip."""
    spark = row.get('spark')
    trend = (t('weekly ({weeks} wk): ', weeks=len(spark) - 1) + ' → '.join(numbers.fmt(value) for value in spark)
             if spark else '')
    good = t('better when higher' if row.get('good') == 'up' else 'better when lower') if row.get('good') else ''
    hints = [row.get('hint', ''), trend, forecast(row, numbers), good]
    return [line for hint in hints if hint for line in hint.split('\n')]


# ---------- widget renderers: add a type = add one function ----------

class View:
    def __init__(self, style, numbers, width, show_details=False):
        self.style, self.numbers, self.width, self.show_details = style, numbers, width, show_details

    def note(self, widget):
        return [self.style('# ' + widget['note'], 'faint')] if widget.get('note') else []

    def hint_lines(self, hints):
        return [self.style(fit('    ' + hint, self.width), 'dim') for hint in hints] if self.show_details else []

    def rows(self, widget):
        fmt, unit_of = self.numbers.fmt, lambda row: row.get('unit', '')
        values = [fmt(row['value'], unit_of(row)) for row in widget['rows']]
        deltas = [['—' if delta is None else self.numbers.signed(delta, unit_of(row)) if delta else '0'
                   for delta in row['deltas']] for row in widget['rows']]
        widths = [None, max([len(t('now'))] + [len(value) for value in values])]
        for index, column in enumerate(widget['columns']):
            widths.append(max([DELTA_WIDTH, len(column)] + [len(cells[index]) for cells in deltas]))
        table = Table(self.style, self.width, widths)
        lines = [table.line(['', t('now')] + widget['columns'], ['faint'] * (2 + len(widget['columns'])))]
        for row, value, cells in zip(widget['rows'], values, deltas):
            lines.append(table.line([row['label'], value] + cells,
                                    [None, None] + [tone(delta, row.get('good')) for delta in row['deltas']]))
            lines += self.hint_lines(details(row, self.numbers))
        return lines + self.note(widget)

    def bars(self, widget):
        values = [self.numbers.fmt(item['value'], widget.get('unit', '')) for item in widget['items']]
        table = Table(self.style, self.width, [None, max([0] + [len(value) for value in values])])
        lines = []
        for item, value in zip(widget['items'], values):
            lines.append(table.line([item['label'], value]))
            lines += self.hint_lines([item['hint']] if item.get('hint') else [])
        return lines + self.note(widget)

    def heatmap(self, widget):
        """Text table: rows x column bands (sums), e.g. weekday x 4-hour blocks."""
        columns = widget['columns']
        band = max(1, math.ceil(len(columns) / 6))
        bands = [(start, min(start + band, len(columns))) for start in range(0, len(columns), band)]
        sums = [[sum(cells[start:end]) for start, end in bands] for cells in widget['cells']]
        peak = max([1] + [value for row in sums for value in row])
        headers = [f'{columns[start]}–{_next_label(columns[end - 1])}' for start, end in bands]
        widths = [4] + [max([len(header)] + [len(str(row[index])) for row in sums])
                        for index, header in enumerate(headers)]
        table = Table(self.style, self.width, widths)
        lines = [table.line([''] + headers, ['faint'] * (len(headers) + 1))]
        for label, row in zip(widget['rows'], sums):
            lines.append(table.line([label] + row, ['dim'] + ['faint' if value == 0 else 'good'
                                                              if value >= peak * 0.6 else None for value in row]))
        return lines + self.note(widget)

    def text(self, widget):
        return [self.style(line['text'], line.get('tone')) for line in widget['lines']]

    def widget(self, widget):
        draw = getattr(self, widget.get('type') or '', None) if widget.get('type') in WIDGET_TYPES else None
        if draw is None:
            return [self.style(t('unknown widget: {type}', type=widget.get('type')), 'bad')]
        return draw(widget)


WIDGET_TYPES = ('rows', 'bars', 'heatmap', 'text')


def _next_label(label):
    try:
        return str(int(label) + 1)
    except ValueError:
        return label


# ---------- summary: generic over every metric row that has a "good" direction ----------

def summarize(sections):
    changes = []
    for section in sections:
        for widget in section['widgets']:
            if widget.get('type') != 'rows' or not widget['columns']:
                continue
            column = widget['columns'][-1]
            for row in widget['rows']:
                delta = row['deltas'][-1] if row['deltas'] else None
                if not row.get('good') or not delta:
                    continue
                before = abs(row['value'] - delta) or 1
                changes.append({'row': row, 'delta': delta, 'column': column, 'weight': abs(delta) / before,
                                'better': tone(delta, row['good']) == 'good'})
    changes.sort(key=lambda change: -change['weight'])
    return ([change for change in changes if change['better']],
            [change for change in changes if not change['better']])


def summary_lines(view, better, worse):
    lines = [view.style(t('SUMMARY'), 'accent')]
    groups = ((t('better:'), better[:5], 'good'), (t('worse:'), worse[:5], 'bad'))
    signed = lambda change: view.numbers.signed(change['delta'], change['row'].get('unit', ''))  # noqa: E731
    shown = [change for _, changes, _ in groups for change in changes]
    # one table for both groups, so their numbers line up
    table = Table(view.style, view.width, [None, max([0] + [len(signed(change)) for change in shown]),
                                           max([0] + [len(change['column']) for change in shown])])
    for title, changes, change_tone in groups:
        if not changes:
            continue
        deltas = [signed(change) for change in changes]
        lines.append(view.style(title, 'dim'))
        lines += [table.line(['  ' + change['row']['label'], delta, change['column']], [None, change_tone, 'dim'])
                  for change, delta in zip(changes, deltas)]
    if len(lines) == 1:
        lines.append(view.style(t('no changes'), 'dim'))
    return lines


# ---------- pages ----------

def _generated(data, now):
    generated = datetime.datetime.fromtimestamp(data['generated'])
    return generated.strftime('%Y-%m-%d %H:%M'), (now - data['generated']) / 3600 > STALE_HOURS


def project_lines(data, view, now):
    style = view.style
    better, worse = summarize(data['sections'])
    failed = sum(1 for section in data['sections'] if section['error'])
    when, stale = _generated(data, now)
    name, branch = data.get('project') or 'repo', data['ref'].removeprefix('origin/')
    status = [style(t('better {count}', count=len(better)), 'good'), style(t('worse {count}', count=len(worse)), 'bad')]
    if failed:
        status.append(style(t('errors {count}', count=failed), 'bad'))
    status.append(style(when + (' ' + t('stale') if stale else ''), 'bad' if stale else 'dim'))
    lines = [f"{style(name, 'good')}:{style(branch, 'accent')}$ repo-pulse --today", '  '.join(status), '']
    lines += summary_lines(view, better, worse)
    for section in data['sections']:
        took = f"{section['took']}s"
        title = fit(section['title'], max(1, view.width - len(took) - 1))
        lines += ['', style(title, 'accent') + ' ' * max(1, view.width - len(title) - len(took)) + style(took, 'faint')]
        for widget in section['widgets']:
            lines += view.widget(widget)
    lines += ['', style(f"{data['ref']} @ {data['head']['sha']} · {data['took']}s · "
                        + t('{count} sections', count=len(data['sections'])), 'faint')]
    return lines


def index_lines(projects, view, now):
    style = view.style
    lines = [f"{style('repo-pulse', 'good')}$ projects", '', style(t('PROJECTS'), 'accent')]
    if not projects:
        return lines + [style(t('no data: run update.py'), 'dim')]
    rows = []
    for slug, data in projects:
        when, stale = _generated(data, now)
        failed = sum(1 for section in data['sections'] if section['error'])
        rows.append(([slug, data['ref'].removeprefix('origin/'), when,
                      t('errors {count}', count=failed) if failed else 'ok'],
                     ['good', 'accent', 'bad' if stale else 'dim', 'bad' if failed else 'dim']))
    widths = [None] + [max(len(cells[index]) for cells, _ in rows) for index in (1, 2, 3)]
    table = Table(view.style, view.width, widths, ['<', '<', '>', '>'])
    lines += [table.line(cells, tones) for cells, tones in rows]
    return lines + ['', style('python show.py <project> [--details]', 'faint')]


# ---------- data ----------

def load_projects(data_dir):
    """[(folder, latest.json data)] sorted by folder name; folders without latest.json are skipped."""
    projects = []
    for slug in sorted(os.listdir(data_dir)) if os.path.isdir(data_dir) else []:
        path = os.path.join(data_dir, slug, 'latest.json')
        if os.path.isfile(path):
            with open(path, encoding='utf-8') as file:
                projects.append((slug, json.load(file)))
    return projects


def pick(projects, name):
    """A project by folder name or project name (case ignored); None when nothing matches."""
    wanted = name.casefold()
    for slug, data in projects:
        if wanted in (slug.casefold(), str(data.get('project', '')).casefold()):
            return slug, data
    return None


def _terminal_supports_color():
    if os.environ.get('NO_COLOR') or os.environ.get('TERM') == 'dumb' or not sys.stdout.isatty():
        return False
    if os.name != 'nt':
        return True
    try:  # Windows console: switch on ANSI escape codes (ENABLE_VIRTUAL_TERMINAL_PROCESSING)
        import ctypes
        kernel32 = ctypes.windll.kernel32
        handle, mode = kernel32.GetStdHandle(-11), ctypes.c_uint32()
        return bool(kernel32.GetConsoleMode(handle, ctypes.byref(mode))
                    and kernel32.SetConsoleMode(handle, mode.value | 0x0004))
    except (AttributeError, OSError):
        return False


def main(argv=None, now=None):
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')  # Windows console is cp1250
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('project', nargs='?', help='folder in data/ or project name (default: the only one)')
    parser.add_argument('--last', action='store_true', help='the project collected most recently')
    parser.add_argument('--details', action='store_true', help='hints, 12-week trend and pace under each row')
    parser.add_argument('--data-dir', default=os.path.join(HERE, 'data'))
    parser.add_argument('--language', help="texts in this language (default: the one the project was collected in)")
    parser.add_argument('--width', type=int, help=f'line width (default: the terminal, at most {MAX_WIDTH})')
    parser.add_argument('--color', choices=('auto', 'always', 'never'), default='auto')
    args = parser.parse_args(argv)

    projects = load_projects(args.data_dir)
    chosen = None
    if args.project:
        chosen = pick(projects, args.project)
        if chosen is None:
            names = ', '.join(slug for slug, _ in projects) or 'none, run update.py'
            print(f'show: unknown project {args.project} (available: {names})', file=sys.stderr)
            return 2
    elif args.last and projects:
        chosen = max(projects, key=lambda project: project[1]['generated'])
    elif len(projects) == 1:
        chosen = projects[0]

    language = args.language or (chosen or (projects[0] if projects else (None, {})))[1].get('language', 'en')
    try:
        i18n.set_language(language)
    except ValueError as error:
        print(f'show: {error}', file=sys.stderr)
        return 2
    color = args.color == 'always' or (args.color == 'auto' and _terminal_supports_color())
    width = args.width or min(MAX_WIDTH, shutil.get_terminal_size((80, 24)).columns - 1)
    view = View(Style(color), Numbers(language), max(30, width), args.details)
    now = now if now is not None else datetime.datetime.now().timestamp()
    lines = project_lines(chosen[1], view, now) if chosen else index_lines(projects, view, now)
    print('\n'.join(lines))
    return 0 if chosen or projects else 2


if __name__ == '__main__':
    sys.exit(main())
