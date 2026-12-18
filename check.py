#!/usr/bin/env python3
"""Health check of repo-pulse and of a project's own plugins: run it before a commit, CI runs it on every push.

  python check.py                          built-in plugins, catalog, translations
  python check.py --config my-project.json   plus the project's plugin folders, with its settings and tools
  python check.py --plugins ../my-plugins    plus these plugin folders
  python check.py --write-catalog          regenerate docs/METRICS.md from the plugins

What is checked:
  plugins       every plugin runs on two generated repositories (normal, tiny): no error, valid widgets, the same
                output twice, project settings untouched; imports only the standard library and core; TITLE, ORDER,
                collect, docstring and ABOUT present. A plugin whose local tool is missing is SKIP, not FAIL.
  catalog       docs/METRICS.md matches the plugins
  translations  every t('...') text of the code is in each locales/<language>.json
  widget types  every widget type of core/widgets.py is drawn by template.html and show.py

Exit code: 0 no FAIL (WARN and SKIP allowed; --strict fails on WARN too), 1 FAIL, 2 bad arguments or config.
"""
import argparse
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from core import catalog, conformance, i18n, project, widgets  # noqa: E402
from core.tools import Tools  # noqa: E402

CATALOG = os.path.join(HERE, 'docs', 'METRICS.md')
RENDERERS = {'template.html': r'^\s+{kind}\(widget\) \{{', 'show.py': r'^\s+def {kind}\(self, widget\):'}  # draw functions


def _code_files():
    return sorted(path for pattern in ('*.py', 'core/*.py', 'metrics/*.py', 'packs/*/*.py')
                  for path in glob.glob(os.path.join(HERE, pattern)))


def check_catalog(write):
    text = catalog.markdown(catalog.entries(catalog.builtin_folders(HERE), HERE))
    if write:
        with open(CATALOG, 'w', encoding='utf-8', newline='\n') as file:
            file.write(text)
        return [conformance.Finding('ok', 'catalog', f'written: {os.path.relpath(CATALOG, HERE)}')]
    if catalog.is_current(CATALOG, text):
        return []
    return [conformance.Finding('FAIL', 'catalog', 'docs/METRICS.md is out of date: python check.py --write-catalog')]


def check_translations():
    findings = []
    for language in i18n.available()[1:]:
        for text, files in sorted(conformance.untranslated(_code_files(), language).items()):
            where = ', '.join(sorted({os.path.relpath(path, HERE).replace(os.sep, '/') for path in files}))
            findings.append(conformance.Finding('WARN', f'locales/{language}', f'missing "{text}" ({where})'))
    return findings


def check_widget_types():
    findings = []
    for name, pattern in RENDERERS.items():
        with open(os.path.join(HERE, name), encoding='utf-8') as file:
            source = file.read()
        findings += [conformance.Finding('FAIL', name, f"does not draw widget type '{kind}'")
                     for kind in widgets.TYPES if not re.search(pattern.format(kind=kind), source, re.MULTILINE)]
    return findings


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--config', help="project config: its plugin folders, settings and tools are checked too")
    parser.add_argument('--plugins', nargs='*', default=[], help='more plugin folders to check')
    parser.add_argument('--only', help='comma-separated plugin ids')
    parser.add_argument('--write-catalog', action='store_true', help='regenerate docs/METRICS.md and exit')
    parser.add_argument('--strict', action='store_true', help='WARN fails too')
    parser.add_argument('--quiet', action='store_true', help='print only problems and the summary')
    args = parser.parse_args()

    if args.write_catalog:
        print(check_catalog(write=True)[0].text)
        return 0
    try:
        config = project.load(args.config)
    except project.ConfigError as error:
        print(f'config: {error}', file=sys.stderr)
        return 2
    folders = catalog.builtin_folders(HERE) + config.plugins + [os.path.abspath(folder) for folder in args.plugins]
    missing = [folder for folder in folders if not os.path.isdir(folder)]
    if missing:
        print(f"plugins: no such folder: {', '.join(missing)}", file=sys.stderr)
        return 2

    only = set(args.only.split(',')) if args.only else None
    found, findings = conformance.check_plugins(folders, config, Tools(config.tools), only=only)
    findings += check_catalog(write=False) + check_translations() + check_widget_types()

    failing = {'FAIL', 'WARN'} if args.strict else {'FAIL'}
    order = {'FAIL': 0, 'WARN': 1, 'SKIP': 2}
    for finding in sorted(findings, key=lambda item: (order.get(item.level, 3), item.plugin)):
        if not args.quiet or finding.level in failing:
            print(f'{finding.level:<4} {finding.plugin:<20} {finding.text}')
    counts = {level: sum(finding.level == level for finding in findings) for level in order}
    clean = len({plugin_id for plugin_id, _ in found} - {finding.plugin for finding in findings})
    print(f"checked {len(found)} plugins ({clean} clean), catalog, translations, widget types: "
          f"{counts['FAIL']} FAIL, {counts['WARN']} WARN, {counts['SKIP']} SKIP")
    return 1 if any(finding.level in failing for finding in findings) else 0


if __name__ == '__main__':
    sys.exit(main())
