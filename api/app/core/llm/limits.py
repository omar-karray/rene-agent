"""A provider's rate limit or quota, read from its HTTP 429 (rev 3), and what the PO is told of it. Pure: no
I/O, and no clock of its own (`limit_view` takes the caller's `now`).

`classify(exc)` reads the provider's exception and those under it (`__cause__`, `__context__`, a few levels):
- the status: a 429 is a limit, whatever else the body says or fails to say (`unknown`, no wait);
- the kind: `day` when a quota id or the message says per day (`…PerDay…`, « per day », « daily »), `minute`
  when it says per minute (`…PerMinute…`, « per minute »), else `unknown`. Day first: when both quotas are
  spent, waiting a minute does not help;
- the wait, in whole seconds rounded up: the `Retry-After` header, else Google's `RetryInfo.retryDelay`
  (`"17s"`), else a « retry in 17.3s » in the message; else None.
- `busy`: a 503 or a 529 whose body says the provider lacks capacity: Google's `"status": "UNAVAILABLE"` with
  « This model is currently experiencing high demand… » (recorded 2026-12-14, `error_503.json`), or
  « overloaded ». Its wait is the `Retry-After` header only. A 503 that says nothing of the kind (a
  self-hosted server with no model loaded, a bare 503) stays a plain `LLMUnavailable`: no notice.

The body read is the SDK's parsed one when it keeps it (`openai.APIStatusError.body`: Google answers a JSON
list or object), else the JSON in the exception's text (the Mistral client quotes the raw body), and the text
itself last, so a body no parser reads still gives its quota ids and its delay. Google's 429 on its
OpenAI-compatible endpoint is not recorded yet: the tests run on its documented shape (`tests/fixtures/
google_ai_studio/limit_*.json`), and any 429 stays a limit if that shape turns out otherwise.

`limit_view` is the dict the chat's `error` event, its thread entry and a run's stats (`stopped_limit`) carry:
`{provider, label, model, kind, retry_after, until}`, `until` an absolute ISO time. A provider's quota runs on
the real clock, never on `DEMO_NOW`: the caller passes the real time (the chat's `AssistantContext.clock`, the
one that stamps its messages), or none for `datetime.now(UTC)`. Google resets its daily quotas at midnight
Pacific time: a `day` limit lasts until the next one. A minute or unnamed limit with no wait given lasts a
minute (the window of a per-minute quota)."""

from __future__ import annotations

import json
import math
import re
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from app.core.llm.errors import LimitKind, ProviderLimit

LIMIT_STATUS = 429
BUSY_STATUSES = (503, 529)  # the service out of capacity: Google's UNAVAILABLE, an « overloaded » 529
RESET_ZONE = ZoneInfo("America/Los_Angeles")  # where Google's daily quotas reset, at midnight
DEFAULT_WAIT_S = 60  # a minute or unnamed limit that names no wait: one minute's window
# A route's 503 `detail` for a limit starts so (`model unreachable: …` for any other loss): the pages word it
LIMIT_DETAIL = "provider limit"
BUSY_DETAIL = "provider busy"  # … and so for a busy provider (`busy`): « très sollicité », not a quota


MAX_DEPTH = 5  # exceptions under the provider's one, at most

_DAY = re.compile(r"per[ _-]?day|daily", re.IGNORECASE)
_MINUTE = re.compile(r"per[ _-]?minute", re.IGNORECASE)
# `"retryDelay": "17s"` as JSON, or `'retryDelay': '17.3s'` as the OpenAI SDK's text quotes a parsed body
_DELAY = re.compile(r"""retryDelay['"]?\s*[:=]\s*['"]?(\d+(?:\.\d+)?)s""")
_RETRY_IN = re.compile(r"retry in (\d+(?:\.\d+)?)\s*s", re.IGNORECASE)
# The provider's capacity: Google's rpc status (upper case, never a bare « Service Unavailable »), its message
_BUSY = re.compile(r"\bUNAVAILABLE\b|(?i:high demand|overloaded)")


@dataclass(frozen=True)
class LimitInfo:
    """What a 429 said: its kind and the wait it asked for (whole seconds, None when it named none)."""

    kind: LimitKind
    retry_after: int | None


def classify(exc: BaseException) -> LimitInfo | None:
    """The limit `exc` (or an exception under it) reports, or None when no 429 is found."""
    chain = list(_chain(exc))
    limited = [e for e in chain if _status(e) == LIMIT_STATUS or _body_says_limit(e)]
    if not limited:
        return _busy(chain)
    texts = [t for e in limited for t in _texts(e)]
    words = " ".join(texts)
    kind: LimitKind = "day" if _DAY.search(words) else "minute" if _MINUTE.search(words) else "unknown"
    retry_after = next((s for s in map(_header_wait, limited) if s is not None), None)
    if retry_after is None:
        retry_after = _seconds(_DELAY, words)
    if retry_after is None:
        retry_after = _seconds(_RETRY_IN, words)
    return LimitInfo(kind=kind, retry_after=retry_after)


def _busy(chain: list[BaseException]) -> LimitInfo | None:
    """`busy` when a 503 or a 529 under `exc` says the provider lacks capacity; else None."""
    for e in chain:
        if _status(e) in BUSY_STATUSES and _BUSY.search(" ".join(_texts(e))):
            return LimitInfo(kind="busy", retry_after=_header_wait(e))
    return None


