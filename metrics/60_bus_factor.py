"""Bus factor (last 12 months): modules where one person makes most of the commits. No names shown."""
from collections import Counter, defaultdict

from core import widgets
from core.i18n import t

TITLE = t('BUS FACTOR · 12m')
ORDER = 60
MINIMUM_COMMITS = 20
SINGLE_OWNER_SHARE = 80


def collect(ctx):
    authors_by_module = defaultdict(Counter)
    for commit in ctx.commits():
        for module in {ctx.paths.module_of(path) for _, _, path in commit['changes'] if ctx.paths.is_code(path)}:
            authors_by_module[module][commit['author']] += 1
    shares = []
    for module, authors in authors_by_module.items():
        total = sum(authors.values())
        if total >= MINIMUM_COMMITS:
            shares.append((module, round(100.0 * authors.most_common(1)[0][1] / total), total))
    shares.sort(key=lambda item: (-item[1], -item[2]))
    single = sum(share >= SINGLE_OWNER_SHARE for _, share, _ in shares)
    tone = 'bad' if single * 4 > len(shares) else 'warn' if single else 'good'
    return [
        widgets.text(widgets.line(t('{single} of {total} modules rest on 1 person (≥{share}%)', single=single, total=len(shares),
                       share=SINGLE_OWNER_SHARE), tone)),
        widgets.bars([(module, share, t('{share}% of {total} commits by one author', share=share, total=total))
                      for module, share, total in shares[:6]], unit='%', note=t('modules with ≥{count} commits', count=MINIMUM_COMMITS)),
    ]
