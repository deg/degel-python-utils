"""Logging with two extra levels and colorized console output.

Adds two levels between INFO and WARNING: MINOR, for light diagnostics, and MAJOR, for
events worth noticing that are not warnings. Output is colorized when stdout is a
terminal, or when the environment says the console can show color (for Docker and CI).

It replaces this library's 1.x logger.
"""

import logging
import os
import sys
from typing import Any, cast

import colorlog

# Every field here exists on a stock LogRecord, so an application can hand the same format
# to other loggers (uvicorn's dictConfig, for one) without it failing on a missing field.
LOG_FORMAT = "%(asctime)s - %(levelname)s - %(name)s - %(message)s"

MINOR_LEVEL = logging.INFO - 5
MAJOR_LEVEL = logging.WARNING - 5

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


def setup_logger(name: str) -> AppLogger:
    """Return the named logger, writing to stdout, without ever adding a second handler.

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

    if not any(isinstance(handler, logging.StreamHandler) for handler in logger.handlers):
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
