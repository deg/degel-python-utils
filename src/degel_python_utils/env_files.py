"""Load layered ``.env`` files into the process environment.

For processes that run outside Docker, such as host scripts and tests. Inside a
container, docker compose's ``env_file`` has already set the variables, and they win.

The rules:

- The caller lists the files, **lowest precedence first**, and a later file overrides an
  earlier one, as compose's ``env_file`` does. There is no default list: an order assumed
  by the library is an order nobody checked, and the wrong one can quietly point an app at
  the wrong database.
- A variable already in the environment when the call starts is never overwritten. So
  ``MONGODB_URI=<url> make ...`` points a host script elsewhere on purpose, and a file
  inside an image never overrides what compose passed in.
- ``${VAR}`` in a value resolves against the files loaded before it and the environment,
  so a role file can name a URL kept in ``.env.secret``:
  ``MONGODB_URI=${MONGODB_PROD_URI}``.
- Values are parsed by python-dotenv as literal text: a ``#`` inside a value or a ``$``
  not followed by ``{`` survives intact. This is why parsing happens here and not in a
  Makefile (``-include`` would truncate at ``#``) or a shell (``set -a; . file`` would
  expand ``$``).
"""

import os
from collections.abc import Mapping, Sequence
from pathlib import Path

from dotenv import dotenv_values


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

    preset = set(os.environ)
    for path in paths:
        for key, value in dotenv_values(path).items():
            if key not in preset and value is not None:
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
