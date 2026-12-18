"""Widget contract between plugins and the site. Plugins build widgets only with these helpers;
the site knows widget types, never specific metrics.

Types:
  rows    - metric rows: label, value, deltas (one per column, None = no data yet), good direction, sparkline
  bars    - ranked horizontal bars
  heatmap - grid of counts
  text    - short lines with an optional tone (good / bad / warn / dim)
"""
from core.i18n import t

TYPES = ('rows', 'bars', 'heatmap', 'text')  # a new type needs template.html and show.py too (check.py)
GOOD_DIRECTIONS = (None, 'up', 'down')
TONES = (None, 'good', 'bad', 'warn', 'dim')


def metric(label, value, *, deltas=(), good=None, unit='', spark=None, hint=''):
    return {'label': label, 'value': value, 'deltas': list(deltas), 'good': good, 'unit': unit,
            'spark': list(spark) if spark else None, 'hint': hint}


def series_metric(label, series, *, good=None, unit='', hint=''):
    """Static metric row: value now, deltas vs 24h and 7d ago, 30d delta in the hint, 12-week sparkline."""
    hint_text = t('30d: {delta}', delta=f'{series.delta("d30"):+}{unit}') + (f' · {hint}' if hint else '')
    return metric(label, series.now, deltas=(series.delta('d1'), series.delta('d7')), good=good, unit=unit,
                  spark=series.weekly, hint=hint_text)


def snapshot_metric(label, value, *, good=None, unit='', hint='', days=(1, 7)):
    """Metric known only now (tool output, Jira, database). Deltas (one per column, `days` back) and the weekly
    trend are filled by core from data/history after the run; None until the history has those days."""
    row = metric(label, value, deltas=[None] * len(days), good=good, unit=unit, hint=hint)
    row['history'] = list(days)
    return row


def rows(items, columns=None, note=''):
    columns = columns or (t('24h'), t('7d'))
    return {'type': 'rows', 'columns': list(columns), 'rows': list(items), 'note': note}


def bars(items, unit='', note=''):
    """items: [(label, value, hint)]"""
    return {'type': 'bars', 'unit': unit, 'note': note,
            'items': [{'label': label, 'value': value, 'hint': hint} for label, value, hint in items]}


def heatmap(row_labels, column_labels, cells, note=''):
    return {'type': 'heatmap', 'rows': list(row_labels), 'columns': list(column_labels),
            'cells': [list(row) for row in cells], 'note': note}


def line(text, tone=None):
    return {'text': text, 'tone': tone}


def text(*lines):
    return {'type': 'text', 'lines': [item if isinstance(item, dict) else line(item) for item in lines]}


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def validate(widget):
    """Returns a list of contract violations (empty = valid)."""
    if not isinstance(widget, dict):
        return ['widget is not a dict']
    kind = widget.get('type')
    errors = []
    if kind == 'rows':
        width = len(widget.get('columns', []))
        for row in widget.get('rows', []):
            if not _is_number(row.get('value')):
                errors.append(f"rows: '{row.get('label')}' value is not a number")
            if len(row.get('deltas', [])) != width:
                errors.append(f"rows: '{row.get('label')}' has {len(row.get('deltas', []))} deltas, columns {width}")
            spans = row.get('history')
            if spans is not None and (len(spans) != width or not all(isinstance(days, int) and days > 0
                                                                     for days in spans)):
                errors.append(f"rows: '{row.get('label')}' history needs {width} positive day counts")
            if row.get('good') not in GOOD_DIRECTIONS:
                errors.append(f"rows: '{row.get('label')}' good must be up/down/None")
    elif kind == 'bars':
        errors += [f"bars: '{item.get('label')}' value is not a number"
                   for item in widget.get('items', []) if not _is_number(item.get('value'))]
    elif kind == 'heatmap':
        if len(widget.get('cells', [])) != len(widget.get('rows', [])):
            errors.append('heatmap: cells/rows size mismatch')
    elif kind == 'text':
        errors += [f"text: unknown tone {item.get('tone')}" for item in widget.get('lines', [])
                   if item.get('tone') not in TONES]
    else:
        errors.append(f'unknown widget type: {kind}')
    return errors
