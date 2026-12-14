"""Describes a failed chat turn for the PO (ADR-081): one short French line, the detail, whether to retry.

The line is written by code from the error, the technical detail sits beside it, and `retryable` says whether
« Réessayer » makes sense. Pure: no I/O, no model.

`run_turn` records the result in the thread (an `error` entry, kept across a reload) and sends it live (the
`error` event). The line is read from the exception's type and, for a provider's error, from the provider's
own exception (`LLMUnavailable`'s cause: an HTTP status, a timeout, a refused connection); the provider is
named by its `ProviderConfig.label` (`LOCAL_LLM_LABEL`, « Mistral »), never by a name written here.

- a timeout (read or connect): « Le modèle n'a pas répondu à temps. »
- a 5xx, or no connection: « Mistral ne répond pas pour le moment (erreur 503 de son service). »; the
  self-hosted server: « Le serveur auto-hébergé (Mac mini) ne répond pas pour le moment. »
- the provider's rate limit or quota (`ProviderLimit`, a 429, rev 3): one calm line by kind, « Google AI
  Studio limite le nombre de demandes par minute… », « … a épuisé le quota du jour… », and `limit` beside
  it (`limits.limit_view`: who, the model, the kind, the wait, until when), which the chat's notice docked
  on the composer reads; `until` on the turn's clock (`now`), the one that stamps its messages;
- any other 4xx (a model not served): « Mistral a refusé la demande (erreur 404). »
- a call over its model's context window (`ContextOverflow`, ADR-061), refused before anything is sent:
  « La conversation est trop longue pour ce modèle (fenêtre de 8 192 jetons)… », or, when even a first
  question does not fit, « La fenêtre de ce modèle (8 192 jetons) est trop petite pour René… »; not
  retryable as is;
- anything else (our own refusal, a bug): « La réponse n'a pas pu être produite. »

A provider's failure is retryable (the PO may try again, or switch model); any other failure is not, and
its detail is its exception's type alone (its message may hold anything).

`cause` says whom the line blames, as the line does (ADR-096): `timeout`, `provider` (the service failed or
refused), or `internal` (our own refusal before anything was sent, a bug). The workbench records it, so a turn
the model's service never answered is « not answered », never a fail of the model."""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

import httpx

from app.assistant.memory.budget import ContextOverflow
from app.core.llm import LLMUnavailable, ProviderConfig, ProviderLimit, limit_view

TIMEOUT = "Le modèle n'a pas répondu à temps."
OTHER = "La réponse n'a pas pu être produite."
UNREACHABLE = "modèle injoignable"  # the detail's prefix for a provider's failure
# A call over its model's window (ADR-061): the conversation, or the model's window itself.
TOO_LONG = (
    "La conversation est trop longue pour ce modèle (fenêtre de {window} jetons), même réduite à "
    "l'essentiel. Ouvrez une nouvelle conversation, ou choisissez un modèle à plus grande fenêtre."
)
TOO_SMALL = (
    "La fenêtre de ce modèle ({window} jetons) est trop petite pour René, même pour une première question. "
    "Choisissez un modèle à plus grande fenêtre, ou chargez celui-ci avec un contexte plus long."
)
# A provider's limit (rev 3), by kind: calm, what happened; the notice on the composer says until when.
LIMITS = {
    "minute": "{who} limite le nombre de demandes par minute : la limite est atteinte pour l'instant.",
    "day": "{who} a épuisé le quota du jour pour ce modèle.",
    "unknown": "{who} limite les demandes pour le moment (erreur 429).",
    # the provider's capacity, not the PO's quota (a 503 « high demand »): never « René est cassé »
    "busy": "{who} est très sollicité en ce moment : ce n'est pas votre quota.",
}
CONTEXT = "fenêtre de contexte dépassée"  # the detail's prefix for a call over its window
MAX_DETAIL = 500  # the provider's string is already cut at 300 (`LLMClient`); this bounds any other

FailureCause = Literal["timeout", "provider", "internal"]


@dataclass(frozen=True)
class TurnFailure:
    """What the PO is told of a failed turn: the line, its detail, and whether a retry may help."""

    summary: str  # the PO's line, in French
    detail: str  # technical: the provider's error string, or the exception's type
    retryable: bool
    cause: FailureCause = "internal"  # whom the line blames: the model's time, its service, or our side
    # the provider's limit (`limits.limit_view`): {provider, label, model, kind, retry_after, until}, or None
    limit: dict[str, Any] | None = None


