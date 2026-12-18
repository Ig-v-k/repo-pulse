"""Context handed to every plugin: cached access to revisions, files, grep results and commit log.

Plugins never talk to each other. Shared work (e.g. counting Java lines) is shared through this cache,
so two plugins asking the same question pay for it once.
"""
import tempfile
import threading
import time
import types
from concurrent.futures import ThreadPoolExecutor

from core.project import load as load_project

DAY = 86400
# Points in time for static metrics: deltas (d1, d7, d30) and a 12-week sparkline (w11 .. now).
POINTS = {'now': 0, 'd1': 1, 'd7': 7, 'd30': 30, **{f'w{week}': 7 * week for week in range(1, 12)}}
WEEKLY = [f'w{week}' for week in reversed(range(1, 12))] + ['now']


class Series:
    """A static metric evaluated at every point in POINTS."""

    def __init__(self, values):
        self.values = values

    @property
    def now(self):
        return self.values['now']

    def delta(self, point):
        return _round(self.values['now'] - self.values[point])

    @property
    def weekly(self):
        return [self.values[point] for point in WEEKLY]


def _round(number):
    return round(number, 1) if isinstance(number, float) else number


class Context:
    def __init__(self, git, ref, now=None, workers=4, tools=None, project=None):
        self.git = git
        self.ref = ref
        self.tools = tools  # core.tools.Tools: local tools of the user (config "tools")
        self.project = project or load_project()  # core.project.Project: everything project-specific
        self.paths = self.project.paths  # core.paths.Paths: is_test / is_vendor / is_code / module_of
        self.now = int(now or time.time())
        self._temp = None
        self._pool = ThreadPoolExecutor(max_workers=workers)
        self._cache = {}
        self._lock = threading.Lock()

    def _cached(self, key, compute):
        with self._lock:
            if key in self._cache:
                return self._cache[key]
        value = compute()  # computed outside the lock: duplicate work is harmless, deadlock is not
        with self._lock:
            return self._cache.setdefault(key, value)

    # --- revisions -------------------------------------------------------------------------------
    def revision(self, point):
        """Commit of the branch at that point; the empty tree when the repository did not exist yet."""
        days = POINTS[point]
        # --first-parent: the branch's own line, not commits of merged feature branches with older trees
        return self._cached(('rev', point), lambda: self.git.run(
            'rev-list', '-1', '--first-parent', f'--before={self.now - days * DAY}', self.ref).strip()
            or self._cached(('empty-tree',), self.git.empty_tree))

    def files(self, revision):
        return self._cached(('files', revision), lambda: self.git.ls_tree(revision))

    def grep(self, revision, pattern, pathspecs):
        key = ('grep', revision, pattern, tuple(pathspecs))
        return self._cached(key, lambda: self.git.grep_counts(revision, pattern, pathspecs))

    def show(self, revision, path):
        return self._cached(('show', revision, path), lambda: self.git.show(revision, path))

    def export(self, revision, pathspecs):
        """Directory with the files of a revision under pathspecs, for tools that read files from disk.
        Pathspecs missing in that revision are skipped. Removed by close()."""
        def extract():
            files = self.files(revision)
            present = [spec for spec in pathspecs
                       if any(path == spec or path.startswith(spec.rstrip('/') + '/') for path in files)]
            directory = tempfile.mkdtemp(prefix=revision[:10] + '-', dir=self._temp_root())
            if present:
                self.git.archive(revision, present, directory)
            return directory
        return self._cached(('export', revision, tuple(pathspecs)), extract)

    def _temp_root(self):
        with self._lock:
            if self._temp is None:
                self._temp = tempfile.TemporaryDirectory(prefix='repo-pulse-')
            return self._temp.name

    def series(self, measure):
        """Evaluates measure(revision) -> number at every point (in parallel, one call per distinct revision)."""
        revisions = {point: self.revision(point) for point in POINTS}
        distinct = sorted(set(revisions.values()))
        results = dict(zip(distinct, self._pool.map(measure, distinct)))
        return Series({point: results[revision] for point, revision in revisions.items()})

    # --- commit log ------------------------------------------------------------------------------
    def commits(self):
        """Non-merge commits of the last 365 days with numstat (cached). Shared by every plugin, so read-only:
        a tuple of mappings with 'changes' a tuple of (added, deleted, path) and 'tasks' a frozenset."""
        return self._cached(('commits',), self._read_log)

    def window(self, start_days, end_days=0):
        """Commits with commit time in (now - start_days, now - end_days]."""
        low, high = self.now - start_days * DAY, self.now - end_days * DAY
        return [commit for commit in self.commits() if low < commit['commit_time'] <= high]

    def merge_times(self, days, grep):
        key = ('merges', days, grep)
        return self._cached(key, lambda: [int(value) for value in self.git.run(
            'log', self.ref, '--merges', f'--since={self.now - days * DAY}', '--format=%ct',
            f'--grep={grep}').split()])

    def _read_log(self):
        output = self.git.run('log', self.ref, f'--since={self.now - 365 * DAY}', '--no-merges', '--numstat',
                              '--format=\x1e%H\x1f%an\x1f%at\x1f%ct\x1f%s')
        commits = []
        for chunk in output.split('\x1e')[1:]:
            header, _, body = chunk.partition('\n')
            sha, author, author_time, commit_time, subject = header.split('\x1f', 4)
            changes = []
            for line in body.splitlines():
                parts = line.split('\t')
                if len(parts) == 3:
                    added, deleted, path = parts
                    changes.append((int(added) if added.isdigit() else 0,
                                    int(deleted) if deleted.isdigit() else 0, path))
            type_match = self.project.type_re.match(subject)
            commits.append(types.MappingProxyType({
                'sha': sha, 'author': author, 'author_time': int(author_time), 'commit_time': int(commit_time),
                'subject': subject, 'changes': tuple(changes), 'type': type_match.group(1) if type_match else None,
                'tasks': frozenset(self.project.task_re.findall(subject))}))
        return tuple(commits)

    def close(self):
        self._pool.shutdown(wait=False)
        if self._temp is not None:
            self._temp.cleanup()
