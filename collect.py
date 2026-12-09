#!/usr/bin/env python3
"""Collector: runs the plugins (metrics/, packs from the config, the project's own folders) against a git repo
and writes data/<project>/latest.json + data/<project>/history/.

Usage: python collect.py [--config project.json] [--repo PATH] [--ref BRANCH] [--tools DIR] [--out DIR]
                         [--fetch] [--only a,b] [--print-config]
Config: --config, else the REPO_PULSE_CONFIG environment variable, else generic defaults (core/project.py) for the
repository in the current folder. --repo / --ref / --tools override the config.
"""
import argparse
import datetime
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PACKS = os.path.join(HERE, 'packs')
sys.path.insert(0, HERE)

from core import history, i18n, plugins, project  # noqa: E402
from core import packs as packs_module  # noqa: E402
from core.context import Context  # noqa: E402
from core.git import Git  # noqa: E402
from core.tools import Tools  # noqa: E402


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')  # Windows console is cp1250
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--config', default=os.environ.get('REPO_PULSE_CONFIG') or None,
                        help='project config (JSON), see core/project.py; default: REPO_PULSE_CONFIG')
    parser.add_argument('--repo', help='repository path (default: config, else current folder)')
    parser.add_argument('--ref', help='branch to measure (default: config, else HEAD)')
    parser.add_argument('--tools', help='folder of local tools used by some plugins')
    parser.add_argument('--language', help='page language: en (default) or a file in locales/, e.g. ru')
    parser.add_argument('--out', help='data folder (default: data/<project>)')
    parser.add_argument('--fetch', action='store_true', help='git fetch origin <branch> first')
    parser.add_argument('--only', help='comma-separated plugin ids to run (debugging)')
    parser.add_argument('--print-config', action='store_true', help='print the effective config and exit')
    args = parser.parse_args()

    try:
        config = project.load(args.config, {'repo': args.repo, 'ref': args.ref, 'tools': args.tools,
                                              'language': args.language})
        i18n.set_language(config.language)
    except (project.ConfigError, ValueError) as error:
        print(f'config: {error}', file=sys.stderr)
        return 2
    if not os.path.isdir(config.repo) or not Git(config.repo).run('rev-parse', '--git-dir', check=False).strip():
        print(f'config: not a git repository: {config.repo}', file=sys.stderr)
        return 2

    started = time.time()
    git = Git(config.repo)
    if args.fetch and config.ref.startswith('origin/'):
        git.run('fetch', '--quiet', 'origin', config.ref.split('/', 1)[1])
    ctx = Context(git, config.ref, tools=Tools(config.tools), project=config)
    available = sorted(os.listdir(os.path.join(HERE, 'packs')))
    packs = packs_module.detect(PACKS, available, ctx) if config.packs == 'auto' else config.packs
    unknown = [pack for pack in packs if pack not in available]
    if unknown:
        print(f"config: unknown pack {', '.join(unknown)} (available: {', '.join(available)})", file=sys.stderr)
        return 2
    folders = [os.path.join(HERE, 'metrics')] + [os.path.join(PACKS, pack) for pack in packs] + config.plugins
    if args.print_config:
        print(json.dumps(dict(config.settings, packs=packs, plugin_folders=folders), ensure_ascii=False, indent=2))
        ctx.close()
        return 0
    out = args.out or os.path.join(HERE, 'data', config.slug)
    only = set(args.only.split(',')) if args.only else None

    sections = [plugins.run(plugin_id, path, ctx)
                for plugin_id, path in plugins.discover(folders, only, set(config.disable))]
    sections.sort(key=lambda section: (section['order'], section['id']))
    ctx.close()
    today = datetime.date.fromtimestamp(ctx.now)
    history_dir = os.path.join(out, 'history')
    history.fill(sections, history.load(history_dir, today), today)

    head = git.run('log', '-1', '--format=%h\x1f%ci', config.ref).strip().split('\x1f')
    snapshot = {'generated': ctx.now, 'project': config.name, 'ref': config.ref, 'language': config.language,
                'head': {'sha': head[0], 'date': head[1]},
                'took': round(time.time() - started, 1), 'sections': sections}

    os.makedirs(history_dir, exist_ok=True)
    with open(os.path.join(out, 'latest.json'), 'w', encoding='utf-8') as file:
        json.dump(snapshot, file, ensure_ascii=False, indent=1)
    with open(os.path.join(history_dir, today.isoformat() + '.json'), 'w', encoding='utf-8') as file:
        json.dump({'generated': ctx.now, 'values': history.entry(sections)}, file, ensure_ascii=False)

    failed = [section['id'] for section in sections if section['error']]
    for section in sections:
        mark = 'FAIL' if section['error'] else 'ok  '
        print(f"{mark} {section['id']:<20} {section['took']:>5}s  {section['error'] or ''}")
    print(f"{'ok' if not failed else 'partial'}: {os.path.join(out, 'latest.json')} ({snapshot['took']} s, head {head[0]})")
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
