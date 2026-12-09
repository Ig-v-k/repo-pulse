#!/usr/bin/env python3
"""Renderer: self-contained console-style pages from the collected data, one per project.

  data/<project>/latest.json -> site/<project>.html
  site/index.html            -> list of the projects (name, branch, time, errors)

Usage: python render.py [--data-dir data] [--site-dir site] [--language en]
Page texts come in the language each project was collected in; the list page takes the first project's language.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from core import i18n  # noqa: E402


def _json(value):
    return json.dumps(value, ensure_ascii=False).replace('</', '<\\/')


def page(template, data, language='en'):
    return (template.replace('/*__DATA__*/null', _json(data))
            .replace('/*__UI__*/{}', _json(i18n.table(language)))
            .replace("/*__LANGUAGE__*/'en'", _json(language)))


def write(path, html):
    with open(path, 'w', encoding='utf-8', newline='\n') as file:
        file.write(html)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--data-dir', default=os.path.join(HERE, 'data'))
    parser.add_argument('--site-dir', default=os.path.join(HERE, 'site'))
    parser.add_argument('--language', help='language of every page (default: the one each project was collected in)')
    args = parser.parse_args()

    with open(os.path.join(HERE, 'template.html'), encoding='utf-8') as file:
        template = file.read()
    os.makedirs(args.site_dir, exist_ok=True)

    projects = []
    for slug in sorted(os.listdir(args.data_dir)) if os.path.isdir(args.data_dir) else []:
        latest = os.path.join(args.data_dir, slug, 'latest.json')
        if not os.path.isfile(latest):
            continue
        with open(latest, encoding='utf-8') as file:
            data = json.load(file)
        language = args.language or data.get('language', 'en')
        write(os.path.join(args.site_dir, slug + '.html'), page(template, data, language))
        projects.append({'language': language, 'page': slug + '.html', 'project': data.get('project', slug), 'ref': data['ref'],
                         'generated': data['generated'], 'head': data['head'],
                         'failed': sum(1 for section in data['sections'] if section['error'])})
        print(f"ok: {os.path.join(args.site_dir, slug + '.html')}")

    language = args.language or (projects[0]['language'] if projects else 'en')
    write(os.path.join(args.site_dir, 'index.html'), page(template, {'projects': projects}, language))
    print(f"ok: {os.path.join(args.site_dir, 'index.html')} ({len(projects)} projects)")


if __name__ == '__main__':
    main()
