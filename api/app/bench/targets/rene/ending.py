"""How one of René's turns ended, as the bench's row keeps it. Pure: the live turn (`turns.py`) and the
recording of a real thread (`recording.py`) read their turn the same way, so a recorded answer and a bench
answer are filled by one rule.

A turn's end is the chat's `done{reason}`, the `error` event's detail and whom it blames (`cause`), the
thread's entries (its checkpoint) and the turn's run row. `filled` reads that turn's own entries only (a
conversation's thread holds the earlier ones too): the answer and its typed refs, the tool chips as the PO saw
them, the tokens the answer reported, the run's time and model. A stop keeps the tools that ran; a failure
keeps its reason and whom it blames (ADR-096).
"""

from collections.abc import Iterable, Mapping
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.assistant.failure import FailureCause
from app.assistant.refs import ObjectRef
from app.bench.model import STOPPED
from app.bench.target import TurnResult
from app.db.models import BenchErrorKind, BenchStatus

TurnReason = Literal["answered", "stopped", "failed"]  # the chat's `done{reason}`
NO_ANSWER = "the turn ended without an answer"
TOOL_KEYS = ("name", "args", "summary", "ms", "error", "auto")  # a chip, as the PO saw it
# Whom a failed turn's `error` event blames (`failure.describe_failure`) → why the row has no answer
KIND_OF_CAUSE: Mapping[FailureCause, BenchErrorKind] = {
    "provider": BenchErrorKind.PROVIDER,
    "timeout": BenchErrorKind.TIMEOUT,
    "internal": BenchErrorKind.RENE,
}


def kind_of_cause(cause: object) -> BenchErrorKind:
    """A failed turn's `error` event `cause` as the row's kind; an event that names none (an older process),
    or one this version does not know, is René's: never blamed on the model."""
    return next((k for c, k in KIND_OF_CAUSE.items() if c == cause), BenchErrorKind.RENE)


class RunRecord(BaseModel):
    """The turn's `run` row: what ran, and the stats `run_turn` wrote when it closed."""

    provider: str | None
    model: str | None
    stats: dict[str, Any] = Field(default_factory=dict)


class TurnEnd(BaseModel):
    """How a turn ended, what its thread holds, and its run. `error_kind`: whom the `error` event blames, or
    the bench's own (it lost the turn's events); None: nothing said (René's, as `filled` reads it)."""

    reason: TurnReason
    error: str | None = None
    error_kind: BenchErrorKind | None = None
    entries: list[dict[str, Any]] = Field(default_factory=list)
    run: RunRecord | None = None


def _key(ref: Mapping[str, Any]) -> str:
    """An answer's ref (`{type, id}`) as its typed key: « REQ-34 », « wiki:123 »."""
    return str(ObjectRef(ref["type"], ref["id"]))


def next_turn(entries: Iterable[Mapping[str, Any]]) -> int:
    """The place the next turn of a thread takes, from the entries it holds: 1 in a fresh thread."""
    return max((int(e.get("turn", 0)) for e in entries), default=0) + 1


def filled(end: TurnEnd, turn: int) -> TurnResult:
    """The row of a finished turn (`turn`: its place in its thread). A stop is `stopped`; a failure the kind
    its end carries; a turn that ended with neither an answer nor a kind is René's."""
    entries = [e for e in end.entries if e.get("turn", 0) == turn]
    answer = next((e for e in reversed(entries) if e.get("kind") == "answer"), None)
    run = end.run or RunRecord(provider=None, model=None)
    seconds = run.stats.get("seconds")
    ran = TurnResult(
        status=BenchStatus.FAILED,
        provider=run.provider,
        model=run.model,
        tools=[{k: e[k] for k in TOOL_KEYS if k in e} for e in entries if e.get("kind") == "tool"],
        seconds=seconds if isinstance(seconds, int | float) else None,
    )
    if end.reason == "stopped":
        return ran.model_copy(
            update={"status": BenchStatus.STOPPED, "error": STOPPED, "error_kind": BenchErrorKind.STOPPED}
        )
    if end.reason == "failed" or answer is None:
        kind = (end.error_kind if end.reason == "failed" else None) or BenchErrorKind.RENE
        return ran.model_copy(update={"error": (end.error or NO_ANSWER)[:500], "error_kind": kind})
    usage = answer.get("usage") or {}
    return ran.model_copy(
        update={
            "status": BenchStatus.DONE,
            "answer": str(answer.get("text", "")),
            "refs": [_key(r) for r in answer.get("refs", [])],
            "input_tokens": usage.get("input_tokens"),
            "output_tokens": usage.get("output_tokens"),
            "seconds": ran.seconds if ran.seconds is not None else answer.get("seconds"),
        }
    )
