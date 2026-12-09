"""Code base size over time."""
from core import widgets
from core.i18n import t

TITLE = t('JAVA SIZE')
ORDER = 40


def _main_java(ctx, revision):
    return [count for path, count in ctx.grep(revision, '^', ['*.java']).items() if not ctx.paths.is_test(path)]


def _measures(ctx):
    return [
        (t('Java classes'), lambda revision: len(_main_java(ctx, revision)), None, '', t('without tests')),
        (t('Java lines'), lambda revision: sum(_main_java(ctx, revision)), None, '', t('without tests')),
        (t('average class'), lambda revision: round(sum(_main_java(ctx, revision))
                                                 / max(len(_main_java(ctx, revision)), 1)), 'down', '', t('lines')),
        (t('JS files (own)'), lambda revision: sum(path.endswith('.js') and not ctx.paths.is_vendor(path)
                                                 and not ctx.paths.is_test(path) for path in ctx.files(revision)),
         None, '', ''),
        ('ADR', lambda revision: len({path.split('/')[2] for path in ctx.files(revision)
                                      if path.startswith('docs/ADR/') and path.count('/') >= 3}), 'up', '', ''),
    ]


def collect(ctx):
    return [widgets.rows([widgets.series_metric(label, ctx.series(measure), good=good, unit=unit, hint=hint)
                          for label, measure, good, unit, hint in _measures(ctx)])]
