"""Tests for degel_python_utils.web."""

import hashlib
import os
from pathlib import Path

import pytest

from degel_python_utils.web import MAX_RETURN_PATH, safe_return_path, static_url


class TestSafeReturnPath:
    @pytest.mark.parametrize(
        "path",
        [
            "/",
            "/reports/2026",
            "/search?q=a+b&page=2#results",
            "/open?url=https://example.invalid//x",  # another site, but only as data
            "/a//b",
            "/%2Fexample.invalid",  # browsers do not decode this into a second slash
            "/שלום",
        ],
    )
    def test_returns_a_path_on_this_site(self, path: str) -> None:
        assert safe_return_path(path) == path

    @pytest.mark.parametrize(
        "path",
        [
            None,
            "",
            "reports",
            "https://example.invalid/",
            "javascript:alert(1)",
            " //example.invalid",
            "\\\\example.invalid",
            "//example.invalid",
            "///example.invalid",
            "/\\example.invalid",
            "/\t/example.invalid",
            "/\n/example.invalid",
            "/\r\\example.invalid",
            "\t//example.invalid",
            "/a\r\nSet-Cookie: x=1",
            "/a\x00",
            "/a\x7f",
        ],
    )
    def test_refuses_anything_else(self, path: str | None) -> None:
        assert safe_return_path(path) == "/"

    def test_refuses_a_path_over_the_limit(self) -> None:
        longest = "/" + "a" * (MAX_RETURN_PATH - 1)
        assert safe_return_path(longest) == longest
        assert safe_return_path(longest + "a") == "/"

    def test_the_limit_can_be_changed(self) -> None:
        assert safe_return_path("/abc", max_length=4) == "/abc"
        assert safe_return_path("/abcd", max_length=4) == "/"


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    (tmp_path / "css").mkdir()
    (tmp_path / "css" / "site.css").write_text("body {}")
    return tmp_path


class TestStaticUrl:
    def test_the_link_carries_a_hash_of_the_content(self, folder: Path) -> None:
        version = hashlib.sha256(b"body {}").hexdigest()[:12]
        assert static_url("css/site.css", folder=folder) == f"/static/css/site.css?v={version}"

    def test_an_edit_changes_the_link_without_a_restart(self, folder: Path) -> None:
        """Same length, so only the modification time shows the change."""
        path = folder / "css" / "site.css"
        before = static_url("css/site.css", folder=folder)
        path.write_text("body []")
        os.utime(path, ns=(0, path.stat().st_mtime_ns + 1))
        assert static_url("css/site.css", folder=folder) != before

    def test_touching_the_file_keeps_the_link(self, folder: Path) -> None:
        """Unlike a version made from the modification time, as after a new checkout."""
        before = static_url("css/site.css", folder=folder)
        os.utime(folder / "css" / "site.css", ns=(0, 0))
        assert static_url("css/site.css", folder=folder) == before

    def test_an_unchanged_file_is_read_once(
        self, folder: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        first = static_url("css/site.css", folder=folder)

        def fail(_path: Path) -> bytes:
            raise AssertionError("read again")

        monkeypatch.setattr(Path, "read_bytes", fail)
        assert static_url("css/site.css", folder=folder) == first

    @pytest.mark.parametrize("name", ["missing.css", "css"])
    def test_a_missing_file_or_a_folder_gives_a_plain_link(self, folder: Path, name: str) -> None:
        assert static_url(name, folder=folder) == f"/static/{name}"

    def test_a_file_that_appears_later_gets_a_version(self, folder: Path) -> None:
        assert static_url("new.js", folder=folder) == "/static/new.js"
        (folder / "new.js").write_text("1")
        assert static_url("new.js", folder=folder).startswith("/static/new.js?v=")

    @pytest.mark.parametrize("prefix", ["/assets", "/assets/"])
    def test_the_prefix_can_be_changed(self, folder: Path, prefix: str) -> None:
        url = static_url("css/site.css", folder=folder, prefix=prefix)
        assert url.startswith("/assets/css/site.css?v=")

    def test_a_name_is_quoted(self, folder: Path) -> None:
        (folder / "a #1?.png").write_bytes(b"x")
        assert static_url("a #1?.png", folder=folder).startswith("/static/a%20%231%3F.png?v=")
