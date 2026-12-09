"""Repository headline: age, total commits, branch head."""
import time

from core import widgets
from core.i18n import t

TITLE = t('REPOSITORY')
ORDER = 0


def collect(ctx):
    total = int(ctx.git.run('rev-list', '--count', ctx.ref).strip())
    first = ctx.git.run('log', '--reverse', '--format=%cs', ctx.ref).split('\n', 1)[0]
    years = time.localtime(ctx.now).tm_year - int(first[:4])
    head = ctx.git.run('log', '-1', '--format=%h %s', ctx.ref).strip()
    return [widgets.text(
        widgets.line(t('{total} commits · since {first} ({years} years)', total=f'{total:,}'.replace(',', ' '),
                       first=first, years=years)),
        widgets.line(f'HEAD {head[:70]}', 'dim'),
    )]
