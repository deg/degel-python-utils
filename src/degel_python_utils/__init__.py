"""Degel Python Utilities: logging, environment, file and web helpers shared by David's projects.

- :mod:`~degel_python_utils.log`: a logger with MINOR and MAJOR levels and color output.
- :mod:`~degel_python_utils.env`: a registry of the environment variables an application
  reads, logged at startup with secrets masked.
- :mod:`~degel_python_utils.env_files`: layered ``.env`` file loading.
- :mod:`~degel_python_utils.files`: saving a file completely or not at all.
- :mod:`~degel_python_utils.masking`: masking and redaction of secrets.
- :mod:`~degel_python_utils.web`: checking a return path, and links to static files.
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
