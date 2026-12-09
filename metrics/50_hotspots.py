"""Where the code changes most (last 30 days): commits touching each module."""
from collections import Counter

from core import widgets
from core.i18n import t

TITLE = t('HOTSPOTS · 30d')
ORDER = 50
LIMIT = 8


def collect(ctx):
    by_module = Counter()
    for commit in ctx.window(30):
        for module in {ctx.paths.module_of(path) for _, _, path in commit['changes'] if ctx.paths.is_code(path)}:
            by_module[module] += 1
    return [widgets.bars([(module, count, t('{count} commits', count=count)) for module, count in by_module.most_common(LIMIT)],
                         note=t('commits that touched the module (code only)'))]
