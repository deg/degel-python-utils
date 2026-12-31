"""A logger that prints to stdout, in color, with two extra levels.

```python
from degel_python_utils import setup_logger

logger = setup_logger(__name__)
logger.info("Started %s", name)
logger.major("Worth noticing, but not a warning")
logger.minor("Light detail")
```

# Levels

From quiet to loud: DEBUG, **MINOR**, INFO, **MAJOR**, WARNING, ERROR, CRITICAL. A logger
starts at INFO, so MINOR lines are hidden until you lower the level: for one logger with
`logger.setLevel(MINOR_LEVEL)`, or for all those already created with
`set_global_log_level(MINOR_LEVEL)`. A logger created after that call starts at INFO again.

# Color

Lines are colored when stdout is a terminal, when `FORCE_COLOR` is `1`, or when `TERM`
names a color terminal, which helps in Docker and CI.

# Other loggers

Calling `setup_logger` again with the same name returns the same logger, without a second
handler. It changes no other library's loggers. Its lines do not go on to the root logger,
so a line is never printed twice when the application also sets up logging.

# Testing with pytest

pytest's `caplog` listens on the root logger, so it misses these loggers. In a test that
checks the log, pass the lines on for the logger concerned, after `setup_logger` has made
it:

```python
def test_warns(caplog, monkeypatch):
    monkeypatch.setattr(logging.getLogger("myapp.jobs"), "propagate", True)
    run_the_job()
    assert "No jobs found" in caplog.text
```
"""

import logging
import os
import sys
from typing import Any, cast

import colorlog

# In the order the documentation shows them.
__all__ = [  # noqa: RUF022
    "setup_logger",
    "AppLogger",
    "set_global_log_level",
    "err_oneliner",
    "MINOR_LEVEL",
    "MAJOR_LEVEL",
    "LOG_FORMAT",
]

# Every field here exists on a stock LogRecord, so an application can hand the same format
# to other loggers (uvicorn's dictConfig, for one) without it failing on a missing field.
LOG_FORMAT = "%(asctime)s - %(levelname)s - %(name)s - %(message)s"
"""The format of each line, for giving an application's other loggers the same one."""

MINOR_LEVEL = logging.INFO - 5
"""Light diagnostics: between DEBUG and INFO."""

MAJOR_LEVEL = logging.WARNING - 5
"""Worth noticing, but not a warning: between INFO and WARNING."""

logging.addLevelName(MINOR_LEVEL, "MINOR")
logging.addLevelName(MAJOR_LEVEL, "MAJOR")

LOG_COLORS = {
    "DEBUG": "cyan",
    "MINOR": "blue",
    "INFO": "green",
    "MAJOR": "yellow",
    "WARNING": "yellow",
    "ERROR": "red",
    "CRITICAL": "red,bg_white",
}

_COLOR_TERMS = {"xterm", "xterm-256color", "screen", "screen-256color"}


def err_oneliner(exc: BaseException) -> str:
    """Return the first line of an exception's message, to keep a log entry to one line."""
    return str(exc).split("\n")[0]


class AppLogger(logging.Logger):
    """A logger with the MINOR and MAJOR levels. Get one from :func:`setup_logger`."""

    def minor(self, message: str, *args: Any, **kwargs: Any) -> None:
        """Log light diagnostic information, below INFO."""
        if self.isEnabledFor(MINOR_LEVEL):
            self._log(MINOR_LEVEL, message, args, **kwargs)

    def major(self, message: str, *args: Any, **kwargs: Any) -> None:
        """Log an event worth noticing that is still below WARNING."""
        if self.isEnabledFor(MAJOR_LEVEL):
            self._log(MAJOR_LEVEL, message, args, **kwargs)


def _wants_color() -> bool:
    """Whether the console can show color: a TTY, FORCE_COLOR, or a color TERM (Docker)."""
    return (
        sys.stdout.isatty()
        or os.getenv("FORCE_COLOR", "").lower() in {"1", "true", "yes"}
        or os.getenv("TERM", "").lower() in _COLOR_TERMS
    )


def _app_logger(name: str) -> AppLogger:
    """Return the named logger as an AppLogger, leaving every other logger's class alone.

    An earlier version called ``logging.setLoggerClass(AppLogger)`` at import instead. That
    made every logger created afterwards an AppLogger at level INFO, other libraries'
    included, so they stopped inheriting their parent's level and an application could no
    longer quiet a library by setting the library's top logger.
    """
    manager = logging.Logger.manager
    previous = manager.loggerClass
    manager.loggerClass = AppLogger
    try:
        logger = logging.getLogger(name)
    finally:
        manager.loggerClass = previous
    if not isinstance(logger, AppLogger):
        # Created earlier by a plain getLogger. AppLogger adds methods, not state, so the
        # logger can become one in place, keeping its handlers and level.
        logger.__class__ = AppLogger
    return cast("AppLogger", logger)


def _is_console_handler(handler: logging.Handler) -> bool:
    """Whether the handler prints, rather than writing to a file.

    A FileHandler is a StreamHandler too. The stream itself is not compared with sys.stdout,
    which pytest and redirection replace: a repeated setup_logger would then add a second
    handler.
    """
    return isinstance(handler, logging.StreamHandler) and not isinstance(
        handler, logging.FileHandler
    )


def setup_logger(name: str) -> AppLogger:
    """Return the named logger, writing to stdout, without ever adding a second handler.

    Handlers the logger already has are kept. One that writes to a file does not stop the
    stdout handler from being added; any other stream handler does.

    The logger starts at INFO and does not propagate to the root logger, so a line is
    printed once even when the application also configures logging. Other loggers are not
    changed.

    Raises:
        ValueError: *name* is empty, which would name the root logger.
    """
    if not name:
        msg = "setup_logger needs a logger name; the root logger is the application's"
        raise ValueError(msg)
    logger = _app_logger(name)
    logger.propagate = False
    if logger.level == logging.NOTSET:
        logger.setLevel(logging.INFO)

    if not any(_is_console_handler(handler) for handler in logger.handlers):
        handler = logging.StreamHandler(sys.stdout)
        formatter: logging.Formatter
        if _wants_color():
            formatter = colorlog.ColoredFormatter(
                f"%(log_color)s{LOG_FORMAT}", reset=True, log_colors=LOG_COLORS
            )
        else:
            formatter = logging.Formatter(LOG_FORMAT)
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    return logger


def set_global_log_level(level: int) -> None:
    """Set the level of the root logger and of every AppLogger already created.

    Loggers created before the call would otherwise keep their old level, as would their
    handlers.
    """
    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    for handler in root_logger.handlers:
        handler.setLevel(level)

    for logger in logging.root.manager.loggerDict.values():
        if isinstance(logger, AppLogger):
            logger.setLevel(level)
            for handler in logger.handlers:
                handler.setLevel(level)
