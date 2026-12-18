"""When the team commits (last 90 days): weekday x hour, author local time."""
import time

from core import widgets
from core.i18n import t

TITLE = t('WHEN COMMITS HAPPEN · 90d')
ORDER = 80
DAYS = tuple(t(day) for day in ('Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa', 'Su'))
ABOUT = {
    'question': 'When does the team commit: working hours, evenings, weekends?',
    'source': 'git log of the last 90 days, author time',
    'caveats': [
        "Hours are in the time zone of the machine that runs repo-pulse, not the author's own (see ROADMAP).",
        'Commit time is not work time: rebases and batch pushes move it.',
        'The team pattern only, never a person.',
    ],
}


def collect(ctx):
    grid = [[0] * 24 for _ in DAYS]
    for commit in ctx.window(90):
        local = time.localtime(commit['author_time'])
        grid[local.tm_wday][local.tm_hour] += 1
    total = sum(map(sum, grid))
    after_hours = sum(grid[day][hour] for day in range(7) for hour in range(24) if day >= 5 or not 8 <= hour < 18)
    share = round(100.0 * after_hours / max(total, 1), 1)
    return [
        widgets.heatmap(DAYS, [str(hour) for hour in range(24)], grid),
        widgets.text(widgets.line(t('outside 8–18 and at weekends: {share}%', share=share), 'warn' if share > 20 else 'dim')),
    ]
