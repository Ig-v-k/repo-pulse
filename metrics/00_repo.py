"""Repository headline: age, total commits, branch head."""
import time

from core import widgets
from core.i18n import t

TITLE = t('REPOSITORY')
ORDER = 0
ABOUT = {
    'question': 'How long and how big is the history, and what is at the branch head?',
    'source': 'git rev-list and git log of the measured branch',
    'caveats': ['Age counts from the first commit of the branch: imported or squashed history looks younger.'],
}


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
