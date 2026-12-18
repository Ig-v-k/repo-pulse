"""Conformance checks of plugins: every plugin, built-in or a project's own, is run against small generated
repositories and must keep the plugin contract. A new plugin is covered without writing a test for it.

  fixture(directory, kind)      builds a throwaway git repository ('normal' or 'tiny') with git fast-import
  check_source(path)            static checks: imports (standard library and core only), TITLE / ORDER / ABOUT
  check_run(plugin_id, path, ctx)  runs the plugin twice: no error, valid widgets, same output, shared data untouched
  about_problems(module)        the ABOUT contract (question, source, caveats, options)
  untranslated(files, language) t('...') texts of the code missing in locales/<language>.json

Results are Finding(level, plugin, text) with level FAIL, WARN or SKIP. Used by check.py and tests/.
"""
import ast
import copy
import json
import os
import subprocess
import sys
import tempfile
import time
from collections import namedtuple

from core import plugins
from core.i18n import LOCALES

Finding = namedtuple('Finding', 'level plugin text')
DAY = 86400
SLOW_SECONDS = 10  # a plugin slower than this on a fixture of ~40 commits will hurt on a real repository
ABOUT_KEYS = {'question': str, 'source': str, 'caveats': list, 'options': dict}
ABOUT_REQUIRED = ('question', 'source')
ALLOWED_IMPORTS = set(getattr(sys, 'stdlib_module_names', ())) | {'core'}

# --- fixture repositories ----------------------------------------------------------------------------------------
AUTHORS = [('Ann Example', 'ann@example.com', '+0100'), ('Bob Example', 'bob@example.com', '-0500'),
           ('Cid Example', 'cid@example.com', '+0000')]


def _java(name, lines=30):
    body = '\n'.join(f'    int field{index} = {index};' for index in range(lines))
    return f'package com.acme.shop.orders;\n\npublic class {name} {{\n{body}\n    // TODO tidy\n}}\n'


def _normal_history(now):
    """[(days ago, author index, subject, {path: content or None}, merge)] oldest first."""
    java = {f'src/main/java/com/acme/shop/orders/Order{index}.java': _java(f'Order{index}') for index in range(22)}
    history = [
        (2300, 0, 'chore: initial import', {**java, 'README.md': '# shop\n', 'legacy/Old.java': _java('Old', 10),
                                            'vendor/lib.min.js': 'var a=1;\n', 'docs/guide.md': 'guide\n'}, False),
        (400, 1, 'feat: SHOP-1 python app', {'app/main.py': 'print("hi")\n', 'tests/test_main.py': 'def test(): pass\n'},
         False),
    ]
    for step in range(30):  # about one commit every 3 days, the last ones inside 24 h and 7 days
        days = 95 - step * 3.2
        author = step % 3 if step % 5 else 0  # Ann dominates: a bus-factor module
        index = step % 22
        subject = ('fix(orders): SHOP-{task} null check' if step % 4 == 0 else 'feat: SHOP-{task} more fields').format(
            task=10 + step)
        changes = {f'src/main/java/com/acme/shop/orders/Order{index}.java': _java(f'Order{index}', 30 + step)}
        if step % 3 == 0:
            changes['src/test/java/com/acme/shop/orders/OrderTest.java'] = (
                'public class OrderTest {\n' + '    @Test void t() {}\n' * (step + 1) + '}\n')
        history.append((days, author, subject, changes, False))
    history.append((0.2, 2, 'Merge pull request #3 from acme/fix', {'app/main.py': 'print("hello")\n'}, True))
    return [(now - int(days * DAY), author, subject, changes, merge) for days, author, subject, changes, merge in history]


def _tiny_history(now):
    return [(now - 3 * DAY, 0, 'first commit', {'README.md': 'hello\n'}, False)]


def _stream(history):
    """git fast-import input: one branch, numbered marks; a merge commit gets a side branch with one change."""
    parts, previous = [], None
    for mark, (moment, author, subject, changes, merge) in enumerate(history, start=1):
        name, email, zone = AUTHORS[author]
        ident = f'{name} <{email}> {moment} {zone}'
        side = None
        if merge and previous:
            side = 100000 + mark  # a feature branch commit made from the previous head
            parts.append(_commit('refs/heads/feature', side, ident, 'feat: side work', previous,
                                 {'app/side.py': 'x = 1\n'}))
        parts.append(_commit('refs/heads/main', mark, ident, subject, previous, changes, merge_from=side))
        previous = mark
    return ''.join(parts).encode('utf-8')


def _commit(ref, mark, ident, subject, parent, changes, merge_from=None):
    message = subject.encode('utf-8')
    lines = [f'commit {ref}', f'mark :{mark}', f'author {ident}', f'committer {ident}', f'data {len(message)}', subject]
    if parent:
        lines.append(f'from :{parent}')
    if merge_from:
        lines.append(f'merge :{merge_from}')
    text = '\n'.join(lines) + '\n'
    for path, content in changes.items():
        if content is None:
            text += f'D {path}\n'
        else:
            data = content.encode('utf-8')
            text += f'M 100644 inline {path}\ndata {len(data)}\n{content}\n'
    return text + '\n'


def fixture(directory, kind='normal', now=None):
    """A git repository in directory with branch main; returns its path. kind: 'normal' (~35 commits over 6 years,
    Java + Python + tests + vendor + a merged pull request) or 'tiny' (one commit, no code)."""
    now = int(now or time.time())
    history = _normal_history(now) if kind == 'normal' else _tiny_history(now)
    quiet = {'capture_output': True, 'cwd': directory, 'check': True}
    subprocess.run(['git', 'init', '--quiet', directory], capture_output=True, check=True)
    subprocess.run(['git', 'symbolic-ref', 'HEAD', 'refs/heads/main'], **quiet)
    subprocess.run(['git', 'fast-import', '--quiet', '--date-format=raw'], input=_stream(history), **quiet)
    return directory


