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
