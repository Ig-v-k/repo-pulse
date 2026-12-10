# Security policy

## Supported versions

Only the latest commit on `main` (and the latest release, once there are releases) gets fixes.

## Reporting a vulnerability

Please report privately through GitHub: **Security → Report a vulnerability** on this repository. Do not open a
public issue.

You can expect a first answer within 7 days. Once the problem is confirmed, a fix is released as soon as possible
and you are credited in the release notes, unless you prefer otherwise.

## Scope

repo-pulse reads a local git clone and writes static files; it starts only `git` and the local tools a config names.
Reports about code execution through a crafted repository, config file or plugin path, or about data leaving the
machine, are especially welcome.
