"""Tests for degel_python_utils.files.

The point of an atomic write is what happens when it fails, so most of these make it fail.
"""

import os
import stat
from collections.abc import Iterator
from pathlib import Path

import pytest

from degel_python_utils.files import atomic_write_bytes, atomic_write_text


@pytest.fixture
def umask_027() -> Iterator[None]:
    """A umask that differs from the usual one, so that a fixed mode would show."""
    previous = os.umask(0o027)
    yield
    os.umask(previous)


def _mode(path: Path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


def _fail(*_args: object) -> None:
    raise OSError("disk full")


class TestContent:
    def test_writes_a_new_file(self, tmp_path: Path) -> None:
        atomic_write_text(tmp_path / "a.txt", "שלום\n")
        assert (tmp_path / "a.txt").read_bytes() == "שלום\n".encode()
        assert [entry.name for entry in tmp_path.iterdir()] == ["a.txt"]

    def test_replaces_the_whole_content(self, tmp_path: Path) -> None:
        path = tmp_path / "a.bin"
        path.write_bytes(b"a much longer old content")
        atomic_write_bytes(path, b"\x00new")
        assert path.read_bytes() == b"\x00new"

    def test_uses_the_encoding_and_keeps_line_endings(self, tmp_path: Path) -> None:
        atomic_write_text(tmp_path / "a.txt", "é\r\nb\n", encoding="latin-1")
        assert (tmp_path / "a.txt").read_bytes() == b"\xe9\r\nb\n"

    def test_accepts_the_longest_file_name(self, tmp_path: Path) -> None:
        """A temporary name built from the file's own would be too long."""
        path = tmp_path / ("n" * 255)
        atomic_write_text(path, "x")
        assert path.read_text() == "x"


class TestFailure:
    @pytest.mark.parametrize("step", ["os.fsync", "pathlib.Path.replace"])
    def test_the_old_file_survives_and_nothing_is_left_behind(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, step: str
    ) -> None:
        path = tmp_path / "a.txt"
        path.write_text("old")
        monkeypatch.setattr(step, _fail)
        with pytest.raises(OSError, match="disk full"):
            atomic_write_text(path, "new")
        assert path.read_text() == "old"
        assert [entry.name for entry in tmp_path.iterdir()] == ["a.txt"]

    def test_text_that_cannot_be_encoded_leaves_the_old_file(self, tmp_path: Path) -> None:
        path = tmp_path / "a.txt"
        path.write_text("old")
        with pytest.raises(UnicodeEncodeError):
            atomic_write_text(path, "é", encoding="ascii")
        assert path.read_text() == "old"

    def test_a_missing_folder_is_an_error(self, tmp_path: Path) -> None:
        with pytest.raises(FileNotFoundError):
            atomic_write_text(tmp_path / "missing" / "a.txt", "x")


@pytest.mark.skipif(os.name != "posix", reason="POSIX permissions")
@pytest.mark.usefixtures("umask_027")
class TestPermissions:
    def test_a_new_file_gets_the_usual_ones(self, tmp_path: Path) -> None:
        atomic_write_text(tmp_path / "a.txt", "x")
        assert _mode(tmp_path / "a.txt") == 0o640

    @pytest.mark.parametrize("mode", [0o600, 0o444, 0o666])
    def test_a_replaced_file_keeps_its_own(self, tmp_path: Path, mode: int) -> None:
        path = tmp_path / "a.txt"
        path.write_text("old")
        path.chmod(mode)
        atomic_write_text(path, "new")
        assert path.read_text() == "new"
        assert _mode(path) == mode

    @pytest.mark.parametrize("exists", [False, True])
    def test_a_given_mode_wins(self, tmp_path: Path, exists: bool) -> None:
        path = tmp_path / "a.txt"
        if exists:
            path.write_text("old")
        atomic_write_text(path, "new", mode=0o664)
        assert _mode(path) == 0o664


class TestSymbolicLink:
    @pytest.mark.parametrize("target_exists", [False, True])
    def test_the_link_stays_and_its_target_is_written(
        self, tmp_path: Path, target_exists: bool
    ) -> None:
        folder = tmp_path / "real"
        folder.mkdir()
        if target_exists:
            (folder / "a.txt").write_text("old")
        link = tmp_path / "link.txt"
        link.symlink_to(folder / "a.txt")
        atomic_write_text(link, "new")
        assert link.is_symlink()
        assert (folder / "a.txt").read_text() == "new"
