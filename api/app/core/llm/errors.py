"""The errors of the LLM layer: one base class, and what each failure means to its caller."""

from __future__ import annotations


class LLMError(Exception):
    """Base class of every error raised by this layer."""


class LLMUnavailable(LLMError):
    """The provider could not answer: not configured, network, timeout or HTTP error."""


class LLMOutputError(LLMError):
    """The model answered, but not in the schema, even after the retry."""


class CloudRedactionRequired(LLMError):
    """A cloud provider was requested without a PII redactor (hard rule 12)."""


HIDDEN = "•••"


def scrubbed(text: str, secret: str) -> str:
    """`text` with every piece of `secret` hidden: the whole key, its first or last four characters and more
    (a provider's error quotes them: « Incorrect API key provided: sk-ab…wxyz »), and any eight of it. A key
    never reaches an error text, a log line or a page (ADR-121). A secret under 16 characters (a server's
    placeholder bearer) is hidden whole only."""
    if not secret or not text:
        return text
    if secret in text or len(secret) < 16:
        return text.replace(secret, HIDDEN)
    for size in range(len(secret) - 1, 3, -1):
        pieces = {secret[:size], secret[-size:]}
        if size >= 8:
            pieces |= {secret[i : i + size] for i in range(len(secret) - size + 1)}
        for piece in sorted(pieces, key=len, reverse=True):
            text = text.replace(piece, HIDDEN)
    return text
