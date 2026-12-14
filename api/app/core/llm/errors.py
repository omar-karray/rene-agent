"""The errors of the LLM layer: one base class, and what each failure means to its caller."""

from __future__ import annotations

from typing import Literal


class LLMError(Exception):
    """Base class of every error raised by this layer."""


class LLMUnavailable(LLMError):
    """The provider could not answer: not configured, network, timeout or HTTP error."""


# `busy`: the provider's own capacity (a 503 « high demand », a 529 « overloaded »), not the PO's quota
LimitKind = Literal["minute", "day", "unknown", "busy"]


class ProviderLimit(LLMUnavailable):
    """The provider refused the call on its rate limit or quota (an HTTP 429): per minute, per day, or a kind
    it did not name, or for want of capacity (`busy`, a 503 « high demand » or a 529 « overloaded »), and how
    long it asked to wait (seconds; None when it said nothing). A subclass, so every
    `except LLMUnavailable` keeps working unchanged (an analysis stops, a story route answers 503); the chat
    and the runs read the fields to tell the PO until when (`limits.limit_view`). `label`: where the provider
    runs, as the UIs name it (`ProviderConfig.label`), so a catch site needs no config to word it."""

    def __init__(
        self,
        message: str,
        *,
        provider: str,
        model: str,
        kind: LimitKind,
        retry_after: int | None,
        label: str = "",
    ) -> None:
        super().__init__(message)
        self.provider = provider
        self.model = model
        self.kind: LimitKind = kind
        self.retry_after = retry_after
        self.label = label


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
