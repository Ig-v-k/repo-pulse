"""Project profile: which repository and how its commits and paths look.

Everything project-specific lives in a JSON file (python collect.py --config my-project.json); core and generic
plugins read it from ctx.project / ctx.paths and never name a project. Keys missing in the file take the generic
defaults below, so an empty file (or no file) works for any git repository. Lists replace the default list.

  name            title on the page (default: repository folder name)
  language        language of the page: en (default) or a locales/<language>.json file, e.g. ru
  repo, ref       repository path and the branch to measure (relative paths: from the config file)
  tools           folder of local tools for ctx.tools (optional)
  commits         task / type regexes (type: one group), bug_types, pull_request (merge commit subject regex)
  paths           code (extensions), tests / vendor / not_code (globs on the repo path, * matches /)
  modules         rules for module labels, depth and skipped folders of the folder fallback (see core/paths.py)
  options         per-plugin settings: {"stale_code": {"extensions": [".py"]}}, read with ctx.project.option
  packs           built-in stack packs (packs/<name>/ of the tool), e.g. ["java"]; "auto" (default) = every pack
                  whose detect.json matches the repository's files
  plugins         the project's own plugin folders (relative: from the config file); a plugin with the id of a
                  built-in one replaces it
  disable         plugin ids to skip, e.g. ["80_heatmap"]
"""
import copy
import json
import os
import re

from core.paths import Paths

DEFAULTS = {
    'name': None,
    'language': 'en',
    'repo': '.',
    'ref': 'HEAD',
    'tools': None,
    'commits': {
        'task': r'\b[A-Z][A-Z0-9]+-\d+\b',             # Jira-style keys: ABC-123
        'type': r'^(\w+)(?:\([^)]*\))?!?:',            # Conventional Commits: feat(ui): ...
        'bug_types': ['fix'],
        'pull_request': r'^Merge pull request #',      # GitHub; GitLab: ^Merge branch .* into, Bitbucket: ^Pull request #
    },
    'paths': {
        'code': ['.java', '.kt', '.scala', '.groovy', '.js', '.jsx', '.ts', '.tsx', '.vue', '.svelte', '.py', '.rb',
                 '.go', '.rs', '.c', '.h', '.cpp', '.hpp', '.cs', '.php', '.swift', '.m', '.html', '.xhtml', '.jsp',
                 '.css', '.scss', '.sass', '.less', '.sql', '.xml', '.properties', '.sh'],
        'tests': ['test/*', 'tests/*', '*/test/*', '*/tests/*', '*/__tests__/*', '*Test.java', '*Tests.java',
                  '*Test.kt', '*_test.go', '*_test.py', 'test_*.py', '*/test_*.py', '*.test.*', '*.spec.*'],
        'vendor': ['*node_modules/*', 'vendor/*', '*/vendor/*', '*/vendors/*', '*/third_party/*',
                   '*.min.js', '*.min.css'],
        'not_code': ['docs/*', 'doc/*'],
    },
    'modules': {'depth': 2, 'rules': [], 'skip': ['src', 'main', 'test', 'java', 'kotlin', 'scala', 'groovy',
                                                     'source', 'sources'], 'reverse_domain': True},
    'options': {},
    'packs': 'auto',
    'plugins': [],
    'disable': [],
}
STRING_LISTS = {('plugins',), ('modules', 'skip'), ('disable',), ('commits', 'bug_types'), ('paths', 'code'),
                ('paths', 'tests'), ('paths', 'vendor'), ('paths', 'not_code')}
REGEXES = {('commits', 'task'), ('commits', 'type'), ('commits', 'pull_request')}


class ConfigError(ValueError):
    pass


class Project:
    def __init__(self, settings):
        self.settings = settings
        self.name = settings['name']
        self.language = settings['language']
        self.repo = settings['repo']
        self.ref = settings['ref']
        self.tools = settings['tools']
        self.commits = settings['commits']
        self.task_re = re.compile(self.commits['task'])
        self.type_re = re.compile(self.commits['type'])
        self.paths = Paths(settings['paths'], settings['modules'])
        self.packs, self.plugins, self.disable = settings['packs'], settings['plugins'], settings['disable']
        self.slug = re.sub(r'[^a-z0-9._-]+', '-', self.name.lower()).strip('-.') or 'project'  # data/<slug>, site/<slug>.html

    def option(self, plugin, key, default=None):
        """Plugin setting from "options": {plugin: {key: value}}, or the plugin's own default."""
        return self.settings['options'].get(plugin, {}).get(key, default)


def _merge(defaults, overrides, where=''):
    merged = copy.deepcopy(defaults)
    for key, value in overrides.items():
        if key not in defaults:
            raise ConfigError(f'unknown key: {where}{key}')
        if isinstance(defaults[key], dict) and key != 'options':
            if not isinstance(value, dict):
                raise ConfigError(f'{where}{key} must be an object')
            merged[key] = _merge(defaults[key], value, f'{where}{key}.')
        else:
            merged[key] = value
    return merged


def _check(settings):
    for keys in STRING_LISTS:
        value = settings
        for key in keys:
            value = value[key]
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise ConfigError(f"{'.'.join(keys)} must be a list of strings")
    for section, key in REGEXES:
        try:
            re.compile(settings[section][key])
        except (re.error, TypeError) as error:
            raise ConfigError(f'{section}.{key}: bad regex: {error}') from error
    if settings['packs'] != 'auto' and not (isinstance(settings['packs'], list)
                                            and all(isinstance(item, str) for item in settings['packs'])):
        raise ConfigError('packs must be "auto" or a list of strings')
    if not isinstance(settings['language'], str):
        raise ConfigError('language must be a string, e.g. "en"')
    if re.compile(settings['commits']['type']).groups < 1:
        raise ConfigError('commits.type needs one group: the commit type')
    if not isinstance(settings['options'], dict):
        raise ConfigError('options must be an object')


def load(path=None, overrides=None):
    """Project from a JSON file (or defaults when path is None); overrides = CLI values (None = keep)."""
    raw, base = {}, os.getcwd()
    if path:
        try:
            with open(path, encoding='utf-8') as file:
                raw = json.load(file)
        except (OSError, ValueError) as error:
            raise ConfigError(f'{path}: {error}') from error
        if not isinstance(raw, dict):
            raise ConfigError(f'{path}: top level must be an object')
        base = os.path.dirname(os.path.abspath(path))
    settings = _merge(DEFAULTS, raw)
    settings.update({key: value for key, value in (overrides or {}).items() if value is not None})
    _check(settings)
    for key in ('repo', 'tools'):
        if settings[key] and not os.path.isabs(settings[key]):
            settings[key] = os.path.normpath(os.path.join(base, settings[key]))
    settings['plugins'] = [os.path.normpath(os.path.join(base, folder)) for folder in settings['plugins']]
    missing = [folder for folder in settings['plugins'] if not os.path.isdir(folder)]
    if missing:
        raise ConfigError(f"plugins: no such folder: {', '.join(missing)}")
    settings['name'] = settings['name'] or os.path.basename(os.path.normpath(settings['repo']))
    try:
        return Project(settings)
    except (ValueError, TypeError, KeyError, re.error) as error:
        raise ConfigError(f'modules: {error}') from error
