"""Local tools of the user, <tools folder>/<tool>/<script> (config "tools"): the only place that starts them.

A plugin calls ctx.tools.run('test-smells', 'test_smells.py', '--json') and parses the output. A missing tool or a
failed run raises: the plugin's section shows one error line, the rest of the dashboard works.
"""
import os
import subprocess
import sys


class ToolUnavailable(FileNotFoundError):
    """The tool is not on this machine (or no tools folder is set): the plugin's card says so, check.py skips it."""


class Tools:
    def __init__(self, root):
        self.root = root

    def script(self, tool, script):
        if not self.root:
            raise ToolUnavailable(f'tools folder is not set (config "tools" or --tools), needed for {tool}')
        return os.path.join(self.root, tool, script)

    def run(self, tool, script, *args, timeout=120):
        path = self.script(tool, script)
        if not os.path.isfile(path):
            raise ToolUnavailable(f'tool not found: {path}')
        environment = dict(os.environ, PYTHONIOENCODING='utf-8')
        result = subprocess.run([sys.executable, '-I', path, *args], capture_output=True, encoding='utf-8',
                                errors='replace', timeout=timeout, env=environment)
        if result.returncode != 0:
            tail = (result.stderr.strip() or result.stdout.strip()).splitlines()[-3:]
            raise RuntimeError(f"{tool} exit {result.returncode}: {' | '.join(tail)}")
        return result.stdout
