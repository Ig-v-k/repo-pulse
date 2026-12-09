"""Daily history: data/history/YYYY-MM-DD.json = {'generated': ts, 'values': {'section/label': value}}.

Metrics that can be recomputed for any past revision (ctx.series) do not need it. Metrics read from the world
as it is now (tool output, Jira, database) cannot go back in time: their deltas and weekly trend come from here.
A row built with widgets.snapshot_metric carries 'history': [days per delta column]; fill() puts the deltas in.
Until the history has a day, its delta stays None (the site shows a dash).
"""
import datetime
import json
import os

DAY = datetime.timedelta(days=1)
WEEKS = 11  # weekly trend: up to 11 weeks back + now, like ctx.series


def key(section, row):
    return f"{section['id']}/{row['label']}"


def entry(sections):
    """Flat {section/label: value} of all metric rows of one run."""
    return {key(section, row): row['value']
            for section in sections for widget in section['widgets'] if widget.get('type') == 'rows'
            for row in widget.get('rows', [])}


def load(directory, today):
    """{date: values} of the days before today (today's file is the run being written). Broken files are skipped."""
    snapshots = {}
    if not os.path.isdir(directory):
        return snapshots
    for name in os.listdir(directory):
        try:
            day = datetime.date.fromisoformat(name[:-len('.json')]) if name.endswith('.json') else None
        except ValueError:
            continue
        if day is None or day >= today:
            continue
        try:
            with open(os.path.join(directory, name), encoding='utf-8') as file:
                snapshots[day] = json.load(file).get('values', {})
        except (OSError, ValueError, AttributeError):
            continue  # one broken day must not break the run
    return snapshots


def past(snapshots, name, today, days, slack=None):
    """Value from `days` ago. A missing day falls back to older ones, at most `slack` days
    (default days // 2: 24h is the exact day, 7d may take up to 10 days ago)."""
    target = today - days * DAY
    for back in range((days // 2 if slack is None else slack) + 1):
        values = snapshots.get(target - back * DAY, {})
        if name in values:
            return values[name]
    return None


def _delta(value, before):
    if not isinstance(before, (int, float)) or isinstance(before, bool):
        return None
    difference = value - before
    return round(difference, 1) if isinstance(difference, float) else difference


def fill(sections, snapshots, today):
    """Deltas and weekly trend of snapshot rows (those with 'history') from earlier days."""
    for section in sections:
        for widget in section['widgets']:
            for row in widget.get('rows', []) if widget.get('type') == 'rows' else []:
                spans = row.get('history')
                if not spans:
                    continue
                name = key(section, row)
                row['deltas'] = [_delta(row['value'], past(snapshots, name, today, days)) for days in spans]
                weekly = []
                for week in range(1, WEEKS + 1):  # contiguous weeks back from now; stops at the first gap
                    value = past(snapshots, name, today, 7 * week, slack=3)  # never the next week's day
                    if value is None:
                        break
                    weekly.append(value)
                if weekly:
                    row['spark'] = list(reversed(weekly)) + [row['value']]