# --- static checks -----------------------------------------------------------------------------------------------
def about_problems(module):
    """Problems of the module's ABOUT dict; a missing ABOUT is one problem."""
    about = getattr(module, 'ABOUT', None)
    if not isinstance(about, dict):
        return ['no ABOUT dict (question, source, caveats): the catalog cannot describe it']
    problems = [f'ABOUT has no {key}' for key in ABOUT_REQUIRED if not about.get(key)]
    for key, value in about.items():
        if key not in ABOUT_KEYS:
            problems.append(f'ABOUT has unknown key {key} (known: {", ".join(ABOUT_KEYS)})')
        elif not isinstance(value, ABOUT_KEYS[key]):
            problems.append(f'ABOUT {key} must be a {ABOUT_KEYS[key].__name__}')
    return problems


def check_source(plugin_id, path):
    """Static checks of one plugin file; no code of the plugin is run except its module level."""
    findings = []
    with open(path, encoding='utf-8') as file:
        tree = ast.parse(file.read(), path)
    for node in ast.walk(tree):
        names = ([alias.name for alias in node.names] if isinstance(node, ast.Import)
                 else [node.module or ''] if isinstance(node, ast.ImportFrom) and not node.level else [])
        for name in names:
            if name.split('.')[0] not in ALLOWED_IMPORTS:
                findings.append(Finding('FAIL', plugin_id, f'imports {name}: plugins use only the standard library '
                                                           'and core (no packages, no other plugins)'))
        if isinstance(node, ast.ImportFrom) and node.level:
            findings.append(Finding('FAIL', plugin_id, 'relative import: a plugin is one file and imports no siblings'))
    try:
        module = plugins.load(plugin_id, path)
    except Exception as error:  # noqa: BLE001 - reported, the other plugins go on
        return findings + [Finding('FAIL', plugin_id, f'cannot be imported: {type(error).__name__}: {error}')]
    for name in ('TITLE', 'ORDER', 'collect'):
        if not hasattr(module, name):
            findings.append(Finding('FAIL', plugin_id, f'has no {name}'))
    if not (module.__doc__ or '').strip():
        findings.append(Finding('WARN', plugin_id, 'no module docstring: say what it measures'))
    findings += [Finding('WARN', plugin_id, problem) for problem in about_problems(module)]
    return findings


# --- run checks --------------------------------------------------------------------------------------------------
def _frozen(ctx):
    return copy.deepcopy(ctx.project.settings)


def check_run(plugin_id, path, ctx):
    """Runs the plugin twice on ctx (a fixture). FAIL: error section, changed output, changed config; SKIP: it needs
    a local tool that is not there; WARN: slow."""
    settings = _frozen(ctx)
    first = plugins.run(plugin_id, path, ctx)
    if first['error']:
        if first['error'].startswith('ToolUnavailable'):
            return [Finding('SKIP', plugin_id, first['error'].split(': ', 1)[-1])]
        return [Finding('FAIL', plugin_id, first['error'])]
    findings = []
    second = plugins.run(plugin_id, path, ctx)
    if second['error'] or json.dumps(second['widgets'], sort_keys=True) != json.dumps(first['widgets'], sort_keys=True):
        findings.append(Finding('FAIL', plugin_id, 'second run gave other widgets: output must depend only on the '
                                                   'repository (history keys and trends break otherwise)'))
    if _frozen(ctx) != settings:
        findings.append(Finding('FAIL', plugin_id, 'changed ctx.project settings: shared by every plugin'))
    if not first['widgets']:
        findings.append(Finding('WARN', plugin_id, 'returned no widgets'))
    if first['took'] > SLOW_SECONDS:
        findings.append(Finding('WARN', plugin_id, f"took {first['took']} s on a small fixture"))
    return findings


def check_plugins(folders, project, tools, kinds=('normal', 'tiny'), only=None):
    """Every plugin of the folders: static checks, then a run on each fixture kind. [Finding]"""
    from core.context import Context  # here: core.context imports core.project, keep this module light to import
    from core.git import Git
    found = plugins.discover(folders, only)
    findings = []
    for plugin_id, path in found:
        findings += check_source(plugin_id, path)
    with tempfile.TemporaryDirectory(prefix='repo-pulse-check-') as root:
        for kind in kinds:
            repo = fixture(os.path.join(root, kind), kind)
            ctx = Context(Git(repo), 'main', tools=tools, project=project)
            try:
                for plugin_id, path in found:
                    findings += [finding._replace(text=f'[{kind}] {finding.text}')
                                 for finding in check_run(plugin_id, path, ctx)]
            finally:
                ctx.close()
    return found, findings


# --- translations ------------------------------------------------------------------------------------------------
def texts(path):
    """English source texts of t('...') calls with a literal first argument."""
    with open(path, encoding='utf-8') as file:
        tree = ast.parse(file.read(), path)
    found = set()
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and node.args and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)
                and getattr(node.func, 'id', getattr(node.func, 'attr', None)) == 't'):
            found.add(node.args[0].value)
    return found


def untranslated(files, language):
    """{text: [files]} of t('...') texts missing in locales/<language>.json."""
    with open(os.path.join(LOCALES, language + '.json'), encoding='utf-8') as file:
        known = set(json.load(file))
    missing = {}
    for path in files:
        for text in texts(path) - known:
            missing.setdefault(text, []).append(path)
    return missing
