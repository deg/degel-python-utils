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

    def test_an_unparseable_url_without_password_is_unchanged(self) -> None:
        assert mask_url_password("http://[::1") == "http://[::1"

    @pytest.mark.parametrize(
        "password", ["se#cret", "se?cret", "se/cret", "p@ss#word", "a:b", "a\nb"]
    )
    def test_hides_a_password_with_an_unescaped_character(self, password: str) -> None:
        """A URL parser ends the host at the first # ? or /, and so misses the password."""
        url = f"mongodb://u:{password}@host.example.invalid/db"
        assert mask_url_password(url) == "mongodb://u:****@host.example.invalid/db"

    def test_hides_the_password_of_an_unparseable_url(self) -> None:
        assert mask_url_password("http://u:hunter2@[::1/x") == "http://u:****@[::1/x"

    def test_hides_every_password_in_a_list_of_urls(self) -> None:
        masked = mask_url_password("nats://u:first-pw@h1,nats://u:second-pw@h2")
        assert masked == "nats://u:****@h2"

    @pytest.mark.parametrize(
        ("url", "masked"),
        [
            ("redis://:hunter2@host/0", "redis://:****@host/0"),
            ("//u:hunter2@host/x", "//u:****@host/x"),
        ],
    )
    def test_hides_a_password_with_no_user_or_no_scheme(self, url: str, masked: str) -> None:
        assert mask_url_password(url) == masked

    @pytest.mark.parametrize(
        "url",
        [
            "https://example.invalid/@user/post",
            "https://example.invalid/?email=a@b.example",
            "https://user@example.invalid:8080/x",
        ],
    )
    def test_an_at_sign_that_follows_no_password_is_unchanged(self, url: str) -> None:
        assert mask_url_password(url) == url

    def test_a_port_before_a_later_at_sign_is_hidden_too(self) -> None:
        """It cannot be told apart from a password that starts with digits."""
        assert mask_url_password("http://localhost:8080/@me") == "http://localhost:****@me"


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

    @pytest.mark.parametrize(
        "text",
        [
            "https://blog.example.invalid/risk-management-framework-for-ai",
            "task-550e8400-e29b-41d4-a716-446655440000 finished",
            "my_task-550e8400-e29b-41d4-a716-446655440000",
            "disk-usage-report-2026-12-31-final.txt",
            "Task-List-For-The-New-Release-Plan",
            "ask-the-experts-session-2026-final",
            "/sk-learn-pipeline-tutorial-for-beginners",
        ],
    )
    def test_words_that_hold_sk_are_unchanged(self, text: str) -> None:
        """2.1.0 took the sk- in risk- or task- for the start of a key."""
        assert redact_secrets(text) == text

    @pytest.mark.parametrize(
        "before",
        ["key=", '"', "key%3D", "key%3a", "%0A", "\\n", "\\u000a", "\x1b[32m", "1", "key", "_"],
    )
    def test_removes_a_key_whatever_it_directly_follows(self, before: str) -> None:
        """A plain word boundary would miss a key after an escape or a color code."""
        assert redact_secrets(f"{before}{ANTHROPIC_KEY} rejected") == f"{before}{REDACTED} rejected"

    @pytest.mark.parametrize(
        "key",
        [
            "sk-" + "0a1b" * 8,
            "sk-proj-" + "aB3_-xY9" * 6,
            "sk-" + "a" * 19 + "7",
            "sk-" + "a" * 40 + "Z",
        ],
    )
    def test_removes_each_form_of_sk_key(self, key: str) -> None:
        assert redact_secrets(f"key {key}.") == f"key {REDACTED}."

    def test_none_passes_through(self) -> None:
        assert redact_secrets(None) is None
