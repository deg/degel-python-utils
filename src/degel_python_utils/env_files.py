r"""Load settings from several `.env` files, with clear rules about which one wins.

Most applications call this through the registry, which then lists the files it read in
the startup report:

```python
from pathlib import Path

from degel_python_utils import find_project_root, the_app_env

root = find_project_root(Path(__file__))
the_app_env.load_env_files(root, (".env", ".env.secret", ".env.local"))
```

It is for processes that run outside Docker, such as scripts and tests. In a container,
docker compose's `env_file` has already set the variables, and they win.

# Which value wins

1. **A variable already in the environment** is never overwritten. So
   `DATABASE_URL=<url> make ...` points a script elsewhere on purpose, and a file inside an
   image never overrides what compose passed in.
2. **Then the last file listed that has it.** List the files lowest precedence first, as
   for compose's `env_file`.

There is no default list of files: the wrong order can quietly point an application at the
wrong database, so each application states its own.

# What a value may contain

- `${VAR}` follows the same rules: the environment's value if it has one, or else the last
  one read so far, from this file or those before it. So one file can choose a URL that
  another keeps secret, `DATABASE_URL=${DATABASE_PROD_URL}`, and a variable you override
  from the shell also reaches the values built from it.
    - A name the shell already sets, such as `USER`, takes the shell's value.
    - A value is built where it is read. If a later file changes `VAR`, a value that an
      earlier file built from it stays as it was.
- **Quote a value that holds a space followed by `#`**, as a password may: `"foo #bar"`.
  Without quotes the `#` starts a comment, and the value is cut short to `foo`. A `#` with
  no space before it is kept.
- Quotes around a value are removed. In double quotes, escapes such as `\n` are expanded; in
  single quotes and without quotes, `\n` stays as it is. `${VAR}` is replaced everywhere,
  even in single quotes.
- A `$` not followed by `{` is kept. make or a shell, reading the same file, would change it.

# Keep a setting out of the wrong file

```python
the_app_env.load_env_files(
    root,
    (".env", ".env.secret"),
    forbidden={".env.secret": {"API_BASE_URL": "Put it in .env."}},
)
```

If `.env.secret` sets `API_BASE_URL`, the program stops, showing that explanation.
"""

import os
from collections.abc import Mapping, Sequence
from pathlib import Path

from dotenv import dotenv_values
from dotenv.main import DotEnv, resolve_variables

# In the order the documentation shows them.
__all__ = [  # noqa: RUF022
    "load_env_files",
    "find_project_root",
    "describe_source",
    "MisplacedSettingError",
]


class MisplacedSettingError(SystemExit):
    """A setting was found in a file where the caller forbade it.

    A SystemExit, so that the misconfiguration ends the program with its message alone
    rather than a traceback: it is usually raised at import time, before any error handling
    exists, and the message says how to fix it.
    """


def _check_forbidden(path: Path, forbidden: Mapping[str, str]) -> None:
    for key in dotenv_values(path):
        if key in forbidden:
            raise MisplacedSettingError(
                f"\nerror: {key} must not be set in {path.name} ({path}).\n"
                f"       {forbidden[key]}\n"
            )


def load_env_files(
    root: Path,
    files: Sequence[str],
    *,
    forbidden: Mapping[str, Mapping[str, str]] | None = None,
) -> list[Path]:
    """Load the env files that exist under *root* into ``os.environ``.

    Args:
        root: The directory holding the files.
        files: File names, lowest precedence first: a later file overrides an earlier one.
            For example ``(".env", ".env.secret", ".env.local")``.
        forbidden: Settings that must not appear in a given file, as
            ``{file name: {variable: why, and where it belongs}}``. For example,
            ``{".env.secret": {"API_BASE_URL": "Put it in .env.local."}}`` keeps a
            setting a Makefile also reads out of a file make cannot read. Every file
            is checked before any is loaded.

    Returns:
        The files read, in the order given.

    Raises:
        MisplacedSettingError: A file sets a setting *forbidden* names for it.
    """
    paths = [root / name for name in files if (root / name).is_file()]
    for path in paths:
        _check_forbidden(path, (forbidden or {}).get(path.name, {}))

    # All the files in one pass, with os.environ untouched until the end. dotenv_values would
    # take ${VAR} from the same file before the environment. Resolving file by file with
    # override=False would take it from an earlier file before this one, since the earlier
    # file's values would by then be in the environment.
    settings = [
        (key, value)
        for path in paths
        for key, value in DotEnv(path, encoding="utf-8").parse()
        if value is not None
    ]
    for key, value in resolve_variables(settings, override=False).items():
        if key not in os.environ and value is not None:
            os.environ[key] = value
    return paths


def describe_source(var: str, root: Path, files: Sequence[str]) -> str:
    """Say where *var* stands, for an error message. Never returns the value.

    Returns:
        ``"set"`` when the environment has a non-empty value; ``"present in <file> but
        empty after parsing"`` when a file names it with no value; otherwise ``"not set"``.
    """
    if os.environ.get(var):
        return "set"
    for name in files:
        path = root / name
        if path.is_file() and var in dotenv_values(path):
            return f"present in {name} but empty after parsing"
    return "not set"


def find_project_root(start: Path, markers: Sequence[str] = (".git",)) -> Path:
    """Return the nearest directory, from *start* upward, that holds every one of *markers*.

    Args:
        start: A file or directory to search from, such as ``Path(__file__)`` in the
            application or ``Path.cwd()``.
        markers: Names that must all exist in the directory. ``.git`` is a directory in a
            checkout and a file in a worktree; either counts.

    Raises:
        FileNotFoundError: No such directory up to the filesystem root.
    """
    start = start.resolve()
    candidates = [start, *start.parents] if start.is_dir() else list(start.parents)
    for directory in candidates:
        if all((directory / marker).exists() for marker in markers):
            return directory
    msg = f"No directory holding {', '.join(markers)} at or above {start}"
    raise FileNotFoundError(msg)
