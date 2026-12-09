"""Stack packs (packs/<name>/): plugin folders for one stack. With "packs": "auto" a pack is on when its
detect.json matches the repository: {"extensions": [".java"], "min_files": 20} = at least 20 non-vendor files
with those extensions at the measured branch head. A pack without detect.json is never picked automatically.
"""
import json
import os


def detect(root, names, ctx):
    files = [path for path in ctx.files(ctx.revision('now')) if not ctx.paths.is_vendor(path)]
    picked = []
    for name in names:
        path = os.path.join(root, name, 'detect.json')
        if not os.path.isfile(path):
            continue
        with open(path, encoding='utf-8') as file:
            rule = json.load(file)
        extensions = tuple(rule.get('extensions', ()))
        if extensions and sum(path.endswith(extensions) for path in files) >= rule.get('min_files', 1):
            picked.append(name)
    return picked
