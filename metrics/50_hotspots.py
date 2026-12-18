"""Where the code changes most (last 30 days): commits touching each module."""
from collections import Counter

from core import widgets
from core.i18n import t

TITLE = t('HOTSPOTS · 30d')
ORDER = 50
LIMIT = 8
ABOUT = {
    'question': 'Which modules change most often right now?',
    'source': 'git log of the last 30 days, code files only; module labels from the modules rules',
    'caveats': [
        'Counts commits, not lines: one huge commit weighs as much as one small.',
        'A hotspot is a place to look, not a verdict: hot and well tested is fine.',
        'The labels depend on modules.depth and modules.rules: check them on a new repository.',
    ],
}


def collect(ctx):
    by_module = Counter()
    for commit in ctx.window(30):
        for module in {ctx.paths.module_of(path) for _, _, path in commit['changes'] if ctx.paths.is_code(path)}:
            by_module[module] += 1
    top = sorted(by_module.items(), key=lambda item: (-item[1], item[0]))[:LIMIT]  # ties by name: same order every run
    return [widgets.bars([(module, count, t('{count} commits', count=count)) for module, count in top],
                         note=t('commits that touched the module (code only)'))]
