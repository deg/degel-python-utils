"""Helpers for web applications, using only the standard library.

They take and return plain strings, so they work with any web framework.
"""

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
