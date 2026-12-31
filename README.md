# degel-python-utils

Shared Python utilities from Degel Software Ltd.

Small helpers for Python applications:

- **Settings**: check the environment variables at startup, and log them with secrets
  masked. Load them from several `.env` files, with clear rules about which one wins.
- **Logging**: a logger with color and two extra levels.
- **Secrets**: mask a key for display, or remove keys from a text.
- **Files**: save a file completely or not at all.
- **Web applications**: return paths that stay on your site, and static file links that
  change when the file does.

**Documentation: https://deg.github.io/degel-python-utils/**

## Using degel-python-utils

```bash
uv add degel-python-utils
```

```python
from pathlib import Path

from degel_python_utils import find_project_root, setup_logger, the_app_env

logger = setup_logger("myapp")
root = find_project_root(Path(__file__))

the_app_env.set_app_name("myapp")
the_app_env.set_logger(logger)
the_app_env.load_env_files(root, (".env", ".env.secret", ".env.local"))
the_app_env.register_env_var("DATABASE_URL", required=True)   # unset: stop now, saying so
the_app_env.register_env_var("GEMINI_API_KEY", private=True)  # logged as "AQ…xy (53 chars)"
the_app_env.register_env_var("LOG_LEVEL", default="INFO")
the_app_env.show_env()
```

Version 2 needs Python 3.12 or later. It is a clean break from 1.x: projects written
against 1.x should stay on it (`degel-python-utils<2`).

### For coding agents

An agent will not think to look here before it writes a helper of its own. When you add
this library to a project, also paste this block into the project's `CLAUDE.md` or
`AGENTS.md`:

```markdown
## Shared helpers: degel-python-utils

Before writing a general-purpose helper (environment settings and .env files, logging,
hiding secrets, safe file writes, web links and redirects, or anything else another project
could want), check whether `degel_python_utils` has it. Its overview, for the version
installed here: `uv run python -c "import degel_python_utils as m; help(m)"`
```

The block names topics and no functions, on purpose: a pasted list would go stale, while the
overview always matches the installed version.

A comment on the dependency in `pyproject.toml` keeps the rest up to date:

```toml
dependencies = [
    # On upgrade: read its CHANGELOG, replace any code of ours it now covers, and check
    # that the topics in CLAUDE.md still fit.
    "degel-python-utils>=2.1.1",
]
```

## Developing degel-python-utils

You need [uv](https://docs.astral.sh/uv/).

```bash
git clone git@github.com:deg/degel-python-utils.git
cd degel-python-utils
make install     # create .venv from uv.lock
make lint        # ruff format check, ruff lint, mypy, pyright
make test        # pytest on the project's Python (3.12)
make test-all    # pytest on Python 3.12 and 3.14
make format      # reformat, and apply ruff's safe fixes
```

Commits are checked by a git hook, which a new clone does not use until you turn it on:

```bash
git config core.hooksPath .beads/hooks
```

The hook runs pre-commit, which runs `make lint` when the commit includes a Python file.
Commit with `uv run git commit`, so that the hook finds the pre-commit in `.venv`.

## Distributing degel-python-utils

Releases are published to PyPI by GitHub Actions (`.github/workflows/publish.yml`) when
a version tag is pushed. It uses PyPI's trusted publishing, so no API token is stored
anywhere: PyPI trusts that workflow, in this repository, to upload this project.

1. Set the new version: `uv version --bump minor` (or `major`, `patch`).
2. Add the version's entry to `CHANGELOG.md` and commit.
3. `make publish` checks the changelog, the clean tree, lint and tests, then pushes the
   branch and a `vX.Y.Z` tag.
4. The workflow checks that the tag matches the version, lints, tests and builds. It then
   waits for approval: open the run under the repository's Actions tab, click "Review
   deployments", tick `pypi` and approve.
5. It uploads to PyPI, then deploys the API docs to GitHub Pages.

`make document` builds the same docs locally, into `docs/`. Their text is the docstrings:
the package's is the front page, and each module's opens its own page.

One-time setup, needed before the first release this way:
- On pypi.org, in the project's Settings under Publishing, add a GitHub publisher with
  owner `deg`, repository `degel-python-utils`, workflow `publish.yml` and environment
  `pypi`.
- On GitHub, in the repository's Settings under Pages, set the source to "GitHub
  Actions"; then under Environments, let `github-pages` deploy from tags matching `v*`,
  and give `pypi` a required reviewer and the same tag rule.


## Contact

David Goldfarb, [deg@degel.com](mailto:deg@degel.com)

## License and copyright

This project is licensed under the [MIT License](LICENSE).

Copyright &copy; 2024-2027, Degel Software Ltd.
