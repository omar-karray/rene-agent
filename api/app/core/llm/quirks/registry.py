"""Every quirk (ADR-121) in one place: its name, its stage, its help line, the families that get it, its code.

A quirk is what a catalog model does that its protocol does not expect, undone in code. Each one acts at one
**stage** of a call, and the code at that stage asks this registry for the model's quirks of the stage,
never for a quirk by name:
- `stream`: the transport, on the raw text as it arrives, whole or in streamed pieces, before the provider's
  SDK reads it (`stream_stage`, used by the OpenAI-compatible adapter). Its code is a text filter.
- `answer`: the whole answer of a tool turn, as LangChain built it (`answer_stage`, used by
  `LLMClient.tool_turn`). Its code repairs that message, or leaves it as it was (None).
- `request`: the request itself, before it is sent (`request_omits`, used by the OpenAI-compatible adapter).
  Its « code » is the request parameters the provider refuses for that model, which the call leaves out.
- `exchange`: the transport both ways, on the JSON (`exchange_stage`, used by the OpenAI-compatible adapter):
  what a reply carries that the next request must give back, which LangChain does not keep. Its code reads
  each whole answer (`incoming`) and rewrites each request body (`outgoing`).

A stage applies the model's quirks in the registry's order, each on the previous one's output. The help line
is English: the console shows it beside the quirk's box (`GET /console/llm/quirks`). `Quirk` (`config.py`)
is the names as a type, for Pydantic and mypy; a test keeps it equal to the registry's names.

`known_quirks`: the quirks a model is given when it enters the catalog (the environment's import, « Add from
provider »), by its family and its provider's privacy class; the console edits them afterwards.
"""

from __future__ import annotations

from collections.abc import Callable, Collection
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

from langchain_core.messages import AIMessage

from app.core.llm.config import Privacy, Quirk
from app.core.llm.quirks.signatures import KeepThoughtSignature
from app.core.llm.quirks.thought import ThoughtFilter
from app.core.llm.quirks.tool_calls import recover_tool_calls

Stage = Literal["stream", "answer", "request", "exchange"]


class TextFilter(Protocol):
    """One answer's text, piece by piece: each `feed` returns what can be shown so far; `flush` the rest."""

    def feed(self, piece: str) -> str: ...

    def flush(self) -> str: ...


class Exchange(Protocol):
    """A model's requests and replies as JSON: `incoming` reads a whole chat answer, `outgoing` rewrites a
    chat request's body before it leaves (and returns it)."""

    def incoming(self, body: dict[str, Any]) -> None: ...

    def outgoing(self, body: dict[str, Any]) -> dict[str, Any]: ...


# A tool turn's answer and the tools bound in that request → the answer repaired, or None to leave it.
AnswerRepair = Callable[[AIMessage, Collection[str]], AIMessage | None]


@dataclass(frozen=True)
class Family:
    """The models a quirk is given when they enter the catalog: served ids with this start, on this kind of
    provider."""

    starts: str
    privacy: Privacy


@dataclass(frozen=True)
class StreamQuirk:
    """A quirk of the `stream` stage: `filter` makes one answer's text filter."""

    name: Quirk
    help: str
    filter: Callable[[], TextFilter]
    families: tuple[Family, ...] = ()
    stage: Literal["stream"] = field(default="stream", init=False)


@dataclass(frozen=True)
class AnswerQuirk:
    """A quirk of the `answer` stage: `repair` rewrites a tool turn's whole answer, or returns None."""

    name: Quirk
    help: str
    repair: AnswerRepair
    families: tuple[Family, ...] = ()
    stage: Literal["answer"] = field(default="answer", init=False)


@dataclass(frozen=True)
class RequestQuirk:
    """A quirk of the `request` stage: `omit`, the request parameters the provider refuses for this model."""

    name: Quirk
    help: str
    omit: tuple[str, ...]
    families: tuple[Family, ...] = ()
    stage: Literal["request"] = field(default="request", init=False)


@dataclass(frozen=True)
class ExchangeQuirk:
    """A quirk of the `exchange` stage: `exchange` makes its code for one call (its state lives elsewhere)."""

    name: Quirk
    help: str
    exchange: Callable[[], Exchange]
    families: tuple[Family, ...] = ()
    stage: Literal["exchange"] = field(default="exchange", init=False)


QuirkSpec = StreamQuirk | AnswerQuirk | RequestQuirk | ExchangeQuirk

# Gemma 4 as Google AI Studio serves it (`gemma-4-26b-a4b-it`), behind its OpenAI-compatible endpoint
GEMMA_ON_GOOGLE = Family("gemma-4-", "third_party")
# Gemini 3 there (`gemini-3.5-flash-lite`…), and Google's aliases that name its latest Gemini
GEMINI_3_ON_GOOGLE = tuple(
    Family(starts, "third_party")
    for starts in ("gemini-3", "gemini-flash-latest", "gemini-flash-lite-latest", "gemini-pro-latest")
)

