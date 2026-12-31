"""The environment variables an application reads: checked, reported and looked up.

Register every variable once, at startup, on the shared registry
`the_app_env`. A setting that is missing or wrong then stops the application at once, with
a message that names it, and the log shows what the process was actually given rather than
what someone believes is in a file.

# Register each variable

```python
from degel_python_utils import the_app_env

the_app_env.register_env_var("DATABASE_URL", required=True)
the_app_env.register_env_var("GEMINI_API_KEY", private=True)
the_app_env.register_env_var("LOG_LEVEL", default="INFO")
the_app_env.register_env_var(
    "SESSION_KEY", private=True, required=True, refuse={"change-me"}
)
```

- `required`: unset or empty, it stops the program.
- `private`: it is a secret, so the report masks it.
- `default`: what to use when it is unset.
- `refuse`: values that stop the program, such as the sample in an example env file.

An unset variable that is neither required nor given a default gives a warning, and reads as
None. That includes a private one.

# Report them

`the_app_env.show_env()` logs every variable. A secret shows as its ends and length, and
the password in a URL is hidden:

```text
DATABASE_URL    postgresql://app:****@db.example.com/main
GEMINI_API_KEY  AQ…xy (53 chars)
LOG_LEVEL       INFO (default)
```

`(not set)` and `(empty)` are different: a variable set to nothing is still set, and does
not get its default.

# Read a value

```python
url = the_app_env.get_env_var("DATABASE_URL")
```

A name that was never registered raises ValueError, which catches typos. In code that may
run before startup, or in tests, use `get_env_var_or_default` instead.

# Keep secrets out of messages

`the_app_env.redact(text)` removes your registered secrets from a text, such as an error
message from a service that repeats the key it was sent.

**A secret under 16 characters is not removed**, because replacing a short string could
mangle ordinary words. Use longer ones, and do not log text that may repeat a short one.

# Where the messages go

To the logger given to `set_logger`, or else through the logging the application has set
up. If it has set up none, the registry prints to stdout itself. Importing this module
sets up no handler.
"""

import logging
import os
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from .env_files import describe_source, load_env_files
from .log import setup_logger
from .masking import mask_secret, mask_url_password, redact_secrets

# In the order the documentation shows them.
__all__ = [  # noqa: RUF022
    "the_app_env",
    "AppEnv",
    "MissingSettingError",
    "RefusedSettingError",
]

RULE = "=" * 64


class MissingSettingError(SystemExit):
    """A variable registered as required is unset or empty.

    A SystemExit, like :class:`degel_python_utils.env_files.MisplacedSettingError`: raised
    at startup, it ends the program with its message alone, which names the variable and
    where it stands, rather than a traceback.
    """


class RefusedSettingError(SystemExit):
    """A variable has a value its registration refuses, such as a published sample.

    A SystemExit, like :class:`MissingSettingError`. The message names the variable and
    never shows the value.
    """


@dataclass(frozen=True, slots=True)
class _RegisteredVar:
    name: str
    private: bool
    default: str | None

    def value(self) -> str | None:
        """The value in use: the environment's, even if empty, or else the default."""
        return os.environ.get(self.name, self.default)

    def shown(self) -> str:
        """The value in use as the banner shows it, with secrets masked."""
        value = self.value()
        if value is None:
            return "(not set)"
        if not value:
            text = "(empty)"
        elif self.private:
            text = mask_secret(value)
        else:
            text = mask_url_password(value)
        return text if self.name in os.environ else f"{text} (default)"


