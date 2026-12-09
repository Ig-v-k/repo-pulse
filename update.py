#!/usr/bin/env python3
"""One command on any OS: fetch the branch, collect the metrics, build the pages.

Usage: python update.py [collect.py options] [--open] [--show]
  python update.py --repo ../my-project --open     any repository, generic defaults, open the page
  python update.py --repo ../my-project --show     the same, printed in the terminal (show.py)
  python update.py --config my-project.json        a project with its own config (or REPO_PULSE_CONFIG)
"""
import os
import pathlib
import subprocess
import sys
import webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    arguments = sys.argv[1:]
    if '-h' in arguments or '--help' in arguments:
        print(__doc__)
        return 0
    open_page = '--open' in arguments
    print_page = '--show' in arguments
    arguments = [argument for argument in arguments if argument not in ('--open', '--show')]
    collected = subprocess.call([sys.executable, os.path.join(HERE, 'collect.py'), '--fetch', *arguments])
    if collected == 2:  # bad config or repository: nothing new to render
        return collected
    rendered = subprocess.call([sys.executable, os.path.join(HERE, 'render.py')])
    if open_page and rendered == 0:
        webbrowser.open(pathlib.Path(HERE, 'site', 'index.html').as_uri())
    if print_page:
        subprocess.call([sys.executable, os.path.join(HERE, 'show.py'), '--last'])
    return collected or rendered


if __name__ == '__main__':
    sys.exit(main())
