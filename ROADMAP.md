# Roadmap

The living plan of repo-pulse: known defects, the control layer, metrics and data sources still missing. It is the
one place to look before starting work, and the place to write a finding down.

How this file is kept:

- Every item has an id, a reason and a **done when** that can be checked: a test, a command, a measurable result.
- An item is ticked only together with its evidence: the commit, the test, the number. The user-visible part also
  goes to [CHANGELOG.md](CHANGELOG.md).
- New findings (a wrong number, a confusing card, a slow plugin) become items here, not comments in code.
- Ids never change and are never reused; a dropped item stays, struck through, with the reason.
- `python check.py` must pass at every commit: it is the automatic part of this control (see
  [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#control)).

Status: `[ ]` open · `[~]` started · `[x]` done · `[-]` dropped.

## R. Correctness: numbers that are wrong or unstable today

- [ ] **R1 History is keyed by the translated label.** `data/<project>/history/` stores `section/label`, and the
  label is already translated by `t()`. Switching the language or rewording a label silently restarts every
  snapshot trend. *Done when:* a row has a stable key (the English source text, or `key=` in `widgets.metric`), a
  test collects the same fixture in `en` and `ru` and gets identical history keys, and old history files are still
  read.
- [ ] **R2 Authors are not merged through `.mailmap`.** `%an` is the raw name: one person with two names counts as
  two authors and halves their bus-factor share. *Done when:* the log uses `%aN`, and a fixture with one person under
  two names (plus a `.mailmap`) gives 1 author.
- [ ] **R3 The heatmap uses the time zone of the machine that runs repo-pulse.** `time.localtime(author_time)` moves
  an author in UTC−5 by six hours for a user in UTC+1. *Done when:* the author's own offset (`%ai`) is used, and the
  fixture commits made at 09:00 +0100 and at 09:00 −0500 both land in hour 9.
- [ ] **R4 A hanging plugin hangs the whole run.** Threads cannot be stopped; only `ctx.tools.run` has a timeout.
  *Done when:* a plugin running longer than `options.<plugin>.timeout` (default 300 s) becomes a red card and the
  other sections are still written (plugin in a child process, or a watchdog that writes the partial result).
- [ ] **R5 `00_repo` reads the whole log to find the first commit.** `git log --reverse` walks every commit.
  *Done when:* it uses `git rev-list --max-parents=0` (the oldest root), and the section takes under 1 s on a
  repository with 100 000 commits.
- [ ] **R6 The Java pack counts things that are not Java.** `packs/java/40_size` counts JS files and `docs/ADR`
  folders. *Done when:* the Java pack greps only `.java`, and JS and ADR counts live in generic plugins (M8, M12).
- [ ] **R7 One year of commit log is hard-coded.** `ctx.commits()` stops at 365 days, so year-over-year comparisons
  and longer bus-factor windows are impossible. *Done when:* the window is a config value (`history_days`) and plugins
  ask `ctx.window()` for what they need.
- [x] **R8 Order of equal values changed between runs.** Hotspots and bus factor kept ties in `set` order, which
  depends on Python's hash seed: two runs on the same commit drew different pages. Fixed: ties sorted by module name.

## C. Control: adding a module must not break another

- [x] **C1 Conformance of every plugin.** `python check.py` runs each plugin (built-in, a pack, a project's own) on
  two generated repositories: no error, valid widgets, the same output twice, project settings untouched, imports only
  the standard library and `core`. `tests/test_conformance.py` runs it in CI, so a new plugin is tested without a test
  of its own.
- [x] **C2 Generated metrics catalog.** [docs/METRICS.md](docs/METRICS.md) is built from each plugin's `TITLE`,
  `ORDER`, docstring and `ABOUT`; CI fails when it is out of date.
- [x] **C3 `ABOUT` contract.** A plugin says which question it answers, where the data comes from, its options and
  how the number can mislead. Missing `ABOUT` is a warning (built-in plugins must have it).
- [x] **C4 Isolation holes closed.** `sys.exit()` in a plugin was not caught and ended the run; `ctx.commits()` was a
  shared mutable list. Now a plugin's `SystemExit` becomes its own red card, and commits are read-only.
- [x] **C5 Widget types are drawn everywhere.** A new type must be added in `core/widgets.py`, `template.html` and
  `show.py`; `check.py` fails when a renderer misses one. This is the only change that is not local to one file.
- [x] **C6 Profiles are checked with their real tools.** `python check.py --config my-project.json` runs the
  project's own plugins with its settings and its local tools: a tool whose command line changed is a FAIL in
  the check, before it is a red card on the page. A missing tool is SKIP.
- [ ] **C7 Versioned data format.** `latest.json` has no version: `show.py`, `template.html` and anything reading the
  data cannot tell an old file from a broken one. *Done when:* `latest.json` carries `"format": 1`, and `show.py` and
  `render.py` refuse an unknown major version with one clear line.
- [ ] **C8 Health of the tool itself on the page.** Each section's `took` and `error` are stored, but nobody sees a
  plugin getting slower or failing every third day. *Done when:* the footer of a project page lists plugins that
  failed or were 2× slower than their median over the last 14 runs (from the history), and nothing when all is well.
- [ ] **C9 Different hash seeds in the conformance check.** R8 slipped through C1 because both runs share one
  process. *Done when:* the second run of the check happens in a child process with another `PYTHONHASHSEED`, and a
  plugin that orders a `set` fails it.

## M. Metrics still missing (git only, no new source needed)

Each one is a plugin file. The question it answers comes first; the formula is a proposal.

| Id | Question | Measure | Can mislead |
|---|---|---|---|
| M1 | Which parts are secretly coupled? | change coupling: pairs of modules changed in the same commit, support ≥ 5 commits, confidence ≥ 50 %; across module borders only | big refactoring commits; cap the files per commit |
| M2 | How much fresh code is rewritten at once? | rework: lines changed in files that were already changed in the 21 days before, as a share of all changed lines | moving code looks like rework |
| M3 | How long does a change take to reach the branch? | lead time: for each first-parent merge, merge time minus the oldest commit of the merged side; median and p90 per 30 days | squash merges have no side branch; then show "n/a", not 0 |
| M4 | Are changes small enough to review? | commit size: median and p90 of changed lines per commit, share of commits over 500 lines | generated files and lock files: use paths.vendor |
| M5 | How much knowledge has already left? | share of code files whose main author made no commit in the last 6 months | needs `.mailmap` (R2) to be fair |
| M6 | Does the team follow its own conventions? | share of subjects matching `commits.type`; share with a task key; reverts per 30 days | depends on the config regexes being right |
| M7 | How often does a change need a fix soon after? | follow-up fixes: commits of a bug type touching a file within 7 days after a non-bug commit touched it | a proxy, not a defect count: show cases, not a rate per person |
| M8 | Is the documentation kept alive? | docs changes per code change (30 days); files in docs folders; age of the README against the age of the code | a big docs import |
| M9 | How old are the dependencies? | manifests (`package.json`, `pom.xml`, `pyproject.toml`, `go.mod` …): number of declared dependencies, days since the last change | a manifest change is not an update of every library |
| M10 | Does the team grow and keep people? | authors with a first commit in the last 90 days; authors gone silent for 90 days (counts only, no names) | bots and merges by a release manager: exclude by config |
| M11 | What changed, in one sentence? | phrases over the history: streaks, records, forecasts ("zero in ~N weeks"), anomalies over 2σ | short history: say "too little history" instead |
| M12 | Stack packs beyond Java | `packs/python` (tests, type hints, `except:`, `# type: ignore`), `packs/js` (tests, `any`, `eslint-disable`, `console.log`), each with `detect.json` | regex counts, same as the Java pack |

## X. Data sources and how to compare them

Git alone says where and how often code changes, not whether it works. The strongest signals come from joining
git with one more source on a shared key, and the keys already exist in the config:

| Key | From | Joins |
|---|---|---|
| module | `ctx.paths.module_of(path)` | anything that names a file: coverage, test reports, linters, stack traces |
| task | `commits.task` regex | issue tracker, pull requests, release notes |
| time | commit time, history day | builds, deployments, incidents |

Rules for every source plugin: local first (a file the project's own build already writes, or a read-only API with a
token from an environment variable); one source = one plugin; no access = one red line, the rest works; no personal
names; the data stays in `data/`.

Rules for every comparison (from experience: correlations on small numbers mislead):

- Show **cases**, not scores: "module X: 14 commits in 30 days, 1 author, 0 test changes" beats "risk 0.83".
- Every number has its denominator ("3 of 41 modules"), every share its base.
- No ranking of people. No correlation coefficients until there are hundreds of data points.
- A join that cannot be made (a source missing) says which source it needs.

- [ ] **X1 Facts: a contract for joins.** Today a plugin can only reach another plugin's numbers by importing it,
  which breaks independence. Proposal: a plugin may return `facts` (named values keyed by module or task, e.g.
  `hotspots.commits_30d[module]`); a join plugin declares `NEEDS = [...]` and runs in a second phase with
  `ctx.facts(name)`; a missing fact makes its card say which plugin it needs. *Done when:* one join plugin (X2) works
  on facts of two plugins, and with one of them disabled it shows "needs …" instead of an error.
- [ ] **X2 Risk cases (git × git).** Hot module (M: commits 30 d) × one owner (bus factor ≥ 80 %) × no test change in
  those commits → a list of cases with their numbers. *Done when:* the card lists at most 5 cases with denominators
  and the fixture's dominated module is one of them.
- [ ] **X3 Local reports of the build (git × build).** Read files the project already produces, by globs in the
  config: coverage (Cobertura and JaCoCo XML, lcov), JUnit XML (tests, failures, time, tests that failed and passed
  in the last N runs = flaky), SARIF (one format for most linters: ESLint, Semgrep, CodeQL, PMD, Ruff). Join by module:
  "hot and uncovered", "warnings where the code changes". Snapshot metrics, history from `data/`. *Done when:* each
  format has a plugin with a fixture file in `tests/`, and a missing file is a dim line, not an error.
- [ ] **X4 Issue tracker by task key (git × issues).** Opt-in, read-only, cached in `data/<project>/cache/`: GitHub,
  GitLab, Jira. Gives: issues closed per week, time from the first commit of a task to the issue being done, bug issues
  per module (files of the commits that name the bug), reopened issues. *Done when:* a cache file replaces the network
  in tests, and without a token the card says how to turn it on.
- [ ] **X5 Pull requests and review (git × review).** Git-only part first (M3 lead time, PR size from merge commits),
  the API part later: time to first review, reviewers per PR, PRs merged without review. *Done when:* the git-only part
  works on a GitHub-style and a Bitbucket-style merge history (`commits.pull_request`).
- [ ] **X6 Runtime (git × logs).** Optional plugin over a log file glob: exceptions per day and per module (stack
  frame path → `module_of`). The join "changed this week and throwing more" is the most direct signal of a bad change.
  *Done when:* it works on a fixture log and never stores log lines, only counts.