class AppEnv:
    """The environment variables an application reads, and the env files it loaded."""

    def __init__(self) -> None:
        """Start with nothing registered."""
        self.app_name = "App"
        """The application's name in the startup banner. See :meth:`set_app_name`."""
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

    def register_env_var(
        self,
        var: str,
        private: bool = False,
        required: bool = False,
        *,
        default: str | None = None,
        refuse: Collection[str] = (),
    ) -> None:
        """Register a variable the application reads, warning if it is not set.

        A missing variable that is not required is still registered. With a *default*,
        there is no warning, and the banner shows the default, marked as one. Without, the
        banner shows it as not set, and :meth:`get_env_var` returns None for it.

        Args:
            var: The variable's name in the environment.
            private: Whether it is a secret, to be masked in the banner and removed by
                :meth:`redact`.
            required: Whether the application cannot run without it. Unset or empty, it
                stops the program here, at startup, rather than wherever it is first read.
            default: The value the application uses when the variable is unset. A variable
                set to the empty string is set: it stays empty.
            refuse: Values that must not be used, compared exactly, such as the sample
                session key in an example env file, which anyone can read. The default is
                checked too. An unset variable with no default passes; add *required* to
                stop on that as well. When the check depends on a condition, pass the
                values only when it holds: ``refuse=SAMPLES if login_on else ()``.

        Raises:
            MissingSettingError: *required* is true and the variable is unset or empty.
            RefusedSettingError: The value in use is one of *refuse*.
            ValueError: *required* is true and there is a *default*, which contradict.
            TypeError: *refuse* is a single string rather than a collection of them.
        """
        if required and default is not None:
            msg = f"{var} cannot be both required and have a default"
            raise ValueError(msg)
        if isinstance(refuse, str):
            # A str is a Collection[str], so type checkers allow it, but `in` would then
            # match any part of it.
            msg = f"refuse for {var} must be a collection of strings, not one string"
            raise TypeError(msg)
        registered = _RegisteredVar(var, private, default)
        if required and not os.environ.get(var):
            raise MissingSettingError(self._missing_message(var))
        if registered.value() in refuse:
            raise RefusedSettingError(self._refused_message(var))
        if registered.value() is None:
            self._log().warning("Environment variable %s not found.", var)
        self._registered[var] = registered

    def _missing_message(self, var: str) -> str:
        if self._env_files_searched is None:
            return f"\nerror: {var} is required but not set.\n"
        root, files = self._env_files_searched
        where = describe_source(var, root, files)
        return f"\nerror: {var} is required but {where}.\n{self._searched_line()}"

    def _refused_message(self, var: str) -> str:
        return (
            f"\nerror: {var} has a value that must not be used, such as a published sample.\n"
            f"       Set it to a value of your own.\n{self._searched_line()}"
        )

    def _searched_line(self) -> str:
        if self._env_files_searched is None:
            return ""
        root, files = self._env_files_searched
        searched = ", ".join(str(root / name) for name in files)
        return f"       Env files searched: {searched}\n"

    def get_env_var(self, var: str) -> str | None:
        """Return a registered variable's value, else its registered default, else None.

        Raises:
            ValueError: *var* was never registered.
        """
        if var not in self._registered:
            msg = f"{var} is not a registered environment variable"
            raise ValueError(msg)
        return self._registered[var].value()

    def get_env_var_or_default(self, var: str, default: str) -> str:
        """Return a variable's value, or *default* if it is not set. Never raises.

        For code that may run before or without registration: module-level reads, and
        tests, which bypass the application's startup. An unregistered name still reads
        the environment rather than going straight to the default, so a variable that is
        set is never silently ignored because someone forgot to register it. The cost is
        no typo protection; prefer :meth:`get_env_var` where registration has run.

        *default* wins over one given to :meth:`register_env_var`, so that the answer is the
        same before and after registration.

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
        """Return *text* with registered secrets, and anything shaped like a key, removed.

        A secret under 16 characters is left in, unless it is shaped like a key: replacing a
        short string could mangle ordinary words.

        Use it on text that may echo a secret, such as an upstream error message, before it
        reaches a log or a page.
        """
        secrets = [var.value() or "" for var in self._registered.values() if var.private]
        return redact_secrets(text, secrets)

    def get_startup_lines(self) -> list[str]:
        """Return the startup banner's lines: every registered variable, secrets masked."""
        now = datetime.now(tz=UTC).strftime("%Y-%m-%d %H:%M:%S %Z")
        lines = [RULE, f"{self.app_name} environment at {now}"]
        width = max((len(name) for name in self._registered), default=0) + 2
        for var in self._registered.values():
            lines.append(f"  {var.name:<{width}}{var.shown()}")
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
