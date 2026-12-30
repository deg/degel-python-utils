"""Keep secrets out of logs: mask one for display, or remove them from a text.

# Show which secret is in use

```python
mask_secret(key)          # AQ…xy (53 chars)
mask_url_password(url)    # postgresql://app:****@db.example.com/main
```

The first and last 2 characters and the length are enough to tell two keys apart, and too
little to help anyone guess one. Under 16 characters only the length is shown, since 4
characters would be much of the secret.

# Clean a text that may contain one

```python
logger.warning("Upstream said: %s", redact_secrets(message, [key]))
```

Use it on text you did not write, such as an error message from a service that repeats the
key it was sent. It removes the secrets you give it by their own value, whatever their
format, and then anything that looks like a Google, OpenAI or Anthropic key.

**A secret under 16 characters is not removed**, because replacing a short string could
mangle ordinary words.

If your secrets are registered as private in :mod:`degel_python_utils.env`,
`the_app_env.redact(message)` does this without a list.
"""

import re
from collections.abc import Iterable
from typing import overload
from urllib.parse import urlsplit, urlunsplit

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
    re.compile(r"sk-[A-Za-z0-9_\-]{20,}"),  # OpenAI and Anthropic
)
"""The shapes of known API keys, which :func:`redact_secrets` removes from any text."""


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

    A URL with no password, or one that does not parse, is returned unchanged.
    """
    try:
        parts = urlsplit(url)
        password = parts.password
    except ValueError:
        return url
    if password is None:
        return url
    host = parts.netloc.rpartition("@")[2]
    return urlunsplit(parts._replace(netloc=f"{parts.username or ''}:****@{host}"))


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
