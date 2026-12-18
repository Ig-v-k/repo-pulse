# Architecture

How repo-pulse is built, the contracts between its parts, and what keeps one part from breaking another. For
using the tool see the [README](../README.md), for writing a metric [PLUGINS.md](PLUGINS.md), for every metric
[METRICS.md](METRICS.md), for what is planned [ROADMAP.md](../ROADMAP.md).

## Principles

- **Local only.** It reads a clone with `git` and writes files. Nothing is sent anywhere.
- **Zero runtime dependencies.** Python 3.10+ standard library and git.
- **Plain text.** Numbers and short lines, on a static page and in the terminal.
- **Micro-modules.** A metric is one file that knows nothing about the others. Adding, changing or removing one
  cannot change another's numbers. The core knows widget *types*, never a metric.
- **No project inside.** Paths, names and conventions of a project live in its config and its own plugin folder.

## Data flow

```
 project.json ─┐                 ┌─ metrics/*.py ─────┐
 (optional)    │                 ├─ packs/<stack>/*.py ┤  each: collect(ctx) -> [widgets]
               ▼                 ├─ <profile>/*.py ────┘  isolated: an error is its own red card
 git repo ──► collect.py ──ctx──►┘
                  │
                  ├─► data/<project>/latest.json          one run: sections with widgets
                  └─► data/<project>/history/<day>.json   one flat {key: value} per day
                                │
              render.py ◄───────┤──────► show.py
              template.html     │        (terminal)
                  │
                  ▼
 site/<project>.html, site/index.html (list of projects)
```

`update.py` runs the three steps in one command: `collect.py --fetch`, `render.py`, and `show.py` with `--show`.

## Modules and who may use whom

