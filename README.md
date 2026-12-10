# repo-pulse

[![ci](https://github.com/Ig-v-k/repo-pulse/actions/workflows/ci.yml/badge.svg)](https://github.com/Ig-v-k/repo-pulse/actions/workflows/ci.yml)
[![codecov](https://codecov.io/gh/Ig-v-k/repo-pulse/branch/main/graph/badge.svg)](https://codecov.io/gh/Ig-v-k/repo-pulse)
[![CodeQL](https://github.com/Ig-v-k/repo-pulse/actions/workflows/codeql.yml/badge.svg)](https://github.com/Ig-v-k/repo-pulse/actions/workflows/codeql.yml)
[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/Ig-v-k/repo-pulse/badge)](https://scorecard.dev/viewer/?uri=github.com/Ig-v-k/repo-pulse)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![Hits-of-Code](https://hitsofcode.com/github/Ig-v-k/repo-pulse?branch=main)](https://hitsofcode.com/github/Ig-v-k/repo-pulse/view?branch=main)

[![Python 3.10-3.14](https://img.shields.io/badge/python-3.10%20%E2%80%93%203.14-3776ab?logo=python&logoColor=white)](https://github.com/Ig-v-k/repo-pulse/actions/workflows/ci.yml)
[![Linux | macOS | Windows](https://img.shields.io/badge/os-linux%20%7C%20macos%20%7C%20windows-informational)](https://github.com/Ig-v-k/repo-pulse/actions/workflows/ci.yml)
[![Dependencies: 0](https://img.shields.io/badge/dependencies-0-brightgreen)](#quick-start)
[![Last commit](https://img.shields.io/github/last-commit/Ig-v-k/repo-pulse/main)](https://github.com/Ig-v-k/repo-pulse/commits/main)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

A local, plain-text dashboard of any git repository: numbers, changes against 24 h / 7 days ago, and a 12-week
trend in the tooltip. It looks like a console, not a BI tool: no charts, no icons, no sign-up.

![repo-pulse on google/gson](docs/screenshot.png)

- **Local only.** It reads your clone with `git` and writes a static HTML page. Nothing leaves your machine.
- **Zero setup.** Point it at a repository and run. Python 3.10+ and git, no packages to install.
- **History for free.** Most metrics are recomputed on past revisions, so the trends are there on day one.
- **Pluggable.** A metric is one Python file. A broken plugin shows a red card, the rest of the page still works.

## Quick start

```
git clone https://github.com/Ig-v-k/repo-pulse.git
cd repo-pulse
python update.py --repo ../path/to/your/project --open
```

`update.py` fetches the branch, collects the metrics into `data/<project>/` and builds `site/<project>.html` and
`site/index.html` (the list of all your projects). Run it again any time, or schedule it (cron, Windows Task
Scheduler: `scheduled.cmd`); the pages reload themselves every 30 minutes.

The page is a self-contained file, no server needed. To look at it from another device, serve the folder:
`python -m http.server -d site`.

## In the terminal

The same page as text, for a server without a browser or a quick look:

```
python update.py --repo ../path/to/your/project --show    collect and print
python show.py                                            the only project, or the list of projects
python show.py shop --details                             one project, plus hints, 12-week trends and pace
```

Colours follow the page and switch off when the output is not a terminal, with `NO_COLOR=1` or `--color never`.

## What it shows

| Section | Metrics |
|---|---|
| Summary | the biggest changes for better and for worse, across all sections |
| Repository | commits, age, branch head |
| Activity | commits, authors, tasks, merged PRs, lines and files changed; bug-fix share, commits with tests |
| Files | code files and lines (without tests and vendor), test files, test-to-code ratio, main file types |
| Hotspots | modules changed most in the last 30 days |
| Bus factor | modules where one person makes ≥ 80 % of the commits (no names shown) |
| Stale code | files nobody touched for 5+ years |
| When commits happen | weekday × hour, share outside 8–18 and at weekends |
| Java (pack) | test classes, `@Test` methods, god classes, `catch (Exception)`, `printStackTrace`, TODO, size |

Stack packs turn on by themselves when the repository fits (`packs/java/detect.json`: 20+ `.java` files).

## Configuration

Without a config, generic defaults apply: Conventional Commits, usual test folders, `node_modules` and `vendor`
skipped. For your own conventions, write a JSON file and pass `--config my-project.json` (or set
`REPO_PULSE_CONFIG`). Every key is optional; lists replace the defaults.

```json
{
  "name": "shop",
  "repo": "../shop",
  "ref": "origin/main",
  "language": "en",
  "packs": "auto",
  "plugins": ["plugins"],
  "disable": ["80_heatmap"],
  "commits": {"task": "SHOP-\\d+", "type": "^(\\w+):", "bug_types": ["fix"], "pull_request": "^Merge pull request #"},
  "paths": {"tests": ["*/test/*"], "vendor": ["*/vendor/*"], "not_code": ["docs/*"], "code": [".java", ".ts"]},
  "modules": {"depth": 2, "rules": [{"after": "shop", "depth": 2, "prefix": "java:"}]},
  "options": {"stale_code": {"years": 3}}
}
```

- `language`: page language, `en` or a file in `locales/` (`ru` ships with the tool).
- `packs`: `"auto"` (default) or a list, e.g. `["java"]`.
- `plugins`: your own plugin folders. A plugin with the id of a built-in one replaces it.
- `commits`: how to find task keys, the commit type, bug-fix types and merged pull requests in commit subjects.
- `paths`: globs on the repository path (`*` matches `/` too).
- `modules`: how a file gets its module label for hotspots and bus factor; see `core/paths.py`.
- `options`: settings of single plugins, read with `ctx.project.option(...)`.
- Relative `repo`, `tools` and `plugins` are resolved from the config file's folder.

Keep a project's config and its private plugins in a folder of their own, outside this repository.

Other commands:

```
python collect.py --repo PATH [--ref BRANCH] [--only 10_activity] [--print-config]
python render.py
python show.py [project] [--last] [--details] [--width N] [--color auto|always|never]
python -m unittest discover -s tests
```

## Add a metric

1. Copy `metrics/_example.py` to `metrics/` (any repository), `packs/<stack>/` (one stack) or your project's plugin
   folder. Name it `NN_name.py`: `NN` is its place on the page.
2. Return widgets from `collect(ctx)`. No other file changes.

- A value you can compute on any revision: `widgets.series_metric(label, ctx.series(measure))`.
- A value known only now (an API, a database, a tool's output): `widgets.snapshot_metric(label, value)`; its deltas
  and trend come from the daily history in `data/<project>/history/`.
- `good='up'|'down'` colours the change and puts it into the summary.
- Paths and names of a project never go into a plugin: use `ctx.paths.is_test(path)`, `ctx.project.option(...)`.
- Texts are English and wrapped in `t(...)`; translations go to `locales/<language>.json`.

## Architecture

```
update.py         fetch + collect + render, one command on any OS
collect.py        config, plugins run in isolation, data/<project>/latest.json + history/
render.py         site/<project>.html per project, site/index.html with the list
show.py           the same pages in the terminal, from data/<project>/latest.json
template.html     the page: draws widget TYPES, knows no metric; the summary builds itself
core/project.py   config: defaults, merge with the file, validation
core/paths.py     test / vendor / code and the module of a path
core/packs.py     stack packs picked by detect.json
core/context.py   cached revisions, files, grep, commit log; ctx.series(measure)
core/history.py   daily values for metrics that cannot be recomputed on old revisions
core/widgets.py   widget contract (rows, bars, heatmap, text) + validate()
core/plugins.py   discovery and isolated run: an error becomes a red card
core/git.py       the only place that starts git
core/tools.py     the only place that starts local tools (config "tools")
core/i18n.py      t(text): English source, locales/<language>.json
metrics/          generic plugins, packs/<stack>/ stack plugins
```

## Contributing

Bug reports, metric ideas and pull requests are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md). Every change runs
through unit tests and a full run on this repository on Linux, macOS and Windows with Python 3.10 to 3.14.
Vulnerabilities: [SECURITY.md](SECURITY.md). Changes: [CHANGELOG.md](CHANGELOG.md).

## License

[MIT](LICENSE)
