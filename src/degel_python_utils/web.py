"""Helpers for web applications, using only the standard library.

They take and return plain strings, so they work with any web framework.
"""

import hashlib
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote

MAX_RETURN_PATH = 2000
"""The longest path :func:`safe_return_path` accepts, unless told otherwise."""


def safe_return_path(path: str | None, *, max_length: int = MAX_RETURN_PATH) -> str:
    r"""Return *path* if it is a path on this site, else ``"/"``.

    For sending people back to the page they wanted, as after signing in. The path comes
    from a link or a form, so anyone can choose it, and without a check it could send
    people to another site from a link that seems to lead to this one (an open redirect).

    A query string and a fragment are allowed. Refused, giving ``"/"``:

    - anything that does not start with ``/``, such as a full URL
    - ``//host`` and ``/\host``, which browsers read as another site
    - control characters, because browsers drop tabs and newlines, so that
      ``/<tab>/host`` becomes ``//host``
    - anything longer than *max_length*

    Pass the path as the framework gives it, already decoded once, and do not decode the
    result again: ``/%2Fhost`` is a path on this site, but decoded it is not.
    """
    if (
        not path
        or len(path) > max_length
        or not path.startswith("/")
        or path.startswith(("//", "/\\"))
        or any(char < " " or char == "\x7f" for char in path)
    ):
        return "/"
    return path


def static_url(name: str, *, folder: Path, prefix: str = "/static") -> str:
    """Return a link to a static file that changes when the file's content does.

    ``/static/site.css?v=<hash>``. Static file servers often send no Cache-Control, so a
    browser may go on using an old stylesheet or script after a change. A new link makes it
    fetch the new file at once, and an unchanged link lets it keep its copy.

    An edit shows without a restart: the file's modification time and size are looked up at
    each call, and its content is read again only when one of them has changed.

    To use it in templates, fix the folder once::

        templates.env.globals["static_url"] = partial(static_url, folder=STATIC)

    Args:
        name: The file's path under *folder*, with ``/`` between its parts. Special
            characters are quoted in the link. It is not checked for ``..``, so do not
            take it from a request.
        folder: The folder the static files are served from.
        prefix: Where that folder is served: a path, or a full URL.

    Returns:
        The link. A file that is missing or cannot be read gives one without a version, so
        that the page still works and the browser's request shows the error.
    """
    url = f"{prefix.rstrip('/')}/{quote(name)}"
    path = folder / name
    try:
        info = path.stat()
        return f"{url}?v={_content_hash(path, info.st_mtime_ns, info.st_size)}"
    except OSError:
        return url


@lru_cache(maxsize=1024)
def _content_hash(path: Path, _mtime_ns: int, _size: int) -> str:
    """Hash a file's content. The time and size are there only to key the cache."""
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]
