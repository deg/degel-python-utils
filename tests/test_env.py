"""Tests for degel_python_utils.env.

The registry exists to catch typos in variable names and to show, at startup, what the
process was given without revealing any secret.
"""

import logging
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

from degel_python_utils.env import AppEnv, MissingSettingError, RefusedSettingError, the_app_env
from degel_python_utils.masking import REDACTED

NEW_GEMINI_KEY = "AQ.not-a-real-gemini-key-but-fifty-three-chars-long-xy"
UNKNOWN_SHAPE_KEY = "zz9-plural-z-alpha-not-a-known-key-shape"
URL_PASSWORD = "hunter2-very-secret"  # noqa: S105 (invented)
SAMPLE_KEY = "sample-session-key-change-me"


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch) -> AppEnv:
    """A fresh registry, with the test variables cleared."""
    for name in ("DPU_PLAIN", "DPU_SECRET", "DPU_MISSING", "DPU_URL", "DPU_EMPTY"):
        monkeypatch.delenv(name, raising=False)
    return AppEnv()


@pytest.fixture
def env_log(caplog: pytest.LogCaptureFixture) -> Iterator[pytest.LogCaptureFixture]:
    """The env module's log lines, which reach caplog like any library's."""
    with caplog.at_level(logging.INFO, logger="degel_python_utils.env"):
        yield caplog


def _line(env: AppEnv, name: str) -> str:
    [line] = [x for x in env.get_startup_lines() if x.split()[:1] == [name]]
    return line


