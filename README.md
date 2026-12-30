# degel-python-utils

Shared Python utilities from Degel Software Ltd.

API documentation: https://deg.github.io/degel-python-utils/

## Using degel-python-utils

Add it to a project with uv:

```bash
uv add degel-python-utils
```

Version 2 needs Python 3.12 or later. It is a clean break from 1.x: projects written
against 1.x should stay on it (`degel-python-utils<2`).

### Logging

```python
from degel_python_utils import setup_logger

logger = setup_logger(__name__)
logger.info("Started %s", name)
logger.major("Worth noticing, not a warning")   # between INFO and WARNING
logger.minor("Light detail")                      # between DEBUG and INFO
```

Lines go to stdout, in color when the console can show it (a TTY, `FORCE_COLOR=1`, or a
color `TERM`). Calling `setup_logger` again for the same name returns the same logger
without a second handler.

These loggers do not pass their lines on to the root logger, so that a line is never printed
twice. pytest's `caplog` listens on the root logger, so it misses them. In a test that checks
the log, turn that back on for the logger concerned, after `setup_logger` has made it:

```python
def test_warns(caplog, monkeypatch):
    monkeypatch.setattr(logging.getLogger("myapp.jobs"), "propagate", True)
    run_the_job()
    assert "No jobs found" in caplog.text
```

### Environment variables

```python
from pathlib import Path
from degel_python_utils import find_project_root, the_app_env

root = find_project_root(Path(__file__))          # nearest directory holding .git
the_app_env.load_env_files(root, (".env", ".env.secret", ".env.local"))
the_app_env.set_app_name("myapp")
the_app_env.set_logger(logger)                   # optional: banner and warnings go here
the_app_env.register_env_var("DATABASE_URL", required=True)  # unset: stop now, saying so
the_app_env.register_env_var("GEMINI_API_KEY", private=True)
the_app_env.register_env_var("LOG_LEVEL", default="INFO")    # shown as "INFO (default)"
the_app_env.register_env_var(                                # the sample value: stop now
    "SESSION_KEY", private=True, required=True, refuse={"change-me"}
)
the_app_env.show_env()       # logs every variable; secrets as "AQ…xy (53 chars)"

url = the_app_env.get_env_var("DATABASE_URL")     # raises on an unregistered name
logger.warning("Upstream said: %s", the_app_env.redact(error_text))
```

`load_env_files` takes the files **lowest precedence first**: a later file overrides an
earlier one, a variable already in the environment is never overwritten, and `${VAR}`
in a value resolves against the files before it. `forbidden=` refuses a setting in a
file where it does not belong.

### Files

```python
from degel_python_utils import atomic_write_text

atomic_write_text(path, text)               # all of it, or the old file untouched
atomic_write_text(path, text, mode=0o600)   # by default, the old file's permissions
```

`atomic_write_bytes` does the same for bytes.

### Web applications

```python
from functools import partial
from degel_python_utils import safe_return_path, static_url

# After signing in: the page they wanted, or "/" if the path leads to another site
return RedirectResponse(safe_return_path(next_path), status_code=303)

# In templates, {{ static_url("site.css") }} gives /static/site.css?v=<hash of its content>,
# so browsers fetch a changed file at once
templates.env.globals["static_url"] = partial(static_url, folder=STATIC_FOLDER)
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

Each commit runs pre-commit through the beads git hook, and pre-commit runs `make lint`.

## Distributing degel-python-utils

Releases are published to PyPI by GitHub Actions (`.github/workflows/publish.yml`) when
a version tag is pushed. It uses PyPI's trusted publishing, so no API token is stored
anywhere: PyPI trusts that workflow, in this repository, to upload this project.

1. Set the new version: `uv version --bump minor` (or `major`, `patch`).
2. Add the version's entry to `CHANGELOG.md` and commit.
3. `make publish` checks the changelog, the clean tree, lint and tests, then pushes the
   branch and a `vX.Y.Z` tag.
4. The workflow checks that the tag matches the version, lints, tests, builds and
   uploads to PyPI, then deploys the API docs to GitHub Pages. Watch it under the
   repository's Actions tab.

`make document` builds the same docs locally, into `docs/`.

One-time setup, needed before the first release this way:
- On pypi.org, in the project's Settings under Publishing, add a GitHub publisher with
  owner `deg`, repository `degel-python-utils`, workflow `publish.yml` and environment
  `pypi`.
- On GitHub, in the repository's Settings under Pages, set the source to "GitHub
  Actions"; then under Environments, let `github-pages` deploy from tags matching `v*`.


## Contact

David Goldfarb, [deg@degel.com](mailto:deg@degel.com)

## License and copyright

This project is licensed under the [MIT License](LICENSE).

Copyright &copy; 2024-2027, Degel Software Ltd.
