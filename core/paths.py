"""Path classification shared by plugins (ctx.paths): what is test, vendor, code, and which module a file is in.
All rules come from the project config (core/project.py); nothing here knows a project.

Module rules ("modules": {"rules": [...]}) are tried in order, the first that gives a label wins:
  {"after": "src", "skip": ["main"], "depth": 2, "prefix": "java:", "requires": "js", "empty": "(root)"}
      folders after the first folder named `after`, without `skip`, the first `depth` of them;
      `requires`: only when that folder name is also in the path; `empty`: label when nothing is left
      (without it the rule does not apply)
  {"regex": "^app/([^/]+)/", "label": "app:{1}"}       first regex match, {1} = group 1
Fallback: the first `depth` folders, without the folders in "skip" (default: src, main, java, ...) and, with
"reverse_domain" (default on), without a Java-style package root: src/main/java/com/acme/shop/orders/A.java ->
shop/orders. A monorepo (packages/*, apps/*) gets packages/<name> from the plain folder rule. Test files get
the prefix "test:".
"""
import fnmatch
import re

REVERSE_DOMAINS = {'com', 'org', 'net', 'io', 'dev', 'edu', 'gov', 'pl', 'de', 'uk', 'fr', 'ru', 'ch', 'nl', 'it',
                   'es', 'eu', 'cz', 'se', 'no', 'fi', 'dk', 'at', 'be', 'jp', 'cn', 'br', 'us', 'ca', 'au', 'me',
                   'co', 'app', 'tech'}


def _globs(patterns):
    """One regex for a list of globs (* matches / too); an empty list never matches."""
    if not patterns:
        return re.compile(r'(?!)')
    return re.compile('|'.join(f'(?:{fnmatch.translate(pattern)})' for pattern in patterns))


class Paths:
    def __init__(self, paths, modules):
        self._code = tuple(paths['code'])
        self._tests = _globs(paths['tests'])
        self._vendor = _globs(paths['vendor'])
        self._not_code = _globs(paths['not_code'])
        self._depth = modules.get('depth', 2)
        self._skip = set(modules.get('skip', ()))
        self._reverse_domain = modules.get('reverse_domain', False)
        self._rules = [dict(rule, regex=re.compile(rule['regex'])) if 'regex' in rule else rule
                       for rule in modules.get('rules', [])]
        for rule in self._rules:
            if not isinstance(rule.get('regex' if 'regex' in rule else 'after'), (str, re.Pattern)):
                raise ValueError(f'rule needs "after" or "regex": {rule}')
            if 'regex' in rule and not isinstance(rule.get('label'), str):
                raise ValueError(f'regex rule needs "label": {rule}')
        self._cache = {}  # path -> (test, vendor, code): the same paths repeat in every revision

    def _classify(self, path):
        known = self._cache.get(path)
        if known is None:
            vendor = bool(self._vendor.match(path))
            code = path.endswith(self._code) and not vendor and not self._not_code.match(path)
            known = self._cache[path] = (bool(self._tests.match(path)), vendor, code)
        return known

    def is_test(self, path):
        return self._classify(path)[0]

    def is_vendor(self, path):
        return self._classify(path)[1]

    def is_code(self, path):
        return self._classify(path)[2]

    def module_of(self, path):
        """Short, stable module label from the rules, e.g. java:controllers/contacts, test:web:contacts."""
        directories = path.split('/')[:-1]
        prefix = 'test:' if self.is_test(path) else ''
        for rule in self._rules:
            label = self._apply(rule, path, directories)
            if label is not None:
                return prefix + label
        return prefix + self._fallback(directories)

    def _fallback(self, directories):
        if not directories:
            return '(root)'
        kept, previous_skipped, drop = [], False, 0
        for segment in directories:
            if drop:
                drop -= 1
            elif segment in self._skip:
                previous_skipped = True
                continue
            elif self._reverse_domain and previous_skipped and segment in REVERSE_DOMAINS:
                drop = 1  # com/acme after src/main/java: the package root says nothing
            else:
                kept.append(segment)
            previous_skipped = False
        return '/'.join(kept[:self._depth]) or '/'.join(directories[:self._depth])

    @staticmethod
    def _apply(rule, path, directories):
        if 'regex' in rule:
            match = rule['regex'].search(path)
            return rule['label'].format(match.group(0), *match.groups()) if match else None
        anchor = rule['after']
        if anchor not in directories or ('requires' in rule and rule['requires'] not in directories):
            return None
        rest = [segment for segment in directories[directories.index(anchor) + 1:]
                if segment not in rule.get('skip', ())][:rule.get('depth', 1)]
        if rest:
            return rule.get('prefix', '') + '/'.join(rest)
        return rule.get('prefix', '') + rule['empty'] if 'empty' in rule else None
