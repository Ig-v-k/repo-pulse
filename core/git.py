"""Thin git wrapper: the only place that starts git processes."""
import io
import subprocess
import tarfile


class Git:
    def __init__(self, repo):
        self.repo = repo

    def run(self, *args, check=True, stdin=None):
        result = subprocess.run(['git', '-c', 'core.quotepath=off', *args], cwd=self.repo, input=stdin,
                                capture_output=True, encoding='utf-8', errors='replace')
        if check and result.returncode not in (0, 1):  # git grep returns 1 when nothing matches
            raise RuntimeError(f"git {' '.join(args)}: {result.stderr.strip()}")
        return result.stdout

    def empty_tree(self):
        """Id of the empty tree in this repository's hash format: the state before the first commit."""
        return self.run('hash-object', '-t', 'tree', '--stdin', stdin='').strip()

    def ls_tree(self, revision):
        return self.run('ls-tree', '-r', '--name-only', revision).splitlines()

    def grep_counts(self, revision, pattern, pathspecs):
        """{path: matching line count} in a revision, without checking it out (extended regex)."""
        output = self.run('grep', '-c', '-I', '-E', pattern, revision, '--', *pathspecs)
        counts = {}
        for line in output.splitlines():
            location, _, count = line.rpartition(':')
            counts[location[len(revision) + 1:]] = int(count)
        return counts

    def show(self, revision, path):
        return self.run('show', f'{revision}:{path}', check=False)

    def archive(self, revision, pathspecs, directory):
        """Extracts the files of a revision under pathspecs into directory, without checking it out."""
        result = subprocess.run(['git', 'archive', '--format=tar', revision, '--', *pathspecs], cwd=self.repo,
                                capture_output=True)
        if result.returncode != 0:
            raise RuntimeError(f"git archive {revision}: {result.stderr.decode('utf-8', 'replace').strip()}")
        with tarfile.open(fileobj=io.BytesIO(result.stdout)) as archive:
            if hasattr(tarfile, 'data_filter'):
                archive.extractall(directory, filter='data')
            else:
                archive.extractall(directory)
