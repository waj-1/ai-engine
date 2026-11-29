# Contributing

Thanks for helping. Bug reports, fixes, docs and new providers are all welcome.

## Before you start

- For anything larger than a small fix, open an issue first so we can agree on
  the approach before you write code.
- To take an open issue, comment on it first so two people don't do the same
  work.
- Security problems go through [SECURITY.md](SECURITY.md), not a public issue.

## Set up

```bash
python3.11 -m venv venv
./venv/bin/pip install -r requirements.lock
docker compose up -d db rest gateway   # the database the tests and the app use
./venv/bin/python -m pytest tests/ -q
```

Python 3.11 is required; it is what the published image runs.

## Making a change

- Keep a pull request to one change. Small pull requests are reviewed sooner.
- Add or update tests. For a bug fix, the test should fail without your fix:
  put the bug back, see the test fail, then restore the fix.
- To change a dependency, edit `requirements.txt`, run `make lock`, and commit
  both files.
- If you change a portal screen, a route or a table, update the matching page
  under `docs/`.
- Prompts that ship in two languages must be changed in both.

## Pull requests

Describe what changed and why, and how you tested it. A maintainer will review
it; please allow a few days.

### Show that you ran it

Every pull request must have been run against this repository, and its
description must include the output of that run: the commands you ran and what
they printed. `git apply --check`, a successful build, or "not runnable in this
environment" does not count.

- **Code changes:** the `pytest` output for the tests you added or changed,
  plus a run of the full suite.
- **Deploy guides and config** (a proxy, Kubernetes, a cloud service): follow
  your own guide on a fresh install and include the output. Show that it reaches
  the first-run page and that the demo agent answers. If the guide covers voice
  or login, show those working too.
- **Docs that describe behaviour:** every setting, route and command you name
  must exist in the code. Check them before you open the pull request.

Using AI tools to write a change is fine, but you are responsible for it. Say
in the description which parts were generated. A pull request without real-run
output, or one that refers to settings, files or behaviour that are not in this
repository, will be closed with a short note. You are welcome to open it again
once it has been run.

By contributing you agree that your contribution is licensed under the
Apache License 2.0, the license of this project.