REGISTRY: tuple[QuirkSpec, ...] = (
    StreamQuirk(
        "strip_thought",
        help="removes the <thought> block a model writes as plain text before its answer",
        filter=ThoughtFilter,
        families=(GEMMA_ON_GOOGLE,),
    ),
    AnswerQuirk(
        "recover_tool_calls",
        help="reads a tool call the model wrote as text (Gemma's syntax) as the call it is",
        repair=recover_tool_calls,
        families=(Family("google/gemma-4-", "self_hosted"),),  # Gemma 4 as LM Studio serves it
    ),
    RequestQuirk(
        "no_thinking_switch",
        help="leaves the thinking switch (reasoning_effort) out of every request: the provider refuses it "
        "for this model (Google AI Studio's Gemma answers 400 « Thinking budget is not supported », its "
        "Gemini 3 400 « invalid argument »: its reasoning cannot be turned off)",
        omit=("reasoning_effort",),
        families=(GEMMA_ON_GOOGLE, *GEMINI_3_ON_GOOGLE),
    ),
    ExchangeQuirk(
        "keep_thought_signature",
        help="gives each tool call back with the thought signature the model put on it (Gemini 3 on Google "
        "AI Studio answers 400 « Function call is missing a thought_signature » without it)",
        exchange=KeepThoughtSignature,
        families=GEMINI_3_ON_GOOGLE,
    ),
)


def known_quirks(served_id: str, privacy: Privacy) -> tuple[Quirk, ...]:
    """The quirks a model of this family is known to need on this kind of provider; () when none is known."""
    return tuple(
        q.name
        for q in REGISTRY
        if any(served_id.startswith(f.starts) and f.privacy == privacy for f in q.families)
    )


# ── the stages ──────────────────────────────────────────────────────────────────────────────────────


class _Chain:
    """The text filters of one answer, one after another: each reads what the previous one let through."""

    def __init__(self, filters: list[TextFilter]) -> None:
        self._filters = filters

    def feed(self, piece: str) -> str:
        for f in self._filters:
            piece = f.feed(piece)
        return piece

    def flush(self) -> str:
        rest = ""
        for f in self._filters:
            rest = (f.feed(rest) if rest else "") + f.flush()
        return rest


@dataclass(frozen=True)
class StreamStage:
    """A model's `stream` quirks, as the transport applies them."""

    quirks: tuple[StreamQuirk, ...]

    def filter(self) -> TextFilter:
        """A new filter for one answer (one per streamed choice): every quirk's, in order."""
        return _Chain([q.filter() for q in self.quirks])

    def text(self, whole: str) -> str:
        """A whole answer, filtered."""
        f = self.filter()
        return f.feed(whole) + f.flush()


@dataclass(frozen=True)
class AnswerStage:
    """A model's `answer` quirks, as the client applies them to a tool turn's answer."""

    quirks: tuple[AnswerQuirk, ...]

    def repair(self, message: AIMessage, bound: Collection[str]) -> AIMessage | None:
        """`message` after every quirk, in order; None when none of them changed it."""
        repaired: AIMessage | None = None
        for q in self.quirks:
            repaired = q.repair(repaired or message, bound) or repaired
        return repaired


def stream_stage(quirks: Collection[str]) -> StreamStage | None:
    """The `stream` stage of a model with these quirks; None when it has none there (nothing to wrap)."""
    found = tuple(q for q in REGISTRY if isinstance(q, StreamQuirk) and q.name in quirks)
    return StreamStage(found) if found else None


def request_omits(quirks: Collection[str]) -> frozenset[str]:
    """The request parameters a model with these quirks must not send (its `request` stage); none: empty."""
    found = [q for q in REGISTRY if isinstance(q, RequestQuirk) and q.name in quirks]
    return frozenset(p for q in found for p in q.omit)


@dataclass(frozen=True)
class ExchangeStage:
    """A model's `exchange` quirks, as the transport applies them to each chat request and whole answer."""

    quirks: tuple[ExchangeQuirk, ...]

    def incoming(self, body: dict[str, Any]) -> None:
        for q in self.quirks:
            q.exchange().incoming(body)

    def outgoing(self, body: dict[str, Any]) -> dict[str, Any]:
        for q in self.quirks:
            body = q.exchange().outgoing(body)
        return body


def exchange_stage(quirks: Collection[str]) -> ExchangeStage | None:
    """The `exchange` stage of a model with these quirks; None when it has none there (nothing to wrap)."""
    found = tuple(q for q in REGISTRY if isinstance(q, ExchangeQuirk) and q.name in quirks)
    return ExchangeStage(found) if found else None


def answer_stage(quirks: Collection[str]) -> AnswerStage | None:
    """The `answer` stage of a model with these quirks; None when it has none there."""
    found = tuple(q for q in REGISTRY if isinstance(q, AnswerQuirk) and q.name in quirks)
    return AnswerStage(found) if found else None
