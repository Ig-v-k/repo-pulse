"""Team activity on the branch: commits, authors, tasks, PRs, churn; each vs the previous period."""
from core import widgets
from core.i18n import t

TITLE = t('ACTIVITY')
ORDER = 10
ABOUT = {
    'question': 'How much work lands on the branch, and is it more or less than in the period before?',
    'source': 'git log of the last 365 days: non-merge commits with numstat, commit time; merge commits for PRs',
    'caveats': [
        'Only what reached the measured branch counts, by commit time: a big merge shows up on the day it lands.',
        'Authors are git author names: one person under two names counts twice (.mailmap is not read yet).',
        'Bug share is over commits whose subject has a type (commits.type); untyped commits are not in the base.',
        'A commit with tests is one that touches any test path, a test refactoring included.',
    ],
}


def _share(part, whole):
    return round(100.0 * part / max(whole, 1), 1)


def _summary(ctx, commits):
    typed = [commit['type'] for commit in commits if commit['type']]
    bug_types = set(ctx.project.commits['bug_types'])
    return {
        'commits': len(commits),
        'authors': len({commit['author'] for commit in commits}),
        'tasks': len({task for commit in commits for task in commit['tasks']}),
        'added': sum(added for commit in commits for added, _, _ in commit['changes']),
        'deleted': sum(deleted for commit in commits for _, deleted, _ in commit['changes']),
        'files': len({path for commit in commits for _, _, path in commit['changes']}),
        'bug_share': _share(sum(commit_type in bug_types for commit_type in typed), len(typed)),
        'tests_share': _share(sum(any(ctx.paths.is_test(path) for _, _, path in commit['changes']) for commit in commits),
                              len(commits)),
    }


def _row(label, current, previous, key, good=None, unit='', spark=None):
    delta = round(current[key] - previous[key], 1) if isinstance(current[key], float) else current[key] - previous[key]
    return widgets.metric(label, current[key], deltas=(delta,), good=good, unit=unit, spark=spark,
                          hint=t('previous period: {value}', value=f'{previous[key]}{unit}'))


def collect(ctx):
    day, day_prev = _summary(ctx, ctx.window(1)), _summary(ctx, ctx.window(2, 1))
    week, week_prev = _summary(ctx, ctx.window(7)), _summary(ctx, ctx.window(14, 7))
    month, month_prev = _summary(ctx, ctx.window(30)), _summary(ctx, ctx.window(60, 30))
    weekly = [_summary(ctx, ctx.window(7 * (index + 1), 7 * index)) for index in reversed(range(12))]
    merges = ctx.merge_times(14, ctx.project.commits['pull_request'])
    prs_week = sum(moment > ctx.now - 7 * 86400 for moment in merges)

    return [widgets.rows([
        _row(t('commits 24h'), day, day_prev, 'commits'),
        _row(t('commits 7d'), week, week_prev, 'commits', spark=[item['commits'] for item in weekly]),
        _row(t('authors 7d'), week, week_prev, 'authors', spark=[item['authors'] for item in weekly]),
        _row(t('tasks 7d'), week, week_prev, 'tasks', spark=[item['tasks'] for item in weekly]),
        widgets.metric(t('PRs merged 7d'), prs_week, deltas=(prs_week - (len(merges) - prs_week),),
                       hint=t('previous week: {value}', value=len(merges) - prs_week)),
        _row(t('lines +7d'), week, week_prev, 'added'),
        _row(t('lines −7d'), week, week_prev, 'deleted'),
        _row(t('files 7d'), week, week_prev, 'files'),
        _row(t('bug commits 30d'), month, month_prev, 'bug_share', good='down', unit='%',
             spark=[item['bug_share'] for item in weekly]),
        _row(t('commits with tests 30d'), month, month_prev, 'tests_share', good='up', unit='%',
             spark=[item['tests_share'] for item in weekly]),
    ], columns=(t('Δ prev'),), note=t('merged into the branch only; commit time'))]
