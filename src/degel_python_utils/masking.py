"""Keep secrets out of logs: mask them for display, and redact them from free text.

Masking is for a value you know is secret, as in a startup banner: :func:`mask_secret`
shows its first and last 2 characters and its length. That is enough to tell two keys
apart (an AI Studio Gemini key of 53 characters starting ``AQ`` is not the ``AIza`` one
of 39), and too little to help anyone guess one. Under 16 characters only the length is
shown, since 4 characters would be much of the secret.

Redaction is for text that may contain a secret without saying so, such as an upstream
error message that echoes the key it was sent. :func:`redact_secrets` removes the
secrets it is given by their own value first, so a key in a format no pattern knows is
still removed, and then anything shaped like a known API key. The value-first rule
is there because Google's newer ``AQ.`` Gemini keys slipped past a pattern that knew
only ``AIza``.
"""

import re
from collections.abc import Iterable
from typing import overload
from urllib.parse import urlsplit, urlunsplit

SHOW = 2
"""Characters of a secret shown at each end."""

SHORT = 16
"""A secret shorter than this is masked to its length alone, and is not redacted by value:
replacing a few characters would mangle ordinary words."""

REDACTED = "[REDACTED]"

# Prefixes distinctive enough that the length floors make a false match on prose unlikely.
# Azure OpenAI keys are deliberately absent: prefix-less hex, indistinguishable from ids
# and hashes. Pass such a key to redact_secrets by value instead.
KEY_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"AIza[0-9A-Za-z_\-]{30,}"),  # Google, older format (39 characters)
    re.compile(r"AQ\.[0-9A-Za-z_\-.]{30,}"),  # Google AI Studio, current format (53)
    re.compile(r"sk-[A-Za-z0-9_\-]{20,}"),  # OpenAI and Anthropic
)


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
