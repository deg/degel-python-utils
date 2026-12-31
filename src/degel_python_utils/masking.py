"""Keep secrets out of logs: mask one for display, or remove them from a text.

# Show which secret is in use

```python
mask_secret(key)          # AQ…xy (53 chars)
mask_url_password(url)    # postgresql://app:****@db.example.com/main
```

The first and last 2 characters and the length are enough to tell two keys apart, and too
little to help anyone guess one. Under 16 characters only the length is shown, since 4
characters would be much of the secret.

`mask_url_password` hides too much rather than too little. A password may hold a `#`, `/` or
`@` that should have been escaped, so everything from the first `:` after the `//` to the
last `@` is hidden. A port followed by an `@` later in the URL looks the same, and is hidden
too: `http://localhost:8080/@me` becomes `http://localhost:****@me`.

# Clean a text that may contain one

```python
logger.warning("Upstream said: %s", redact_secrets(message, [key]))
```

Use it on text you did not write, such as an error message from a service that repeats the
key it was sent. It removes the secrets you give it by their own value, whatever their
format, and then anything that looks like a Google, OpenAI or Anthropic key.

**A secret under 16 characters is not removed**, because replacing a short string could
mangle ordinary words. Nor is an OpenAI or Anthropic key that you did not give it, if it
directly follows a word ending in a vowel, as in `valuesk-...`: that looks like the `sk-` in
`risk-` or `task-`.

If your secrets are registered as private in :mod:`degel_python_utils.env`,
`the_app_env.redact(message)` does this without a list.
"""

import re
from collections.abc import Iterable
from typing import overload

# In the order the documentation shows them.
__all__ = [  # noqa: RUF022
    "mask_secret",
    "mask_url_password",
    "redact_secrets",
    "REDACTED",
    "KEY_PATTERNS",
    "SHOW",
    "SHORT",
]

SHOW = 2
"""Characters of a secret shown at each end."""

SHORT = 16
"""A secret shorter than this is masked to its length alone, and is not redacted by value:
replacing a few characters would mangle ordinary words."""

REDACTED = "[REDACTED]"
"""What replaces a secret that was removed."""

# Prefixes distinctive enough that the length floors make a false match on prose unlikely.
# Azure OpenAI keys are deliberately absent: prefix-less hex, indistinguishable from ids
# and hashes. Pass such a key to redact_secrets by value instead.
KEY_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"AIza[0-9A-Za-z_\-]{30,}"),  # Google, older format (39 characters)
    re.compile(r"AQ\.[0-9A-Za-z_\-.]{30,}"),  # Google AI Studio, current format (53)
    # OpenAI and Anthropic. Ordinary text holds sk- too, in task-<uuid> or a page address with
    # risk-management in it, so two things tell a key apart:
    # - It does not continue a word ending in a vowel and "sk", as nearly all English words
    #   in -sk do. Refusing any letter or digit before it would miss a key that follows %3D,
    #   an escaped newline or a color code.
    # - It has a digit or an upper-case letter, unlike sk-learn-tutorial-for-beginners. The
    #   search for one stops after 100 characters: unlimited, it would take minutes on a long
    #   text full of sk-.
    re.compile(
        r"(?<![A-Za-z][aeiouAEIOU])(?<!\b[aeiouAEIOU])"
        r"sk-(?=[a-z_\-]{0,100}[A-Z0-9])[A-Za-z0-9_\-]{20,}"
    ),
)
"""The shapes of known API keys, which :func:`redact_secrets` removes from any text."""


# Greedy up to the last @, and no URL parser: one ends the host at an unescaped #, ? or /, so
# it finds no password, or only part of one, in a URL whose password holds such a character.
_URL_PASSWORD = re.compile(r"(//[^:]*):.*@", re.DOTALL)


def mask_secret(value: str) -> str:
    """Return a secret as a log may show it: ``ab…yz (39 chars)``.

    Shorter than :data:`SHORT`, only the length: ``set (9 chars)``. Empty: ``(not set)``.
    """
    if not value:
        return "(not set)"
    if len(value) < SHORT:
        return f"set ({len(value)} chars)"
    return f"{value[:SHOW]}…{value[-SHOW:]} ({len(value)} chars)"


def mask_url_password(url: str) -> str:
    """Return ``https://user:pw@host/x`` as ``https://user:****@host/x``.

    Everything from the first ``:`` after the ``//`` to the last ``@`` is hidden, even if the
    URL is malformed. Text with no such part, such as a URL with no password, is returned
    unchanged.
    """
    return _URL_PASSWORD.sub(r"\1:****@", url, count=1)


@overload
def redact_secrets(text: str, secrets: Iterable[str] = ()) -> str: ...
@overload
def redact_secrets(text: None, secrets: Iterable[str] = ()) -> None: ...
def redact_secrets(text: str | None, secrets: Iterable[str] = ()) -> str | None:
    """Return *text* with secrets replaced by :data:`REDACTED`.

    Args:
        text: The text to clean. None is returned as is, so optional values can be
            passed straight through.
        secrets: Values to remove wherever they occur, such as the application's own
            keys. Those shorter than :data:`SHORT` are skipped.

    Returns:
        The text, with each of *secrets* removed, then anything matching
        :data:`KEY_PATTERNS`.
    """
    if text is None:
        return None
    # Longest first, so a secret that contains another is removed whole.
    for secret in sorted({s for s in secrets if len(s) >= SHORT}, key=len, reverse=True):
        text = text.replace(secret, REDACTED)
    for pattern in KEY_PATTERNS:
        text = pattern.sub(REDACTED, text)
    return text
