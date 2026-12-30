"""Tests for degel_python_utils.web."""

import pytest

from degel_python_utils.web import MAX_RETURN_PATH, safe_return_path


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
