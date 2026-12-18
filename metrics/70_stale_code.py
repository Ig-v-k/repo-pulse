"""Code nobody touched for years: candidates for cleanup or risky unknowns.
Options ("options": {"stale_code": {...}}): years; extensions (default: every code file of the project)."""
import os
from collections import Counter

from core import widgets
from core.i18n import t

TITLE = t('STALE CODE')
ORDER = 70
KINDS = 3  # extensions listed under the share when the config gives none
ABOUT = {
    'question': 'How much code has nobody touched for years?',
    'source': 'git log --name-only for the last N years and the file list at the branch head',
    'caveats': [
        'Finished, stable code is stale too: read it as unknown, not as bad.',
        'A rename counts as a touch; tests are left out.',
    ],
    'options': {'years': 'untouched for at least this many years (default 5)',
                'extensions': 'file endings to look at (default: every code file of paths.code)'},
}


def collect(ctx):
    years = ctx.project.option('stale_code', 'years', 5)
    extensions = ctx.project.option('stale_code', 'extensions')
    touched = set(ctx.git.run('log', ctx.ref, f'--since={years}.years', '--format=', '--name-only').splitlines())
    files = [path for path in ctx.files(ctx.revision('now'))
             if (path.endswith(tuple(extensions)) if extensions else ctx.paths.is_code(path))
             and not ctx.paths.is_test(path)]
    stale = [path for path in files if path not in touched]
    share = round(100.0 * len(stale) / max(len(files), 1), 1)
    if extensions:
        by_kind = [(extension, sum(path.endswith(extension) for path in stale)) for extension in extensions]
    else:
        by_kind = Counter(os.path.splitext(path)[1] for path in stale).most_common(KINDS)
    kinds = ' · '.join(f'{extension[1:]} {count}' for extension, count in by_kind if count)
    return [widgets.text(
        widgets.line(t('{share}% of files untouched for {years}+ years ({stale} of {total})', share=share, years=years,
                       stale=len(stale), total=len(files)),
                     'warn' if share > 15 else None),
        *([widgets.line(kinds, 'dim')] if kinds else []),
    )]
