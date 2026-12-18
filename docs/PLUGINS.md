# Writing a plugin

A metric is one Python file. Nothing else changes: the page, the terminal view, the catalog and the checks pick it
up by themselves. The contract and `ctx` are described in [ARCHITECTURE.md](ARCHITECTURE.md).

## Steps

1. Copy [`metrics/_example.py`](../metrics/_example.py) and name it `NN_name.py` (`NN` is its place on the page):
   - `metrics/` when it works on any repository;
   - `packs/<stack>/` when it needs one stack (add `detect.json` for a new pack);
   - your project's plugin folder (`"plugins"` in its config) when it is about one project.
2. Fill in `TITLE`, `ORDER`, the docstring, `ABOUT` and `collect(ctx)`.
3. Run `python check.py` (for a project's folder: `python check.py --config my-project.json`), fix FAIL and WARN.
4. Built-in plugin: `python check.py --write-catalog`, a line in `CHANGELOG.md`, Russian texts in `locales/ru.json`.

## Pick the kind of row

| The value… | Use | Deltas and trend come from |
|---|---|---|
| can be computed on any past revision (files, lines, grep counts) | `widgets.series_metric(label, ctx.series(measure))` | recomputed on past revisions: full trend on the first run |
| is about commits in a time window | `widgets.metric(...)` over `ctx.window(...)`, previous window as the delta | the log itself |
| exists only now (a tool's output, a report file, an API) | `widgets.snapshot_metric(label, value)` | `data/<project>/history/`: a dash until there are days |
| is a ranking or a distribution | `widgets.bars(...)`, `widgets.heatmap(...)` | — |
| is a sentence | `widgets.text(widgets.line(text, tone))` | — |

`good='up'` or `good='down'` colours the change and puts it into the page summary; leave it `None` when bigger is
neither better nor worse (size, commits).

## `ABOUT`: what the catalog says about your plugin

```python
ABOUT = {
    'question': 'Which modules change most often right now?',             # required: the question it answers
    'source': 'git log of the last 30 days, code files only',              # required: where the numbers come from
    'caveats': ['Counts commits, not lines.'],                             # how the number can mislead
    'options': {'years': 'untouched for at least this many years (default 5)'},  # ctx.project.option keys
}
```

Write the caveats honestly: they are what keeps a reader from a wrong conclusion. The options are read with
`ctx.project.option('<id without NN_>', key, default)`, for `70_stale_code` that is `"options": {"stale_code": {...}}`.

## Rules (`check.py` enforces the first five)

1. Only the standard library and `core`: no packages, no imports of other plugins.
2. The same repository gives the same output: no `random`, no `time.time()` (use `ctx.now`), sort before you cut
   (`sorted(..., key=(-count, name))`, never the order of a `set` or of ties in `Counter.most_common`).
3. Read-only: do not change `ctx.commits()`, `ctx.project` or anything cached.
4. It runs on any repository, an empty one included: guard against no commits, no files, division by zero
   (`max(total, 1)`).
5. `TITLE`, `ORDER`, `collect`, a docstring and `ABOUT`.
6. Nothing of one project in a built-in plugin: paths, names and conventions come from `ctx.paths`,
   `ctx.project.commits` and `ctx.project.option(...)`.
7. Texts are English and wrapped in `t(...)`; placeholders as `t('{count} commits', count=n)`.
8. No personal names on the page: counts and modules, not people.
9. Expensive work goes through `ctx.series`, `ctx.grep`, `ctx.files`: cached and shared with other plugins.
10. A source that may be missing (a tool, a file, a token) says so in one line; the core turns a `ToolUnavailable`
    into that line for you.

## Testing beyond `check.py`

`check.py` proves the plugin keeps the contract on two generated repositories. It does not prove the numbers are
right. For that, write a test in `tests/` that builds a fixture with `core.conformance.fixture(directory)` (or your
own history through the same fast-import helpers), runs `plugins.run(...)` and asserts the values. A project's own
plugins keep their tests next to them, in the profile folder.

## A new widget type

The one change that is not local: add the builder and its `validate()` branch in `core/widgets.py`, a draw function
in `template.html` (`WIDGETS`) and one in `show.py` (`View`), and the type to `widgets.TYPES`. `check.py` fails
until both renderers draw it.
