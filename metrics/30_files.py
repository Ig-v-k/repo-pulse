"""Code base size for any repository: code files and lines (without tests and vendor), tests, main file types.
Code = the config's "paths.code" extensions; tests / vendor / not_code globs come from the config too."""
import os
from collections import Counter

from core import widgets
from core.i18n import t

TITLE = t('FILES')
ORDER = 30
KINDS = 4  # file types listed as their own rows
ABOUT = {
    'question': 'How big is the code base, how much of it is tests, and which file types make it up?',
    'source': "git grep -c '^' at the branch head and at the points 24 h, 7 d, 30 d and 12 weeks back",
    'caveats': [
        'Physical lines: blank lines and comments count.',
        'Generated files committed to the repository count as code unless paths.vendor or paths.not_code lists them.',
        'The test ratio compares line counts, not coverage.',
    ],
}


def _lines(ctx, revision):
    """{path: lines} of the code files (tests included, vendor and not_code excluded)."""
    extensions = ctx.project.settings['paths']['code']
    counts = ctx.grep(revision, '^', ['*' + extension for extension in extensions])
    return {path: count for path, count in counts.items() if ctx.paths.is_code(path)}


def _split(ctx, revision):
    lines = _lines(ctx, revision)
    main = {path: count for path, count in lines.items() if not ctx.paths.is_test(path)}
    return main, {path: count for path, count in lines.items() if path not in main}


def _measures(ctx):
    main_now, _ = _split(ctx, ctx.revision('now'))
    kinds = [kind for kind, _ in Counter(os.path.splitext(path)[1] for path in main_now).most_common(KINDS)]
    measures = [
        (t('code files'), lambda revision: len(_split(ctx, revision)[0]), None, '', t('without tests and vendor')),
        (t('code lines'), lambda revision: sum(_split(ctx, revision)[0].values()), None, '',
         t('without tests and vendor')),
        (t('test files'), lambda revision: len(_split(ctx, revision)[1]), 'up', '', ''),
        (t('test lines / code lines'), lambda revision: round(100.0 * sum(_split(ctx, revision)[1].values())
                                                   / max(sum(_split(ctx, revision)[0].values()), 1), 1),
         'up', '%', t('test lines to code lines')),
    ]
    measures += [(t('{kind} files', kind=kind[1:] or '?'),
                  lambda revision, kind=kind: sum(path.endswith(kind) for path in _split(ctx, revision)[0]),
                  None, '', t('without tests and vendor')) for kind in kinds]
    return measures


def collect(ctx):
    return [widgets.rows([widgets.series_metric(label, ctx.series(measure), good=good, unit=unit, hint=hint)
                          for label, measure, good, unit, hint in _measures(ctx)])]
