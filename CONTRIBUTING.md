# Contributing

Thanks for taking the time. Issues and pull requests are welcome.

## Ground rules

- **No runtime dependencies.** repo-pulse runs on plain Python 3.10+ and git. Development tools (ruff, coverage)
  are fine; a `pip install` for users is not.
- **Local only.** Nothing is sent anywhere, no telemetry.
- **Plain text.** The page and the console view stay text and numbers: no charts, no icons.
- **One metric, one file.** A new metric is a plugin in `metrics/`, `packs/<stack>/` or your own folder; the core and
  `template.html` know widget types, never single metrics. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
- **No project specifics.** Paths, names and conventions of one project go to its config, never into a plugin.

## Before a pull request

```
python -m unittest discover -s tests
python check.py
ruff check .
python collect.py --repo . --ref HEAD && python render.py && python show.py --color never
```

- Add or update a test for the behaviour you change (`tests/`). A new plugin: see [docs/PLUGINS.md](docs/PLUGINS.md);
  after changing a plugin's docstring or `ABOUT`, run `python check.py --write-catalog`.
- A defect you found but do not fix goes to [ROADMAP.md](ROADMAP.md) with a *done when*.
- New user-facing texts are English and wrapped in `t(...)`; add the Russian line to `locales/ru.json` if you can.
- Keep a line in [CHANGELOG.md](CHANGELOG.md) under "Unreleased".
- One topic per pull request; describe what changes for the user.

CI runs the same checks on Linux, macOS and Windows with Python 3.10 to 3.14.

## Reporting bugs

Open an issue with the command you ran, the output of `python collect.py ... ` (the `FAIL` lines matter most), your
OS and Python version. Do not paste private repository names or paths if you do not want them public.

## Security

See [SECURITY.md](SECURITY.md); please do not open public issues for vulnerabilities.
