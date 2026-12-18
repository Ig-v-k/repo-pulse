"""TEMPLATE of a plugin (disabled by the leading '_'). Copy to e.g. 90_my_metric.py and edit.

Contract: TITLE, ORDER, collect(ctx) -> list of widgets from core.widgets. Nothing else is required,
no other file has to change. A crash here shows a red card on the page and nothing else breaks.

ctx gives (all cached, shared between plugins):
  ctx.series(measure)             measure(revision) -> number, evaluated now / -1d / -7d / -30d / 12 weeks
  ctx.files(revision)             file list of a revision
  ctx.grep(revision, regex, globs){path: matching lines}
  ctx.show(revision, path)        file content
  ctx.window(start_days, end=0)   commits (dicts: author, author_time, commit_time, subject, type, tasks, changes)
  ctx.commits()                   all commits of the last 365 days
  ctx.export(revision, paths)     temp folder with a revision's files (for tools that read the disk)
  ctx.tools.run(tool, script, *args)  stdout of <tools>/<tool>/<script>; raises if missing or failed
  ctx.git.run(...)                raw git, if nothing above fits
  ctx.paths                       is_test / is_vendor / is_code / module_of, rules from the project config
  ctx.project                     the config: name, commits (regexes, bug_types), option(plugin, key, default)

Never hardcode a project's paths or names in a plugin: read them from ctx.paths or ctx.project.option.

Texts: English, wrapped in t(...); translations go to locales/<language>.json.

Rows: widgets.series_metric (recomputable for any revision) or widgets.snapshot_metric (known only now:
deltas and trend come from data/history, a dash until the history has those days).
"""
from core import widgets
from core.i18n import t

TITLE = t('EXAMPLE')
ORDER = 90
ABOUT = {  # optional, for docs/METRICS.md: python check.py --write-catalog
    'question': 'Which question does the section answer?',
    'source': 'where the numbers come from: git log, git grep, a tool, a file, an API',
    'caveats': ['how the number can mislead'],
    'options': {'name': 'what "options": {"example": {"name": ...}} changes (default ...)'},
}


def collect(ctx):
    xml_files = ctx.series(lambda revision: sum(path.endswith('.xml') for path in ctx.files(revision)))
    return [
        widgets.rows([widgets.series_metric(t('XML files'), xml_files, good=None)]),
        widgets.text(widgets.line(t('a short line'), 'dim')),
    ]
