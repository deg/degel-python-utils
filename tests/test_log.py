"""Tests for degel_python_utils.log.

Includes regression tests for the 1.x logger's bugs: a handler added per setup_logger
call, records rewritten for every other handler, and CRITICAL lines that raised instead
of printing.
"""

import logging
from collections.abc import Iterator
from pathlib import Path

import colorlog
import pytest

from degel_python_utils.log import (
    MAJOR_LEVEL,
    MINOR_LEVEL,
    AppLogger,
    err_oneliner,
    set_global_log_level,
    setup_logger,
)


@pytest.fixture
def plain_console(monkeypatch: pytest.MonkeyPatch) -> None:
    """No color: stdout under capsys is not a TTY, and nothing in the environment asks."""
    monkeypatch.delenv("FORCE_COLOR", raising=False)
    monkeypatch.delenv("TERM", raising=False)


@pytest.fixture
def logger_name(request: pytest.FixtureRequest) -> Iterator[str]:
    """A logger name of this test's own, so that handlers made in one test stay there."""
    name = f"test_log.{request.node.name}"
    yield name
    logging.getLogger(name).handlers.clear()


class TestErrOneliner:
    def test_extracts_first_line(self) -> None:
        assert err_oneliner(ValueError("line1\nline2\nline3")) == "line1"

    def test_single_line(self) -> None:
        assert err_oneliner(RuntimeError("simple error")) == "simple error"

    def test_empty_message(self) -> None:
        assert err_oneliner(Exception("")) == ""


class TestCustomLevels:
    def test_minor_is_between_debug_and_info(self) -> None:
        assert logging.DEBUG < MINOR_LEVEL < logging.INFO

    def test_major_is_between_info_and_warning(self) -> None:
        assert logging.INFO < MAJOR_LEVEL < logging.WARNING

    def test_level_names_registered(self) -> None:
        assert logging.getLevelName(MINOR_LEVEL) == "MINOR"
        assert logging.getLevelName(MAJOR_LEVEL) == "MAJOR"


