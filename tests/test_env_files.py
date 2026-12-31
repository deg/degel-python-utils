"""Tests for degel_python_utils.env_files.

Precedence, ${VAR} across files, the shell winning, literal # and $, missing files, the
files read, and the guard against a setting in the wrong file.
"""

import os
from pathlib import Path
from typing import ClassVar

import pytest
from dotenv import dotenv_values

from degel_python_utils.env_files import (
    MisplacedSettingError,
    describe_source,
    find_project_root,
    load_env_files,
)

FILES = (".env", ".env.secret", ".env.local")
VAR = "DPU_TEST_ENV_FILES_VAR"
SECRET = "DPU_TEST_ENV_FILES_SECRET"  # noqa: S105 (a variable name)


@pytest.fixture(autouse=True)
def _unset(monkeypatch: pytest.MonkeyPatch) -> None:
    """Start with the variables unset, and restore that afterwards: the loader sets them."""
    for name in (VAR, SECRET):
        monkeypatch.setenv(name, "placeholder")
        monkeypatch.delenv(name)


def _write(root: Path, name: str, text: str) -> None:
    (root / name).write_text(text)


class TestPrecedence:
    def test_a_later_file_overrides_an_earlier_one(self, tmp_path: Path) -> None:
        _write(tmp_path, ".env", f"{VAR}=shared\n")
        _write(tmp_path, ".env.secret", f"{VAR}=secret\n")
        _write(tmp_path, ".env.local", f"{VAR}=this machine\n")
        load_env_files(tmp_path, FILES)
        assert os.environ[VAR] == "this machine"

    def test_the_order_given_decides_not_the_names(self, tmp_path: Path) -> None:
        _write(tmp_path, ".env", f"{VAR}=shared\n")
        _write(tmp_path, ".env.local", f"{VAR}=this machine\n")
        load_env_files(tmp_path, (".env.local", ".env"))
        assert os.environ[VAR] == "shared"

    def test_a_variable_already_set_wins_over_every_file(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """`MONGODB_URI=<url> make ...` must reach another database on purpose."""
        monkeypatch.setenv(VAR, "shell")
        _write(tmp_path, ".env.secret", f"{VAR}=secret\n")
        _write(tmp_path, ".env.local", f"{VAR}=this machine\n")
        load_env_files(tmp_path, FILES)
        assert os.environ[VAR] == "shell"

    def test_a_file_names_a_value_from_an_earlier_file(self, tmp_path: Path) -> None:
        """MONGODB_URI=${MONGODB_PROD_URI}, with the URL kept in .env.secret."""
        _write(tmp_path, ".env.secret", f"{SECRET}=mongodb+srv://u:p@host/db\n")
        _write(tmp_path, ".env.local", f"{VAR}=${{{SECRET}}}\n")
        load_env_files(tmp_path, FILES)
        assert os.environ[VAR] == "mongodb+srv://u:p@host/db"


class TestValuesBuiltFromOthers:
    """${VAR} follows the same precedence as the variables themselves."""

    def test_an_override_from_the_shell_reaches_the_values_built_from_it(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """2.1.0 kept the shell's SECRET, but built VAR from the file's."""
        monkeypatch.setenv(SECRET, "shell")
        _write(tmp_path, ".env", f"{SECRET}=file\n{VAR}=${{{SECRET}}}/db\n")
        load_env_files(tmp_path, FILES)
        assert os.environ[VAR] == "shell/db"

    def test_the_same_file_wins_over_an_earlier_one(self, tmp_path: Path) -> None:
        _write(tmp_path, ".env", f"{SECRET}=earlier\n")
        _write(tmp_path, ".env.local", f"{SECRET}=same\n{VAR}=${{{SECRET}}}/db\n")
        load_env_files(tmp_path, FILES)
        assert os.environ[VAR] == "same/db"

    def test_a_later_file_does_not_change_a_value_already_built(self, tmp_path: Path) -> None:
        _write(tmp_path, ".env", f"{SECRET}=earlier\n{VAR}=${{{SECRET}}}/db\n")
        _write(tmp_path, ".env.local", f"{SECRET}=later\n")
        load_env_files(tmp_path, FILES)
        assert os.environ[SECRET] == "later"
        assert os.environ[VAR] == "earlier/db"

    def test_a_value_can_extend_its_own_earlier_one(self, tmp_path: Path) -> None:
        _write(tmp_path, ".env", f"{VAR}=a\n{VAR}=${{{VAR}}}:b\n")
        _write(tmp_path, ".env.local", f"{VAR}=${{{VAR}}}:c\n")
        load_env_files(tmp_path, FILES)
        assert os.environ[VAR] == "a:b:c"

    def test_a_name_with_no_value_does_not_hide_an_earlier_one(self, tmp_path: Path) -> None:
        _write(tmp_path, ".env", f"{SECRET}=earlier\n")
        _write(tmp_path, ".env.local", f"{SECRET}\n{VAR}=${{{SECRET}}}/db\n")
        load_env_files(tmp_path, FILES)
        assert os.environ[SECRET] == "earlier"
        assert os.environ[VAR] == "earlier/db"

    def test_a_default_is_used_only_when_there_is_no_value(self, tmp_path: Path) -> None:
        _write(tmp_path, ".env", f"{VAR}=${{{SECRET}:-fallback}}/db\n")
        load_env_files(tmp_path, FILES)
        assert os.environ[VAR] == "fallback/db"


class TestLiteralValues:
    """Why the parsing is done here and not by make or the shell."""

    def test_a_hash_survives_intact(self, tmp_path: Path) -> None:
        """A Makefile's `-include` would cut the value at the '#'."""
        _write(tmp_path, ".env.secret", f"{VAR}=abc#def\n")
        load_env_files(tmp_path, FILES)
        assert os.environ[VAR] == "abc#def"

    def test_a_dollar_is_not_expanded(self, tmp_path: Path) -> None:
        """make and `set -a; . file` would both expand $HOME."""
        _write(tmp_path, ".env.secret", f"{VAR}=abc$HOME def\n")
        load_env_files(tmp_path, FILES)
        assert "$HOME" in os.environ[VAR]

    @pytest.mark.parametrize(
        ("written", "loaded"),
        [
            ("foo #bar", "foo"),
            ('"foo #bar"', "foo #bar"),
            ("'foo #bar'", "foo #bar"),
            (r'"a\nb"', "a\nb"),
            (r"'a\nb'", r"a\nb"),
            (r"a\nb", r"a\nb"),
            (f"'${{{SECRET}}}'", "kept"),
        ],
    )
    def test_comments_quotes_and_escapes_are_as_the_guide_says(
        self, tmp_path: Path, written: str, loaded: str
    ) -> None:
        _write(tmp_path, ".env", f"{SECRET}=kept\n{VAR}={written}\n")
        load_env_files(tmp_path, FILES)
        assert os.environ[VAR] == loaded

    def test_dotenv_parses_those_values_the_same_way(self, tmp_path: Path) -> None:
        """Guards the two tests above against a change in python-dotenv."""
        _write(tmp_path, ".env", "K1=abc#def\nK2=abc$HOME\n")
        assert dotenv_values(tmp_path / ".env") == {"K1": "abc#def", "K2": "abc$HOME"}


class TestFilesRead:
    def test_returns_the_files_read_in_the_order_given(self, tmp_path: Path) -> None:
        _write(tmp_path, ".env", "A=1\n")
        _write(tmp_path, ".env.local", "B=2\n")
        assert load_env_files(tmp_path, FILES) == [tmp_path / ".env", tmp_path / ".env.local"]

    def test_missing_files_are_not_an_error(self, tmp_path: Path) -> None:
        assert load_env_files(tmp_path, FILES) == []


class TestForbidden:
    FORBIDDEN: ClassVar = {
        ".env.secret": {VAR: "Put it in .env.local; make cannot read .env.secret."}
    }

    @pytest.mark.parametrize(
        "line",
        [
            f"{VAR}=http://localhost:43435",
            # python-dotenv honours `export`, so this loads like the bare form and must
            # not slip past the guard.
            f"export {VAR}=http://localhost:43435",
            f"   export    {VAR}=http://localhost:43435",
        ],
    )
    def test_a_forbidden_setting_is_refused(self, tmp_path: Path, line: str) -> None:
        _write(tmp_path, ".env.secret", f"{line}\n{SECRET}=kept\n")
        with pytest.raises(MisplacedSettingError) as excinfo:
            load_env_files(tmp_path, FILES, forbidden=self.FORBIDDEN)
        message = str(excinfo.value)
        assert VAR in message
        assert ".env.local" in message  # says where it belongs

    def test_nothing_is_loaded_when_a_setting_is_refused(self, tmp_path: Path) -> None:
        _write(tmp_path, ".env", f"{SECRET}=from-env\n")
        _write(tmp_path, ".env.secret", f"{VAR}=x\n")
        with pytest.raises(MisplacedSettingError):
            load_env_files(tmp_path, FILES, forbidden=self.FORBIDDEN)
        assert SECRET not in os.environ

    def test_the_same_setting_is_fine_in_another_file(self, tmp_path: Path) -> None:
        _write(tmp_path, ".env.local", f"{VAR}=http://localhost:43435\n")
        load_env_files(tmp_path, FILES, forbidden=self.FORBIDDEN)
        assert os.environ[VAR] == "http://localhost:43435"


class TestDescribeSource:
    def test_set(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv(VAR, "SUPERSECRETKEY123")
        assert describe_source(VAR, tmp_path, FILES) == "set"

    def test_present_but_empty(self, tmp_path: Path) -> None:
        _write(tmp_path, ".env.secret", f"export {VAR}=\n")
        assert describe_source(VAR, tmp_path, FILES) == (
            "present in .env.secret but empty after parsing"
        )

    def test_not_set(self, tmp_path: Path) -> None:
        assert describe_source(VAR, tmp_path, FILES) == "not set"


class TestFindProjectRoot:
    def test_finds_the_nearest_directory_with_every_marker(self, tmp_path: Path) -> None:
        (tmp_path / ".git").mkdir()
        (tmp_path / "Makefile").write_text("")
        nested = tmp_path / "a" / "b"
        nested.mkdir(parents=True)
        (tmp_path / "a" / "Makefile").write_text("")  # one marker only: not the root
        assert find_project_root(nested / "file.py", (".git", "Makefile")) == tmp_path

    def test_a_directory_start_counts_itself(self, tmp_path: Path) -> None:
        (tmp_path / ".git").write_text("gitdir: elsewhere\n")  # as in a worktree
        assert find_project_root(tmp_path) == tmp_path

    def test_raises_when_not_found(self, tmp_path: Path) -> None:
        with pytest.raises(FileNotFoundError, match="no-such-marker"):
            find_project_root(tmp_path, ("no-such-marker",))

    def test_finds_this_repository(self) -> None:
        root = find_project_root(Path(__file__), (".git", "pyproject.toml"))
        assert (root / "src" / "degel_python_utils").is_dir()
