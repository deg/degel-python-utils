# degel-python-utils

Shared Python utilities from Degel Software Ltd.

## Using degel-python-utils

Add it to a project with uv:

```bash
uv add degel-python-utils
```

Version 2 needs Python 3.12 or later. It is a clean break from 1.x: projects written
against 1.x should stay on it (`degel-python-utils<2`).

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

1. Set the new version: `uv version --bump minor` (or `major`, `patch`).
2. Add the version's entry to `CHANGELOG.md` and commit.
3. `make build` checks the changelog, the clean tree, lint and tests, then builds
   `dist/`.
4. `make publish` uploads to PyPI (twine reads the token from `~/.pypirc`), tags the
   release, pushes, and updates the API docs on GitHub Pages.


### License and copyright

This project is licensed under the [MIT License](LICENSE).

Copyright &copy; 2024, Degel Software Ltd.
