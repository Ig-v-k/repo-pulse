"""Plugin discovery and isolated execution.

A plugin is any *.py file in a plugin folder (a leading '_' disables it) with:
  TITLE = 'SECTION TITLE'
  ORDER = 50                      # position on the page
  def collect(ctx) -> list        # widgets from core.widgets
Its id is the file name without .py. Folders are read in order (built-in metrics/, packs, the project's own
folders): a later plugin with the same id replaces the earlier one, so a project can swap a built-in plugin.
A failing or contract-breaking plugin becomes an error section; the others are not affected.
Optional: ABOUT = {'question': ..., 'source': ..., 'caveats': [...], 'options': {...}} describes the plugin for
docs/METRICS.md (check.py); it is not needed to run. The full contract: docs/ARCHITECTURE.md.
"""
import importlib.util
import os
import time
import traceback

from core import widgets
from core.i18n import t


def discover(directories, only=None, disable=()):
    """[(plugin_id, path)] from the folders, sorted by id; `only` keeps, `disable` drops ids."""
    found = {}
    for directory in directories:
        for name in sorted(os.listdir(directory)):
            if name.endswith('.py') and not name.startswith('_'):
                found[name[:-3]] = os.path.join(directory, name)  # later folder wins
    return [(plugin_id, path) for plugin_id, path in sorted(found.items())
            if plugin_id not in disable and (not only or plugin_id in only)]


def load(plugin_id, path):
    spec = importlib.util.spec_from_file_location(f'metrics.{plugin_id}', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(plugin_id, path, ctx):
    started = time.time()
    section = {'id': plugin_id, 'title': plugin_id, 'order': 999, 'widgets': [], 'error': None}
    try:
        module = load(plugin_id, path)
        section['title'] = getattr(module, 'TITLE', plugin_id)
        section['order'] = getattr(module, 'ORDER', 999)
        produced = module.collect(ctx)
        problems = [problem for widget in produced for problem in widgets.validate(widget)]
        if problems:
            raise ValueError('contract: ' + '; '.join(problems))
        section['widgets'] = produced
    except KeyboardInterrupt:
        raise
    except BaseException as error:  # isolation: one plugin must never break the dashboard, sys.exit() included
        section['error'] = f'{type(error).__name__}: {error}'
        section['widgets'] = [widgets.text(widgets.line(t('ERROR: {error}', error=section['error']), 'bad'))]
        section['traceback'] = traceback.format_exc(limit=3)
    section['took'] = round(time.time() - started, 2)
    return section
