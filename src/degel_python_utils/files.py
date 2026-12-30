"""Save a file completely or not at all.

```python
from degel_python_utils import atomic_write_text

atomic_write_text(path, text)
atomic_write_text(path, text, mode=0o600)
```

`Path.write_text` empties the file before it writes, so a crash or a full disk leaves it
cut short. These functions write a temporary file in the same folder and then rename it
over the old one, which the filesystem does in one step: anyone who reads the file sees
all of the old content or all of the new.

A replaced file keeps its permissions, unless you give a `mode`.
"""

import os
import secrets
import stat
from contextlib import suppress
from pathlib import Path

# In the order the documentation shows them.
__all__ = [  # noqa: RUF022
    "atomic_write_text",
    "atomic_write_bytes",
]


def atomic_write_text(
    path: Path, text: str, *, encoding: str = "utf-8", mode: int | None = None
) -> None:
    """Replace the content of *path* with *text*, completely or not at all.

    Line endings are written as they are in *text*, on every platform. See
    :func:`atomic_write_bytes` for *mode* and the rest.
    """
    atomic_write_bytes(path, text.encode(encoding), mode=mode)


def atomic_write_bytes(path: Path, data: bytes, *, mode: int | None = None) -> None:
    """Replace the content of *path* with *data*, completely or not at all.

    If it fails, the old file is untouched, the temporary file is removed and the error is
    raised. If the process is killed part way, the old file is untouched, but a hidden
    ``.<random>.tmp`` file may be left beside it.

    A symbolic link stays a link, and the file it points to is replaced. The file is a new
    one, so it belongs to the user who wrote it, and other hard links to the old one keep
    the old content.

    Args:
        path: The file to write. Its folder must exist, and be writable.
        data: The whole new content.
        mode: The file's permissions, such as ``0o600``. By default those of the file being
            replaced, or for a new file the usual ones (``0o666`` less the umask).
    """
    target = path.resolve()
    if mode is None:
        with suppress(FileNotFoundError):
            mode = stat.S_IMODE(target.stat().st_mode)
    # Where the permissions are known, start private and set them before writing, so that
    # the content is never readable by more people than it should be. Where they are not,
    # let the system apply the umask: a process cannot read its umask without changing it.
    created_mode = 0o666 if mode is None else 0o600

    temporary = target.with_name(f".{secrets.token_hex(8)}.tmp")
    try:
        with open(
            temporary, "xb", opener=lambda name, flags: os.open(name, flags, created_mode)
        ) as file:
            if mode is not None:
                temporary.chmod(mode)
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        temporary.replace(target)
    except BaseException:
        with suppress(OSError):
            temporary.unlink()
        raise