def limit_detail(limit: ProviderLimit) -> str:
    """The start of a route's 503 `detail` for `limit`: the pages word a busy provider apart from a quota."""
    return BUSY_DETAIL if limit.kind == "busy" else LIMIT_DETAIL


def limit_view(limit: ProviderLimit, now: datetime | None = None) -> dict[str, Any]:
    """The limit as the PO's surfaces read it: who, which model, which kind, the wait, until when (ISO)."""
    at = now if now is not None else datetime.now(UTC)
    return {
        "provider": limit.provider,
        "label": limit.label or limit.provider,
        "model": limit.model,
        "kind": limit.kind,
        "retry_after": limit.retry_after,
        "until": until(limit.kind, limit.retry_after, at).isoformat(timespec="seconds"),
    }


def limit_of(error: BaseException, now: datetime | None = None) -> dict[str, Any] | None:
    """`limit_view` of `error` when it is a provider's limit, else None: what a run that stopped keeps."""
    return limit_view(error, now) if isinstance(error, ProviderLimit) else None


def until(kind: LimitKind, retry_after: int | None, now: datetime) -> datetime:
    """When the provider answers again: the next midnight Pacific for a day's quota, else `now` and the wait
    (a minute when none was named). In UTC."""
    if kind == "day":
        local = now.astimezone(RESET_ZONE)
        midnight = datetime.combine(local.date() + timedelta(days=1), datetime.min.time(), RESET_ZONE)
        return midnight.astimezone(UTC)
    return (now + timedelta(seconds=retry_after if retry_after is not None else DEFAULT_WAIT_S)).astimezone(
        UTC
    )


def _chain(exc: BaseException) -> Iterator[BaseException]:
    """`exc`, then the exceptions under it, each once."""
    seen: set[int] = set()
    current: BaseException | None = exc
    for _ in range(MAX_DEPTH + 1):
        if current is None or id(current) in seen:
            return
        seen.add(id(current))
        yield current
        current = current.__cause__ or current.__context__


def _status(e: BaseException) -> int | None:
    """The HTTP status `e` carries (`openai.APIStatusError.status_code`, the `response` of
    `httpx.HTTPStatusError` and of the Mistral client's errors), or None."""
    code = getattr(e, "status_code", None)
    if not isinstance(code, int):
        code = getattr(_response(e), "status_code", None)
    return code if isinstance(code, int) else None


def _response(e: BaseException) -> Any:
    try:
        return getattr(e, "response", None)
    except RuntimeError:  # an httpx error built without its response
        return None


def _header_wait(e: BaseException) -> int | None:
    """The `Retry-After` header in seconds; None when absent or an HTTP date (not sent by these providers)."""
    headers = getattr(_response(e), "headers", None)
    if headers is None:
        return None
    try:
        value = headers.get("retry-after")
    except AttributeError:
        return None
    try:
        return max(0, math.ceil(float(value))) if value is not None else None
    except ValueError:
        return None


def provider_message(exc: BaseException) -> str | None:
    """The provider's own `error.message` from the body an SDK exception keeps (`body`), or None. Google's
    OpenAI-compatible endpoint wraps its error in a JSON list (`[{"error": {"code", "message", "status"}}]`,
    recorded 2026-12-14), which the OpenAI SDK keeps whole but leaves out of its text (« Error code: 400 »):
    the client adds it back to the failure's detail."""
    for e in _chain(exc):
        error = _body_error(getattr(e, "body", None))
        message = error.get("message") if error is not None else None
        if isinstance(message, str) and message.strip():
            return message.strip()
    return None


def _body_error(body: Any) -> dict[str, Any] | None:
    """The error object of a parsed body: `[{"error": {…}}]` (Google), `{"error": {…}}`, or the object itself
    (the OpenAI SDK keeps a mapping body unwrapped to its `error`)."""
    if isinstance(body, list):
        body = body[0] if body else None
    if not isinstance(body, dict):
        return None
    inner = body.get("error", body)
    return inner if isinstance(inner, dict) else None


def _body_says_limit(e: BaseException) -> bool:
    """The body says 429 / RESOURCE_EXHAUSTED though the exception carries no status (a wrapped error)."""
    error = _body_error(getattr(e, "body", None))
    return error is not None and (
        error.get("code") == LIMIT_STATUS or error.get("status") == "RESOURCE_EXHAUSTED"
    )


def _texts(e: BaseException) -> Iterator[str]:
    """Every string `e`'s body holds (quota ids, messages, delays), then its own text."""
    body = getattr(e, "body", None)
    if body is None:
        body = _json_in(str(e))
    if body is not None:
        yield from _strings(body)
    yield str(e)


def _json_in(text: str) -> Any:
    """The JSON document that ends `text` (« Error response 429 while fetching …: {…} »), or None."""
    starts = [i for i in (text.find("{"), text.find("[")) if i != -1]
    if not starts:
        return None
    try:
        return json.loads(text[min(starts) :])
    except ValueError:
        return None


def _strings(value: Any, depth: int = 0) -> Iterator[str]:
    """The strings in a parsed body, its keys' names beside their values (`retryDelay: 17s`)."""
    if depth > 8:
        return
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            if isinstance(item, str):
                yield f'"{key}": "{item}"'
            else:
                yield from _strings(item, depth + 1)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item, depth + 1)


def _seconds(pattern: re.Pattern[str], text: str) -> int | None:
    found = pattern.search(text)
    return math.ceil(float(found.group(1))) if found else None