| Module | Role | May import | Never |
|---|---|---|---|
| `collect.py` | config, plugin discovery, run, writes `data/` | `core.*` | a plugin by name |
| `render.py`, `template.html` | JSON → page | `core.i18n` | plugins, git |
| `show.py` | JSON → terminal | `core.i18n` | plugins, git |
| `check.py` | the control layer (see [Control](#control)) | `core.*` | — |
| `core/project.py` | config: defaults, merge, validation | `core.paths` | plugins |
| `core/paths.py` | test / vendor / code, module label of a path | stdlib | git |
| `core/context.py` | `ctx`: cached revisions, files, grep, log | `core.project` | plugins |
| `core/git.py` | the only place that starts `git` | stdlib | — |
| `core/tools.py` | the only place that starts the user's local tools | stdlib | — |
| `core/widgets.py` | widget builders and `validate()` | `core.i18n` | — |
| `core/plugins.py` | discovery and isolated run | `core.widgets` | a plugin by name |
| `core/history.py` | daily values, deltas and trends of snapshot rows | stdlib | — |
| `core/conformance.py`, `core/catalog.py` | checks and the generated catalog | `core.*` | — |
| `core/i18n.py` | `t()`, `locales/<language>.json` | stdlib | — |
| a plugin | one section of the page | stdlib, `core.*` | another plugin, any package |

The last row is checked: `check.py` fails a plugin that imports anything but the standard library and `core`.

## Contracts

### Plugin

A plugin is a `*.py` file in a plugin folder; a leading `_` disables it. Its id is the file name without `.py`.

```python
"""What it measures (first paragraph goes to docs/METRICS.md)."""
TITLE = t('ACTIVITY')           # section title
ORDER = 10                      # place on the page
ABOUT = {                       # optional, for the catalog and check.py
    'question': '...', 'source': '...', 'caveats': ['...'], 'options': {'name': '...'},
}
def collect(ctx): return [...]  # widgets from core.widgets
```

Folders are read in order: `metrics/`, the packs (`packs/<stack>/`, chosen by `packs` or by `detect.json`), the
project's own folders (`plugins`). A later plugin with the same id replaces the earlier one; `disable` drops ids.

### `ctx`

| Call | Gives | Cost |
|---|---|---|
| `ctx.series(measure)` | `measure(revision) -> number` at now, 24 h, 7 d, 30 d and 11 weekly points; once per distinct revision, in parallel | the main cost of a run |
| `ctx.revision(point)` | the commit of the branch at a point (`now`, `d1`, `d7`, `d30`, `w1`…`w11`), first parent | cached |
| `ctx.files(revision)` | file list | cached |
| `ctx.grep(revision, regex, globs)` | `{path: matching lines}` without checkout | cached per arguments |
| `ctx.show(revision, path)` | file content | cached |
| `ctx.export(revision, paths)` | temporary folder with those files, for tools that read the disk | removed at the end |
| `ctx.commits()` | non-merge commits of 365 days: read-only mappings with `sha, author, author_time, commit_time, subject, type, tasks, changes` | one `git log` per run |
| `ctx.window(start, end=0)` | commits with commit time in that window (days back) | from `commits()` |
| `ctx.merge_times(days, grep)` | times of merge commits whose message matches | cached |
| `ctx.tools.run(tool, script, *args)` | stdout of a local tool; `ToolUnavailable` when it is not there | timeout 120 s |
| `ctx.paths` | `is_test`, `is_vendor`, `is_code`, `module_of` from the config | cached per path |
| `ctx.project` | the config: `name`, `commits`, `option(plugin, key, default)` | — |
| `ctx.git.run(...)` | raw git, when nothing above fits | not cached |
| `ctx.now` | the moment of the run (seconds); use it, never `time.time()` | — |

Everything cached is shared between plugins: two plugins asking the same question pay once.

### Widgets

Built only with the helpers in `core/widgets.py`; `validate()` checks every widget before it reaches the page.

| Type | Fields | Helper |
|---|---|---|
| `rows` | `columns: [str]`, `rows: [{label, value: number, deltas: [number or null] per column, good: up/down/null, unit, spark: [number] or null, hint, history?: [days]}]`, `note` | `rows`, `metric`, `series_metric`, `snapshot_metric` |
| `bars` | `items: [{label, value: number, hint}]`, `unit`, `note` | `bars` |
| `heatmap` | `rows: [str]`, `columns: [str]`, `cells: [[number]]`, `note` | `heatmap` |
| `text` | `lines: [{text, tone: good/bad/warn/dim/null}]` | `text`, `line` |

`good` puts a row into the page summary (the biggest changes for better and for worse). A new type needs a draw
function in `template.html` and in `show.py`; `check.py` fails when one is missing.

### Data files

`data/<project>/latest.json`:

```json
{"generated": 1765800000, "project": "shop", "ref": "origin/main", "language": "en",
 "head": {"sha": "3ab2421", "date": "2026-12-10 11:54:23 +0100"}, "took": 4.2,
 "sections": [{"id": "10_activity", "title": "ACTIVITY", "order": 10, "widgets": [], "error": null, "took": 0.3}]}
```

A failed section also has `traceback`. `data/<project>/history/YYYY-MM-DD.json` is
`{"generated": ts, "values": {"<section id>/<row label>": value}}`, one file per day (the last run of the day wins).
Rows built with `snapshot_metric` take their deltas and weekly trend from these files; rows built with
`series_metric` are recomputed on past revisions and need no history. Known limit: the key uses the translated
label (ROADMAP R1).

### Config

All keys and defaults are in `core/project.py` and the README. Unknown keys, bad regexes and wrong types stop the
run with `config: ...` and exit code 2, before any plugin runs.

## Isolation: what is guaranteed and what is not

Guaranteed by the core:

- Any exception of a plugin, `sys.exit()` included, becomes that plugin's red card; the others run and are written.
- A widget that breaks the contract becomes a red card (`contract: ...`), never a broken page.
- Shared data is read-only where plugins see it (`ctx.commits()`); caches are filled under a lock.
- Plugins are loaded from their file path, not from `sys.path`, and `check.py` fails a plugin that imports anything
  but the standard library and `core`: plugins cannot lean on each other.

Not guaranteed (checked by `check.py` or planned in the ROADMAP):

- Time: a plugin that never returns blocks the run (R4). `check.py` warns when a plugin is slow on the fixtures.
- Determinism: a plugin whose output depends on anything but the repository breaks deltas. `check.py` runs every
  plugin twice; `set` order across processes is planned (C9).
- Module-level state: a plugin can still change `core` objects in memory. `check.py` catches changes to the project
  settings; reviews catch the rest.

## Extension points and their reach

| You add | Files you touch | What protects the rest |
|---|---|---|
| a metric | one plugin file | `check.py`: runs it on fixtures; catalog regenerated |
| a stack pack | `packs/<stack>/` with `detect.json` | the same; `packs: "auto"` turns it on only where it fits |
| a project profile | a config and a plugin folder outside this repository | `check.py --config` runs its plugins with its settings and real tools |
| a language | `locales/<language>.json` | `check.py` lists texts missing in it |
| a data source | a plugin; a local tool through `ctx.tools` or a file | missing tool: `ToolUnavailable`, a SKIP in the check, one line on the page |
| a widget type | `core/widgets.py`, `template.html`, `show.py` | `check.py`: every type is drawn by both renderers |
| a `ctx` method | `core/context.py` and a test in `tests/` | the conformance run of every plugin |

## Control

The project is kept under control by three things that run on every change and one file that holds the plan:

1. `python -m unittest discover -s tests`: the core, the console view and the control layer itself.
2. `python check.py` (also in CI): conformance of every plugin on generated repositories (`normal`: ~35 commits over
   six years, Java, Python, tests, vendor, a merged pull request; `tiny`: one commit, no code), the catalog, the
   translations, the widget types. Exit 0 = no FAIL. With `--config`, a project's own plugins too.
3. CI on Linux, macOS and Windows with Python 3.10–3.14, ruff, CodeQL, OpenSSF Scorecard.
4. [ROADMAP.md](../ROADMAP.md): every known defect and plan item with a checkable *done when*.

`check.py` levels: **FAIL** breaks the contract (exit 1); **WARN** works but is incomplete (no `ABOUT`, a missing
translation, slow); **SKIP** could not be checked here (a local tool is missing).
