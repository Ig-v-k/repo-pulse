"""Code quality counters over time (Java): tests, big classes, smells. Each row = one measure(revision).
Options ("options": {"quality": {...}}): unit_tests = glob of unit test classes, god_class_lines."""
import fnmatch

from core import widgets
from core.i18n import t

TITLE = t('QUALITY')
ORDER = 20
ABOUT = {
    'question': 'Is the Java code getting better: more tests, fewer smells and giant classes?',
    'source': 'git grep on .java files at the branch head and at the past points (no build, no parser)',
    'caveats': [
        'Regular expressions on lines, not a parser: comments and strings match too.',
        'A god class is a file longer than the limit; one file may hold several classes.',
    ],
    'options': {'unit_tests': 'glob of unit test classes (default *Test.java)',
                'god_class_lines': 'lines above which a class is a god class (default 2000)'},
}


def _java_lines(ctx, revision):
    return ctx.grep(revision, '^', ['*.java'])


def _main_sum(ctx, counts):
    return sum(count for path, count in counts.items() if not ctx.paths.is_test(path))


def _test_sum(ctx, counts):
    return sum(count for path, count in counts.items() if ctx.paths.is_test(path))


def _grep_main(ctx, pattern):
    return lambda revision: _main_sum(ctx, ctx.grep(revision, pattern, ['*.java']))


# (label, measure factory, good, unit, hint) — add a row by adding a line
def _measures(ctx):
    unit_tests = ctx.project.option('quality', 'unit_tests', '*Test.java')
    god_class_lines = ctx.project.option('quality', 'god_class_lines', 2000)
    is_test = ctx.paths.is_test
    return [
        (t('unit test classes'), lambda revision: sum(is_test(path) and fnmatch.fnmatchcase(path, unit_tests)
                                                   for path in ctx.files(revision)), 'up', '', ''),
        (t('@Test methods'), lambda revision: _test_sum(ctx, ctx.grep(revision, r'@Test\b', ['*.java'])), 'up', '', ''),
        (t('tests / code'), lambda revision: round(100.0 * _test_sum(ctx, _java_lines(ctx, revision))
                                               / max(_main_sum(ctx, _java_lines(ctx, revision)), 1), 1),
         'up', '%', t('test lines to code lines')),
        (t('god classes'), lambda revision: sum(count > god_class_lines for path, count
                                             in _java_lines(ctx, revision).items() if not is_test(path)),
         'down', '', t('> {count} lines', count=god_class_lines)),
        (t('biggest class'), lambda revision: max((count for path, count in _java_lines(ctx, revision).items()
                                                      if not is_test(path)), default=0), 'down', '', t('lines')),
        ('catch (Exception)', _grep_main(ctx, r'catch\s*\(\s*(final\s+)?(Exception|Throwable)\s'), 'down', '', ''),
        ('printStackTrace', _grep_main(ctx, r'\.printStackTrace\('), 'down', '', ''),
        ('System.out', _grep_main(ctx, r'System\.(out|err)\.print'), 'down', '', ''),
        ('@Deprecated', _grep_main(ctx, r'@Deprecated'), 'down', '', ''),
        ('TODO / FIXME', _grep_main(ctx, r'\b(TODO|FIXME)\b'), 'down', '', t('Java only')),
        (t('Whitebox in tests'), lambda revision: _test_sum(ctx, ctx.grep(revision, r'Whitebox', ['*.java'])),
         'down', '', t('tests of the implementation')),
    ]


def collect(ctx):
    return [widgets.rows([widgets.series_metric(label, ctx.series(measure), good=good, unit=unit, hint=hint)
                          for label, measure, good, unit, hint in _measures(ctx)])]
