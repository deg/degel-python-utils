"""Tests for degel_python_utils.masking."""

import pytest

from degel_python_utils.masking import (
    REDACTED,
    mask_secret,
    mask_url_password,
    redact_secrets,
)

# Invented values in the shapes of the real ones.
NEW_GEMINI_KEY = "AQ.not-a-real-gemini-key-but-fifty-three-chars-long-xy"
OLD_GEMINI_KEY = "AIzaNotARealKeyButThirtyNineCharsLong12"
ANTHROPIC_KEY = "sk-ant-api03-THISISNOTAREALKEYBUTISLONG-abcd"
UNKNOWN_SHAPE_KEY = "zz9-plural-z-alpha-not-a-known-key-shape"


class TestMaskSecret:
    def test_shows_two_characters_at_each_end_and_the_length(self) -> None:
        """Enough to tell the new Gemini key from the old one."""
        assert mask_secret(NEW_GEMINI_KEY) == "AQ…xy (54 chars)"
        assert mask_secret(OLD_GEMINI_KEY) == "AI…12 (39 chars)"

    def test_a_short_secret_shows_only_its_length(self) -> None:
        assert mask_secret("short-key") == "set (9 chars)"

    def test_boundary(self) -> None:
        assert mask_secret("a" * 15) == "set (15 chars)"
        assert mask_secret("a" * 16) == "aa…aa (16 chars)"

    def test_empty_means_not_set(self) -> None:
        assert mask_secret("") == "(not set)"

    @pytest.mark.parametrize("secret", [NEW_GEMINI_KEY, OLD_GEMINI_KEY, ANTHROPIC_KEY])
    def test_never_shows_more_than_the_ends(self, secret: str) -> None:
        assert secret[:3] not in mask_secret(secret)


class TestMaskUrlPassword:
    def test_hides_the_password(self) -> None:
        url = "mongodb+srv://reader:hunter2-very-secret@db.example.invalid/x"
        assert mask_url_password(url) == "mongodb+srv://reader:****@db.example.invalid/x"

    def test_a_url_without_password_is_unchanged(self) -> None:
        assert mask_url_password("https://example.invalid/a?b=c") == "https://example.invalid/a?b=c"

    def test_text_that_is_not_a_url_is_unchanged(self) -> None:
        assert mask_url_password("not a url") == "not a url"

    def test_an_unparseable_url_is_unchanged(self) -> None:
        assert mask_url_password("http://[::1") == "http://[::1"


class TestRedactSecrets:
    @pytest.mark.parametrize("key", [NEW_GEMINI_KEY, OLD_GEMINI_KEY, ANTHROPIC_KEY])
    def test_removes_keys_of_known_shapes(self, key: str) -> None:
        text = f"400 Bad Request: API key {key} not valid. Please pass a valid key."
        assert redact_secrets(text) == (
            f"400 Bad Request: API key {REDACTED} not valid. Please pass a valid key."
        )

    def test_removes_a_given_secret_of_unknown_shape(self) -> None:
        """A pattern alone misses a key format it does not know."""
        text = f"rejected key {UNKNOWN_SHAPE_KEY}"
        assert UNKNOWN_SHAPE_KEY in redact_secrets(text)
        assert redact_secrets(text, [UNKNOWN_SHAPE_KEY]) == f"rejected key {REDACTED}"

    def test_a_short_given_secret_is_not_removed(self) -> None:
        """Replacing a few characters would mangle ordinary words."""
        assert redact_secrets("the cat sat", ["cat"]) == "the cat sat"

    def test_a_secret_containing_another_is_removed_whole(self) -> None:
        inner = "0123456789abcdef"
        outer = f"prefix-{inner}-suffix"
        assert redact_secrets(f"[{outer}]", [inner, outer]) == f"[{REDACTED}]"

    def test_ordinary_prose_is_unchanged(self) -> None:
        text = "Asking AQ. and sk- about AIza, briefly."
        assert redact_secrets(text) == text

    def test_none_passes_through(self) -> None:
        assert redact_secrets(None) is None
