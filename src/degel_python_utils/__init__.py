"""Small helpers for Python applications: settings, logging, secrets, files and web links.

# Start here

Most applications want the same things at startup: read the settings, stop if one is
missing, and log what they were given without showing a secret.

```python
from pathlib import Path

from degel_python_utils import find_project_root, setup_logger, the_app_env

logger = setup_logger("myapp")


def start() -> None:
    the_app_env.set_app_name("myapp")
    the_app_env.set_logger(logger)
    the_app_env.load_env_files(
        find_project_root(Path(__file__)),
        (".env", ".env.secret", ".env.local"),
    )

    the_app_env.register_env_var("DATABASE_URL", required=True)
    the_app_env.register_env_var("GEMINI_API_KEY", private=True)
    the_app_env.register_env_var("LOG_LEVEL", default="INFO")
    the_app_env.show_env()
```

The log then shows what the application is running with:

```text
myapp environment at 2027-01-01 09:00:00 UTC
  DATABASE_URL    postgresql://app:****@db.example.com/main
  GEMINI_API_KEY  AQ…xy (53 chars)
  LOG_LEVEL       INFO (default)
  Env files read: /srv/myapp/.env, /srv/myapp/.env.secret
```

# What to use for what

Each module has a page of its own, with a guide and then the reference: click its name
below or in the sidebar. Every function and class can be imported from `degel_python_utils`
itself. A few constants, such as `KEY_PATTERNS`, are only in their module.

To read a module's guide without a browser:
`uv run python -c "import degel_python_utils.env as m; help(m)"`.

## Settings

- :mod:`degel_python_utils.env`: `the_app_env`, the list of environment variables your
  application reads. It checks them at startup, reports them and gives you their values.
- :mod:`degel_python_utils.env_files`: `load_env_files`, for settings kept in several
  `.env` files, and which file wins.

## Logging

- :mod:`degel_python_utils.log`: `setup_logger`, a logger with color and two extra
  levels.

## Secrets

- `the_app_env.redact`, in :mod:`degel_python_utils.env`, to clean text that may contain a
  secret, such as an error message from a service. It removes the secrets you registered as
  private, if they have 16 characters or more, and anything shaped like a known API key.
- :mod:`degel_python_utils.masking`: `mask_secret` to show which key is in use without
  giving it away, and `redact_secrets` to clean text when your secrets are not registered.
  Pass them to it: given only the text, it removes nothing but the known key shapes.

## Files

- :mod:`degel_python_utils.files`: `atomic_write_text`, to save a file completely or not
  at all.

## Web applications

- :mod:`degel_python_utils.web`: `safe_return_path`, to send people back to a page
  without an open redirect, and `static_url`, for links that change when the file does.
"""

from .env import AppEnv, MissingSettingError, RefusedSettingError, the_app_env
from .env_files import MisplacedSettingError, describe_source, find_project_root, load_env_files
from .files import atomic_write_bytes, atomic_write_text
from .log import (
    LOG_FORMAT,
    MAJOR_LEVEL,
    MINOR_LEVEL,
    AppLogger,
    err_oneliner,
    set_global_log_level,
    setup_logger,
)
from .masking import mask_secret, mask_url_password, redact_secrets
from .web import safe_return_path, static_url

__all__ = [
    "LOG_FORMAT",
    "MAJOR_LEVEL",
    "MINOR_LEVEL",
    "AppEnv",
    "AppLogger",
    "MisplacedSettingError",
    "MissingSettingError",
    "RefusedSettingError",
    "atomic_write_bytes",
    "atomic_write_text",
    "describe_source",
    "err_oneliner",
    "find_project_root",
    "load_env_files",
    "mask_secret",
    "mask_url_password",
    "redact_secrets",
    "safe_return_path",
    "set_global_log_level",
    "setup_logger",
    "static_url",
    "the_app_env",
]