@pytest.mark.usefixtures("plain_console")
class TestSetupLogger:
    def test_returns_an_app_logger(self, logger_name: str) -> None:
        assert isinstance(setup_logger(logger_name), AppLogger)

    def test_no_duplicate_handlers(
        self, logger_name: str, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """1.x added a handler on every call, so every line printed twice."""
        first = setup_logger(logger_name)
        second = setup_logger(logger_name)
        assert second is first
        assert len(second.handlers) == 1
        second.info("once")
        assert capsys.readouterr().out.count("once") == 1

    def test_prints_when_the_logger_already_writes_to_a_file(
        self, logger_name: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """2.1.0 took the file handler, a StreamHandler too, for the console's."""
        log_file = tmp_path / "app.log"
        file_handler = logging.FileHandler(log_file)
        logging.getLogger(logger_name).addHandler(file_handler)
        setup_logger(logger_name)
        setup_logger(logger_name).info("once")
        file_handler.close()
        assert capsys.readouterr().out.count("once") == 1
        assert log_file.read_text().count("once") == 1

    def test_keeps_a_stream_handler_the_logger_already_has(
        self, logger_name: str, capsys: pytest.CaptureFixture[str]
    ) -> None:
        own = logging.StreamHandler()  # stderr
        logging.getLogger(logger_name).addHandler(own)
        logger = setup_logger(logger_name)
        assert logger.handlers == [own]
        logger.info("once")
        captured = capsys.readouterr()
        assert (captured.out + captured.err).count("once") == 1

    def test_does_not_propagate_to_root(self, logger_name: str) -> None:
        assert setup_logger(logger_name).propagate is False

    def test_caplog_sees_its_lines_the_way_the_docs_say(
        self, logger_name: str, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        logger = setup_logger(logger_name)
        logger.warning("before")
        monkeypatch.setattr(logging.getLogger(logger_name), "propagate", True)
        logger.warning("after")
        assert [record.getMessage() for record in caplog.records] == ["after"]

    def test_writes_the_format_to_stdout(
        self, logger_name: str, capsys: pytest.CaptureFixture[str]
    ) -> None:
        setup_logger(logger_name).info("hello %s", "world")
        out = capsys.readouterr().out
        assert f" - INFO - {logger_name} - hello world" in out
        assert "\x1b[" not in out

    def test_minor_and_major_log_at_their_levels(
        self, logger_name: str, capsys: pytest.CaptureFixture[str]
    ) -> None:
        logger = setup_logger(logger_name)
        logger.minor("quiet detail")  # below the default INFO
        logger.major("notable event")
        logger.setLevel(MINOR_LEVEL)
        logger.minor("now shown")
        out = capsys.readouterr().out
        assert "quiet detail" not in out
        assert "- MAJOR -" in out
        assert "notable event" in out
        assert "- MINOR -" in out
        assert "now shown" in out

    def test_critical_is_printed_not_raised(
        self, logger_name: str, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """1.x raised RuntimeError from the handler, and the line was never printed."""
        setup_logger(logger_name).critical("the sky is falling")
        assert "CRITICAL" in capsys.readouterr().out

    def test_force_color_colors_the_output(
        self, logger_name: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        monkeypatch.setenv("FORCE_COLOR", "1")
        logger = setup_logger(logger_name)
        assert isinstance(logger.handlers[0].formatter, colorlog.ColoredFormatter)
        logger.info("in color")
        assert "\x1b[" in capsys.readouterr().out

    def test_other_handlers_see_the_record_unchanged(self, logger_name: str) -> None:
        """1.x wrote color codes and a prefix into the record for every later handler."""
        logger = setup_logger(logger_name)
        seen: list[logging.LogRecord] = []

        class Keep(logging.Handler):
            def emit(self, record: logging.LogRecord) -> None:
                seen.append(record)

        logger.addHandler(Keep())
        logger.warning("plain %s", "text")
        [record] = seen
        assert record.levelname == "WARNING"
        assert record.getMessage() == "plain text"


class TestOtherLoggersAreLeftAlone:
    """An earlier setLoggerClass made every later logger an AppLogger at INFO."""

    def test_a_new_plain_logger_is_a_plain_logger(self) -> None:
        logger = logging.getLogger("test_log.third_party.created_after_import")
        assert type(logger) is logging.Logger
        assert logger.level == logging.NOTSET

    def test_a_library_can_still_be_quieted_at_its_top_logger(self) -> None:
        logging.getLogger("test_log.noisy_lib").setLevel(logging.WARNING)
        child = logging.getLogger("test_log.noisy_lib.client")
        assert not child.isEnabledFor(logging.INFO)

    def test_a_logger_created_earlier_is_upgraded_in_place(
        self, logger_name: str, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Before, setup_logger returned it as a plain Logger and .major() failed."""
        plain = logging.getLogger(logger_name)
        logger = setup_logger(logger_name)
        assert logger is plain
        assert isinstance(logger, AppLogger)
        logger.major("upgraded")
        assert "upgraded" in capsys.readouterr().out

    def test_starts_at_info(self, logger_name: str) -> None:
        assert setup_logger(logger_name).level == logging.INFO

    def test_keeps_a_level_already_set(self, logger_name: str) -> None:
        logging.getLogger(logger_name).setLevel(logging.DEBUG)
        assert setup_logger(logger_name).level == logging.DEBUG

    def test_refuses_the_root_logger(self) -> None:
        with pytest.raises(ValueError, match="root logger"):
            setup_logger("")


class TestSetGlobalLogLevel:
    def test_changes_level_on_existing_logger(self, logger_name: str) -> None:
        logger = setup_logger(logger_name)
        original_level = logger.level
        set_global_log_level(logging.DEBUG)
        try:
            assert logger.level == logging.DEBUG
            assert all(handler.level == logging.DEBUG for handler in logger.handlers)
        finally:
            set_global_log_level(original_level)
