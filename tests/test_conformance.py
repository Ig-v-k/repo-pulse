"""The control layer: every built-in plugin keeps the contract, and the checks really catch broken plugins."""
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

import check  # noqa: E402
from core import catalog, conformance, plugins, project  # noqa: E402
from core.context import Context  # noqa: E402
from core.git import Git  # noqa: E402
from core.tools import Tools  # noqa: E402

GOOD = '''
"""A good plugin."""
from core import widgets
TITLE = 'GOOD'
ORDER = 1
ABOUT = {'question': 'q?', 'source': 'git log'}
def collect(ctx):
    return [widgets.text(f'{len(ctx.commits())} commits')]
'''
BROKEN = {
    'exits': 'def collect(ctx):\n    import sys\n    sys.exit(3)\n',
    'mutates': 'def collect(ctx):\n    ctx.commits()[0]["author"] = "x"\n    return []\n',
    'random': 'import random\nfrom core import widgets\n'
              'def collect(ctx):\n    return [widgets.text(str(random.random()))]\n',
    'settings': 'def collect(ctx):\n    ctx.project.settings["name"] = "other"\n    return []\n',
    'package': 'import requests  # noqa\ndef collect(ctx):\n    return []\n',
    'needs_tool': 'def collect(ctx):\n    return ctx.tools.run("nothing-here", "x.py")\n',
}


def _plugin_folder(root, sources):
    for name, source in sources.items():
        body = source if 'TITLE' in source else f'TITLE = "{name}"\nORDER = 1\n{source}'
        with open(os.path.join(root, name + '.py'), 'w', encoding='utf-8') as file:
            file.write(textwrap.dedent(body))
    return root


class FixtureTest(unittest.TestCase):
    def test_normal_fixture_has_history_code_tests_and_a_merged_pull_request(self):
        with tempfile.TemporaryDirectory() as root:
            git = Git(conformance.fixture(os.path.join(root, 'repo')))
            self.assertGreater(int(git.run('rev-list', '--count', 'main')), 30)
            self.assertIn('Merge pull request #3', git.run('log', '--merges', '--format=%s', 'main'))
            files = git.ls_tree('main')
            self.assertGreaterEqual(sum(path.endswith('.java') for path in files), 20)
            self.assertIn('src/test/java/com/acme/shop/orders/OrderTest.java', files)

    def test_tiny_fixture_is_one_commit_without_code(self):
        with tempfile.TemporaryDirectory() as root:
            git = Git(conformance.fixture(os.path.join(root, 'repo'), 'tiny'))
            self.assertEqual(git.run('rev-list', '--count', 'main').strip(), '1')
            self.assertEqual(git.ls_tree('main'), ['README.md'])


class BuiltinPluginsTest(unittest.TestCase):
    """A new plugin in metrics/ or packs/ is covered here without a test of its own."""

    def test_every_builtin_plugin_keeps_the_contract_on_both_fixtures(self):
        found, findings = conformance.check_plugins(catalog.builtin_folders(HERE), project.load(), Tools(None))
        self.assertGreaterEqual(len(found), 9)
        self.assertEqual([finding for finding in findings if finding.level in ('FAIL', 'WARN')], [])

    def test_catalog_is_current(self):
        self.assertEqual(check.check_catalog(write=False), [], 'run: python check.py --write-catalog')

    def test_every_widget_type_is_drawn_by_both_renderers(self):
        self.assertEqual(check.check_widget_types(), [])


class ChecksCatchBrokenPluginsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tempfile.TemporaryDirectory()
        folder = _plugin_folder(os.path.join(cls.root.name), dict(BROKEN, good=GOOD))
        cls.found, cls.findings = conformance.check_plugins([folder], project.load(), Tools(None), kinds=('normal',))

    @classmethod
    def tearDownClass(cls):
        cls.root.cleanup()

    def _levels(self, plugin_id):
        return {finding.level for finding in self.findings if finding.plugin == plugin_id}

    def _texts(self, plugin_id):
        return ' | '.join(finding.text for finding in self.findings if finding.plugin == plugin_id)

    def test_good_plugin_is_clean(self):
        self.assertEqual(self._levels('good'), set())

    def test_sys_exit_is_caught_as_a_failure_not_the_end_of_the_run(self):
        self.assertIn('FAIL', self._levels('exits'))
        self.assertIn('SystemExit', self._texts('exits'))

    def test_shared_commits_are_read_only(self):
        self.assertIn('FAIL', self._levels('mutates'))
        self.assertIn('does not support item assignment', self._texts('mutates'))

    def test_output_must_be_the_same_twice(self):
        self.assertIn('second run gave other widgets', self._texts('random'))

    def test_project_settings_must_stay_untouched(self):
        self.assertIn('changed ctx.project settings', self._texts('settings'))

    def test_packages_are_not_allowed(self):
        self.assertIn('imports requests', self._texts('package'))

    def test_missing_local_tool_is_a_skip(self):
        self.assertEqual(self._levels('needs_tool') - {'WARN'}, {'SKIP'})

    def test_missing_about_and_docstring_are_warnings(self):
        self.assertIn('no ABOUT dict', self._texts('exits'))
        self.assertIn('no module docstring', self._texts('exits'))


class IsolationTest(unittest.TestCase):
    def test_sys_exit_in_one_plugin_leaves_the_others_running(self):
        with tempfile.TemporaryDirectory() as root:
            folder = _plugin_folder(os.path.join(root), {'exits': BROKEN['exits'], 'good': GOOD})
            repo = conformance.fixture(os.path.join(root, 'repo'), 'tiny')
            ctx = Context(Git(repo), 'main', tools=Tools(None), project=project.load())
            try:
                sections = {plugin_id: plugins.run(plugin_id, path, ctx) for plugin_id, path in plugins.discover([folder])}
            finally:
                ctx.close()
        self.assertTrue(sections['exits']['error'].startswith('SystemExit'))
        self.assertIsNone(sections['good']['error'])


class AboutAndTranslationsTest(unittest.TestCase):
    def test_about_contract(self):
        class Module:
            ABOUT = {'question': 'q', 'caveats': 'one string', 'extra': 1}
        problems = conformance.about_problems(Module)
        self.assertIn('ABOUT has no source', problems)
        self.assertIn('ABOUT caveats must be a list', problems)
        self.assertTrue(any('unknown key extra' in problem for problem in problems))

    def test_untranslated_lists_texts_missing_in_the_locale(self):
        with tempfile.TemporaryDirectory() as root:
            path = os.path.join(root, 'plugin.py')
            with open(path, 'w', encoding='utf-8') as file:
                file.write("from core.i18n import t\nA = t('commits 7d')\nB = t('a text nobody translated')\n")
            self.assertEqual(list(conformance.untranslated([path], 'ru')), ['a text nobody translated'])


class CommandTest(unittest.TestCase):
    def test_check_command_passes_on_this_repository(self):
        result = subprocess.run([sys.executable, os.path.join(HERE, 'check.py'), '--quiet'], capture_output=True,
                                encoding='utf-8', errors='replace')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('0 FAIL', result.stdout)


if __name__ == '__main__':
    unittest.main()