def describe_failure(
    error: BaseException, provider: ProviderConfig, now: datetime | None = None
) -> TurnFailure:
    """What the PO is told of a failed turn. `provider`: the one the turn ran on; `now`: the turn's clock, for
    a limit's `until` (none: the real time)."""
    if isinstance(error, ContextOverflow):
        return _overflow(error)
    if not isinstance(error, LLMUnavailable):
        return TurnFailure(summary=OTHER, detail=type(error).__name__, retryable=False)
    detail = f"{UNREACHABLE} : {error}"[:MAX_DETAIL]
    if isinstance(error, ProviderLimit):
        summary = LIMITS[error.kind].format(who=_who(provider))
        limit = limit_view(error, now)
        return TurnFailure(summary=summary, detail=detail, retryable=True, cause="provider", limit=limit)
    summary, cause = _summary(error, provider)
    return TurnFailure(summary=summary, detail=detail, retryable=True, cause=cause)


def _overflow(error: ContextOverflow) -> TurnFailure:
    """A call that does not fit its model's window (ADR-061): refused by code before anything was sent. Not
    retryable as is: a new conversation, or a model with a larger window, is what helps."""
    size = f"{error.window.size:,}".replace(",", "\u202f")  # French thousands: a narrow no-break space
    summary = (TOO_SMALL if error.fresh else TOO_LONG).format(window=size)
    return TurnFailure(summary=summary, detail=f"{CONTEXT} : {error}"[:MAX_DETAIL], retryable=False)


def _summary(error: LLMUnavailable, provider: ProviderConfig) -> tuple[str, FailureCause]:
    """The PO's line for a provider's failure and whom it blames: a timeout, the service down, a refusal, or
    anything else (ours)."""
    causes = list(_causes(error))
    if any(_timed_out(c) for c in causes):
        return TIMEOUT, "timeout"
    if not causes:  # no cause: our own code refused (no key, a model not allowed)
        return OTHER, "internal"
    status = next((s for s in map(_status, causes) if s is not None), None)
    who = _who(provider)
    if (status is not None and status >= 500) or (status is None and any(map(_unreachable, causes))):
        line = f"{who} ne répond pas pour le moment{f' (erreur {status} de son service)' if status else ''}."
        return line, "provider"
    if status is not None and status >= 400:
        return f"{who} a refusé la demande (erreur {status}).", "provider"
    return OTHER, "internal"


def _who(provider: ProviderConfig) -> str:
    """The provider as the line names it: its label; the self-hosted server says what it is."""
    if provider.cloud:
        return provider.label or "Le service du modèle"
    return f"Le serveur auto-hébergé ({provider.label})" if provider.label else "Le serveur auto-hébergé"


def _causes(error: BaseException) -> Iterator[BaseException]:
    """The exceptions under `error` (`raise … from`), the provider's own first; a few levels at most."""
    seen = error.__cause__
    for _ in range(5):
        if seen is None:
            return
        yield seen
        seen = seen.__cause__


def _timed_out(e: BaseException) -> bool:
    """Whether `e` is a timeout. The SDKs' own timeouts (`openai.APITimeoutError`) are matched by name, so
    no SDK is imported outside `llm.py`."""
    return isinstance(e, TimeoutError | httpx.TimeoutException) or "Timeout" in type(e).__name__


def _unreachable(e: BaseException) -> bool:
    """Whether `e` says the provider could not be reached (a refused or dropped connection)."""
    return isinstance(e, ConnectionError | httpx.TransportError) or "Connection" in type(e).__name__


def _status(e: BaseException) -> int | None:
    """The HTTP status a provider's exception carries (`openai.APIStatusError.status_code`, the
    `response` of `httpx.HTTPStatusError` and of the Mistral client's errors), or None."""
    code = getattr(e, "status_code", None)
    if not isinstance(code, int):
        try:
            code = getattr(getattr(e, "response", None), "status_code", None)
        except RuntimeError:  # an httpx error built without its response
            return None
    return code if isinstance(code, int) and 100 <= code < 600 else None
