# Changelog

All notable changes are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
versions follow [Semantic Versioning](https://semver.org/).

## Unreleased

### Added

- Static HTML dashboard of any git repository: `python update.py --repo PATH --open`.
- Console view of the same data: `show.py`, `update.py --show`.
- Metrics: repository, activity, files, hotspots, bus factor, stale code, commit heatmap; Java stack pack.
- 12-week trends recomputed on past revisions; daily history for snapshot metrics.
- Plugins run in isolation: a failing plugin becomes a red card, the rest of the page still works.
- English and Russian (`locales/ru.json`).
- CI on Linux, macOS and Windows with Python 3.10–3.14, ruff, coverage, CodeQL and OpenSSF Scorecard.
- `check.py`: every plugin (built-in or a project's own, `--config`) runs on two generated repositories and must
  keep the contract; also the catalog, translations and widget types. Runs in CI.
- `ABOUT` in plugins (question, source, options, caveats) and the generated catalog `docs/METRICS.md`.
- `docs/ARCHITECTURE.md`, `docs/PLUGINS.md`, `ROADMAP.md`.

### Fixed

- `sys.exit()` in a plugin ended the whole run; now it is that plugin's red card.
- `ctx.commits()` was a shared mutable list: one plugin could change another's numbers. Now read-only.
- Hotspots and bus factor listed equal values in a different order on every run.