class TestRegistry:
    def test_a_registered_variable_reads_its_value(
        self, env: AppEnv, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("DPU_PLAIN", "hello")
        env.register_env_var("DPU_PLAIN")
        assert env.get_env_var("DPU_PLAIN") == "hello"

    def test_an_unregistered_name_raises(self, env: AppEnv) -> None:
        """The typo check."""
        with pytest.raises(ValueError, match="not a registered"):
            env.get_env_var("DPU_PLIAN")

    def test_a_missing_variable_is_registered_with_a_warning(
        self, env: AppEnv, env_log: pytest.LogCaptureFixture
    ) -> None:
        """Unlike an earlier version, which left it unregistered so that reading it raised."""
        env.register_env_var("DPU_MISSING")
        assert "DPU_MISSING not found" in env_log.text
        assert env.get_env_var("DPU_MISSING") is None
        assert _line(env, "DPU_MISSING").split()[1:] == ["(not", "set)"]

    def test_the_module_has_one_shared_registry(self) -> None:
        assert isinstance(the_app_env, AppEnv)


class TestRequired:
    def test_a_required_variable_that_is_set_registers(
        self, env: AppEnv, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("DPU_PLAIN", "here")
        env.register_env_var("DPU_PLAIN", required=True)
        assert env.get_env_var("DPU_PLAIN") == "here"

    @pytest.mark.parametrize("value", [None, ""])
    def test_an_unset_or_empty_required_variable_stops_the_program(
        self, env: AppEnv, monkeypatch: pytest.MonkeyPatch, value: str | None
    ) -> None:
        if value is not None:
            monkeypatch.setenv("DPU_MISSING", value)
        with pytest.raises(MissingSettingError, match="DPU_MISSING is required but not set"):
            env.register_env_var("DPU_MISSING", required=True)

    def test_the_message_says_where_it_stands_in_the_env_files(
        self, env: AppEnv, tmp_path: Path
    ) -> None:
        (tmp_path / ".env.secret").write_text("DPU_MISSING=\n")
        env.load_env_files(tmp_path, (".env", ".env.secret"))
        with pytest.raises(MissingSettingError) as excinfo:
            env.register_env_var("DPU_MISSING", required=True)
        message = str(excinfo.value)
        assert "present in .env.secret but empty after parsing" in message
        assert str(tmp_path / ".env") in message

    def test_it_is_a_clean_exit_not_a_crash(self) -> None:
        """A SystemExit prints its message without a traceback."""
        assert issubclass(MissingSettingError, SystemExit)


class TestDefault:
    def test_an_unset_variable_uses_its_default_without_a_warning(
        self, env: AppEnv, env_log: pytest.LogCaptureFixture
    ) -> None:
        env.register_env_var("DPU_MISSING", default="fallback")
        assert env_log.records == []
        assert env.get_env_var("DPU_MISSING") == "fallback"
        assert _line(env, "DPU_MISSING").split()[1:] == ["fallback", "(default)"]

    def test_a_set_value_wins_and_is_not_marked(
        self, env: AppEnv, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("DPU_PLAIN", "actual")
        env.register_env_var("DPU_PLAIN", default="fallback")
        assert env.get_env_var("DPU_PLAIN") == "actual"
        assert _line(env, "DPU_PLAIN").split()[1:] == ["actual"]

    @pytest.mark.parametrize("private", [False, True])
    def test_an_empty_value_stays_empty(
        self, env: AppEnv, monkeypatch: pytest.MonkeyPatch, private: bool
    ) -> None:
        monkeypatch.setenv("DPU_EMPTY", "")
        env.register_env_var("DPU_EMPTY", private=private, default="fallback")
        assert env.get_env_var("DPU_EMPTY") == ""
        assert _line(env, "DPU_EMPTY").split()[1:] == ["(empty)"]

    def test_the_default_may_be_empty(self, env: AppEnv, env_log: pytest.LogCaptureFixture) -> None:
        env.register_env_var("DPU_MISSING", default="")
        assert env_log.records == []
        assert env.get_env_var("DPU_MISSING") == ""
        assert _line(env, "DPU_MISSING").split()[1:] == ["(empty)", "(default)"]

    def test_a_private_default_is_masked_and_redacted(self, env: AppEnv) -> None:
        env.register_env_var("DPU_SECRET", private=True, default=UNKNOWN_SHAPE_KEY)
        assert _line(env, "DPU_SECRET").endswith("zz…pe (40 chars) (default)")
        assert env.redact(f"rejected key {UNKNOWN_SHAPE_KEY}") == f"rejected key {REDACTED}"

    def test_a_url_password_in_a_default_is_hidden(self, env: AppEnv) -> None:
        env.register_env_var("DPU_URL", default=f"https://me:{URL_PASSWORD}@example.invalid/")
        assert _line(env, "DPU_URL").endswith("https://me:****@example.invalid/ (default)")

    @pytest.mark.parametrize("default", ["fallback", ""])
    def test_required_with_a_default_is_a_mistake(self, env: AppEnv, default: str) -> None:
        with pytest.raises(ValueError, match="both required and have a default"):
            env.register_env_var("DPU_PLAIN", required=True, default=default)


class TestRefuse:
    def test_a_sample_value_stops_the_program_without_showing_it(
        self, env: AppEnv, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("DPU_SECRET", SAMPLE_KEY)
        with pytest.raises(RefusedSettingError, match="DPU_SECRET") as excinfo:
            env.register_env_var("DPU_SECRET", private=True, refuse={"other", SAMPLE_KEY})
        assert SAMPLE_KEY not in str(excinfo.value)

    def test_the_message_names_the_env_files(
        self, env: AppEnv, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("DPU_SECRET", "placeholder")  # so that the loaded value is undone
        monkeypatch.delenv("DPU_SECRET")
        (tmp_path / ".env").write_text(f"DPU_SECRET={SAMPLE_KEY}\n")
        env.load_env_files(tmp_path, (".env",))
        with pytest.raises(RefusedSettingError) as excinfo:
            env.register_env_var("DPU_SECRET", refuse=[SAMPLE_KEY])
        assert str(tmp_path / ".env") in str(excinfo.value)
        assert SAMPLE_KEY not in str(excinfo.value)

    def test_a_refused_default_stops_the_program(self, env: AppEnv) -> None:
        with pytest.raises(RefusedSettingError) as excinfo:
            env.register_env_var("DPU_SECRET", default=SAMPLE_KEY, refuse={SAMPLE_KEY})
        assert SAMPLE_KEY not in str(excinfo.value)

    def test_only_an_exact_match_is_refused(
        self, env: AppEnv, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("DPU_SECRET", f"{SAMPLE_KEY}-2")
        env.register_env_var("DPU_SECRET", refuse={SAMPLE_KEY})
        assert env.get_env_var("DPU_SECRET") == f"{SAMPLE_KEY}-2"

    def test_an_unset_variable_passes_unless_required(self, env: AppEnv) -> None:
        env.register_env_var("DPU_MISSING", refuse={SAMPLE_KEY})
        assert env.get_env_var("DPU_MISSING") is None
        with pytest.raises(MissingSettingError):
            env.register_env_var("DPU_MISSING", required=True, refuse={SAMPLE_KEY})

    def test_one_string_is_a_mistake(self, env: AppEnv) -> None:
        """Every part of the string would match, the empty value included."""
        with pytest.raises(TypeError, match="not one string"):
            env.register_env_var("DPU_SECRET", refuse=SAMPLE_KEY)

    def test_it_is_a_clean_exit_not_a_crash(self) -> None:
        assert issubclass(RefusedSettingError, SystemExit)


class TestOrDefault:
    def test_its_own_default_wins_over_the_registered_one(self, env: AppEnv) -> None:
        env.register_env_var("DPU_MISSING", default="registered")
        assert env.get_env_var_or_default("DPU_MISSING", "fallback") == "fallback"

    def test_returns_the_value_when_registered(
        self, env: AppEnv, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("DPU_PLAIN", "actual")
        env.register_env_var("DPU_PLAIN")
        assert env.get_env_var_or_default("DPU_PLAIN", "fallback") == "actual"

    def test_falls_back_when_unregistered_and_unset(self, env: AppEnv) -> None:
        """Tests and module-level code run before registration and must not raise."""
        assert env.get_env_var_or_default("DPU_MISSING", "fallback") == "fallback"

    def test_reads_an_unregistered_variable_that_is_set(
        self, env: AppEnv, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A forgotten registration must not silently ignore a configured setting."""
        monkeypatch.setenv("DPU_PLAIN", "from-env")
        assert env.get_env_var_or_default("DPU_PLAIN", "fallback") == "from-env"

    def test_keeps_an_empty_value(self, env: AppEnv, monkeypatch: pytest.MonkeyPatch) -> None:
        """Callers decide whether empty means unset."""
        monkeypatch.setenv("DPU_EMPTY", "")
        env.register_env_var("DPU_EMPTY")
        assert env.get_env_var_or_default("DPU_EMPTY", "fallback") == ""


@pytest.fixture
def configured(env: AppEnv, monkeypatch: pytest.MonkeyPatch) -> AppEnv:
    monkeypatch.setenv("DPU_PLAIN", "plain value")
    monkeypatch.setenv("DPU_SECRET", NEW_GEMINI_KEY)
    monkeypatch.setenv("DPU_URL", f"mongodb+srv://reader:{URL_PASSWORD}@db.example.invalid/x")
    env.set_app_name("TestApp")
    env.register_env_var("DPU_PLAIN")
    env.register_env_var("DPU_SECRET", private=True)
    env.register_env_var("DPU_URL")
    return env


class TestStartupLines:
    def test_names_the_app(self, configured: AppEnv) -> None:
        assert "TestApp environment at " in configured.get_startup_lines()[1]

    def test_shows_a_plain_value(self, configured: AppEnv) -> None:
        assert _line(configured, "DPU_PLAIN").endswith("plain value")

    def test_masks_a_secret_to_its_ends_and_length(self, configured: AppEnv) -> None:
        assert _line(configured, "DPU_SECRET").endswith("AQ…xy (54 chars)")

    def test_hides_a_url_password(self, configured: AppEnv) -> None:
        assert _line(configured, "DPU_URL").endswith("reader:****@db.example.invalid/x")

    def test_no_secret_appears(self, configured: AppEnv) -> None:
        text = "\n".join(configured.get_startup_lines())
        assert NEW_GEMINI_KEY not in text
        assert NEW_GEMINI_KEY[:3] not in text
        assert URL_PASSWORD not in text

    def test_no_secret_reaches_the_log(
        self, configured: AppEnv, env_log: pytest.LogCaptureFixture
    ) -> None:
        configured.show_env()
        out = env_log.text
        assert "DPU_SECRET" in out
        assert NEW_GEMINI_KEY not in out
        assert URL_PASSWORD not in out

    def test_lists_the_env_files_read(
        self, env: AppEnv, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        assert not any("Env files" in line for line in env.get_startup_lines())
        monkeypatch.setenv("DPU_PLAIN", "placeholder")
        monkeypatch.delenv("DPU_PLAIN")
        (tmp_path / ".env").write_text("DPU_PLAIN=from file\n")
        env.load_env_files(tmp_path, (".env", ".env.local"))
        assert f"  Env files read: {tmp_path / '.env'}" in env.get_startup_lines()

    def test_says_when_no_env_file_was_found(self, env: AppEnv, tmp_path: Path) -> None:
        env.load_env_files(tmp_path, (".env",))
        assert "  Env files read: none found" in env.get_startup_lines()


class TestWhereTheLinesGo:
    def test_importing_sets_up_no_handler(self) -> None:
        assert logging.getLogger("degel_python_utils.env").handlers == []

    def test_set_logger_routes_the_banner_and_warnings(
        self, env: AppEnv, caplog: pytest.LogCaptureFixture
    ) -> None:
        app_logger = logging.getLogger("test_env.the_app")
        env.set_logger(app_logger)
        with caplog.at_level(logging.INFO, logger="test_env.the_app"):
            env.register_env_var("DPU_MISSING")
            env.show_env()
        assert {record.name for record in caplog.records} == {"test_env.the_app"}
        assert "DPU_MISSING not found" in caplog.text
        assert "DPU_MISSING" in caplog.records[-2].getMessage()

    @pytest.mark.parametrize(
        ("configure", "on_stdout"),
        [
            ("", True),  # nothing configured: the registry prints to stdout itself
            ("logging.basicConfig(stream=sys.stderr, level=logging.INFO)", False),
        ],
    )
    def test_follows_the_application_logging_setup(self, configure: str, on_stdout: bool) -> None:
        """In a fresh process: pytest itself always configures handlers on the root logger."""
        script = (
            "import logging, sys\n"
            f"{configure}\n"
            "from degel_python_utils import the_app_env\n"
            "the_app_env.set_app_name('Probe')\n"
            "the_app_env.show_env()\n"
        )
        done = subprocess.run(  # noqa: S603 (this interpreter, a fixed script)
            [sys.executable, "-c", script], capture_output=True, text=True, check=True
        )
        assert ("Probe environment" in done.stdout) is on_stdout
        assert ("Probe environment" in done.stderr) is not on_stdout


class TestRedact:
    def test_removes_a_registered_secret_of_unknown_shape(
        self, env: AppEnv, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The configured key is removed by value, whatever its format."""
        monkeypatch.setenv("DPU_SECRET", UNKNOWN_SHAPE_KEY)
        env.register_env_var("DPU_SECRET", private=True)
        assert env.redact(f"rejected key {UNKNOWN_SHAPE_KEY}") == f"rejected key {REDACTED}"

    def test_leaves_a_value_that_is_not_private(
        self, env: AppEnv, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("DPU_PLAIN", UNKNOWN_SHAPE_KEY)
        env.register_env_var("DPU_PLAIN")
        assert UNKNOWN_SHAPE_KEY in env.redact(f"value {UNKNOWN_SHAPE_KEY}")

    def test_removes_a_key_of_known_shape_that_is_not_registered(self, env: AppEnv) -> None:
        assert env.redact(f"key {NEW_GEMINI_KEY}") == f"key {REDACTED}"
