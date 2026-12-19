"""A registry of the environment variables an application reads.

Register each variable at startup. Then :meth:`AppEnv.show_env` logs every one of them
with secrets masked, so the log shows what the process was actually given rather than
what someone believes is in a file, and :meth:`AppEnv.get_env_var` refuses a name that
was never registered, which catches typos.

It replaces this library's 1.x ``appEnv``. The banner shows secrets as their ends and
length, hides URL passwords, and lists the env files read.

The registry's messages (warnings and the banner) go through the application's logging:
a logger given to :meth:`AppEnv.set_logger`, or else this module's plain logger whenever the
application has configured logging. Only when nothing would show them does the registry
print to stdout itself, through :func:`~degel_python_utils.log.setup_logger`. Importing the
module sets up no handler.
"""

import logging
import os
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from .env_files import describe_source, load_env_files
from .log import setup_logger
from .masking import mask_secret, mask_url_password, redact_secrets

RULE = "=" * 64


class MissingSettingError(SystemExit):
    """A variable registered as required is unset or empty.

    A SystemExit, like :class:`~degel_python_utils.env_files.MisplacedSettingError`: raised
    at startup, it ends the program with its message alone, which names the variable and
    where it stands, rather than a traceback.
    """


@dataclass(frozen=True, slots=True)
class _RegisteredVar:
    name: str
    private: bool


class AppEnv:
    """The environment variables an application reads, and the env files it loaded."""

    def __init__(self) -> None:
        """Start with nothing registered."""
        self.app_name = "App"
        self._registered: dict[str, _RegisteredVar] = {}
        self.env_files_read: list[Path] | None = None
        """The files :meth:`load_env_files` read; None if it was never called."""
        self._logger: logging.Logger | None = None
        self._env_files_searched: tuple[Path, Sequence[str]] | None = None

    def set_logger(self, logger: logging.Logger) -> None:
        """Send the registry's warnings and banner to *logger*, such as the application's."""
        self._logger = logger

    def _log(self) -> logging.Logger:
        if self._logger is not None:
            return self._logger
        plain = logging.getLogger(__name__)
        if plain.hasHandlers():
            return plain
        # Nothing configured would show the line. A child name, so that the module's own
        # logger keeps no handler and follows the application's setup if that comes later.
        return setup_logger(f"{__name__}.console")

    def set_app_name(self, app_name: str) -> None:
        """Name the application in the startup banner."""
        self.app_name = app_name

    def register_env_var(self, var: str, private: bool = False, required: bool = False) -> None:
        """Register a variable the application reads, warning if it is not set.

        A missing variable that is not required is still registered: the banner shows it
        as not set, and :meth:`get_env_var` returns None for it.

        Args:
            var: The variable's name in the environment.
            private: Whether it is a secret, to be masked in the banner and removed by
                :meth:`redact`.
            required: Whether the application cannot run without it. Unset or empty, it
                stops the program here, at startup, rather than wherever it is first read.

        Raises:
            MissingSettingError: *required* is true and the variable is unset or empty.
        """
        if required and not os.environ.get(var):
            raise MissingSettingError(self._missing_message(var))
        if var not in os.environ:
            self._log().warning("Environment variable %s not found.", var)
        self._registered[var] = _RegisteredVar(var, private)

    def _missing_message(self, var: str) -> str:
        if self._env_files_searched is None:
            return f"\nerror: {var} is required but not set.\n"
        root, files = self._env_files_searched
        where = describe_source(var, root, files)
        searched = ", ".join(str(root / name) for name in files)
        return f"\nerror: {var} is required but {where}.\n       Env files searched: {searched}\n"

    def get_env_var(self, var: str) -> str | None:
        """Return a registered variable's value, or None if it is not set.

        Raises:
            ValueError: *var* was never registered.
        """
        if var not in self._registered:
            msg = f"{var} is not a registered environment variable"
            raise ValueError(msg)
        return os.environ.get(var)

    def get_env_var_or_default(self, var: str, default: str) -> str:
        """Return a variable's value, or *default* if it is not set. Never raises.

        For code that may run before or without registration: module-level reads, and
        tests, which bypass the application's startup. An unregistered name still reads
        the environment rather than going straight to the default, so a variable that is
        set is never silently ignored because someone forgot to register it. The cost is
        no typo protection; prefer :meth:`get_env_var` where registration has run.

        An empty value is returned as is, not replaced by *default*: callers decide
        whether empty means unset.
        """
        value = os.environ.get(var)
        return default if value is None else value

    def load_env_files(
        self,
        root: Path,
        files: Sequence[str],
        *,
        forbidden: Mapping[str, Mapping[str, str]] | None = None,
    ) -> list[Path]:
        """Load layered env files, and remember which were read for the banner.

        See :func:`degel_python_utils.env_files.load_env_files` for the arguments and the
        precedence rules.
        """
        self._env_files_searched = (root, tuple(files))
        self.env_files_read = load_env_files(root, files, forbidden=forbidden)
        return self.env_files_read

    def redact(self, text: str) -> str:
        """Return *text* with every registered secret, and anything shaped like a key, removed.

        Use it on text that may echo a secret, such as an upstream error message, before it
        reaches a log or a page.
        """
        secrets = [os.environ.get(var.name, "") for var in self._registered.values() if var.private]
        return redact_secrets(text, secrets)

    def get_startup_lines(self) -> list[str]:
        """Return the startup banner's lines: every registered variable, secrets masked."""
        now = datetime.now(tz=UTC).strftime("%Y-%m-%d %H:%M:%S %Z")
        lines = [RULE, f"{self.app_name} environment at {now}"]
        width = max((len(name) for name in self._registered), default=0) + 2
        for var in self._registered.values():
            value = os.environ.get(var.name, "")
            if var.private:
                shown = mask_secret(value)
            else:
                shown = mask_url_password(value) if value else "(not set)"
            lines.append(f"  {var.name:<{width}}{shown}")
        if self.env_files_read is not None:
            files = ", ".join(str(path) for path in self.env_files_read) or "none found"
            lines.append(f"  Env files read: {files}")
        lines.append(RULE)
        return lines

    def show_env(self) -> None:
        """Log the startup banner, at INFO."""
        logger = self._log()
        for line in self.get_startup_lines():
            logger.info("%s", line)


the_app_env = AppEnv()
"""The application's registry. Construct an :class:`AppEnv` of your own only in tests."""
