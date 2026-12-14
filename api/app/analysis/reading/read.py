"""The `read_feedback` step's model call (prompt `read_feedback` v7): one feedback → one `FeedbackReading`.

- One feedback per call: v3 measured one item per call as the best setting on the local model (journal T4.1),
  so v4 drops the indexed batch and its schema wrapper. The graph still loops by chunks (`CHUNK_SIZE` items
  read, embedded and saved per turn), so a crash loses one chunk at most.
- Instructions in the system message with the product's modules as labels, one line per module of the canon
  (`seed/world/product.yaml`), its key and its name, rendered by code once per run: the reading tags each need
  with a module and never judges what exists (v5, ADR-059: grounding does, against the documentation; with the
  catalogue's features in the prompt, run #276 read three documented Asana import limits as bugs). Customer
  text only in the user message, inside its `<retour_client>` block, defused, so it can neither close the
  block nor open another (hard rule 11). A comment's parent work item title comes before it in a `<ticket>`
  block, defused too.
- The answer is checked against the text the model saw (`check.problems`); a failed check spends the router's
  single retry with the problems fed back (hard rule 2). Invalid twice: the feedback stays unread, the next
  run reads it again. The provider becomes unreachable: the run stops at once and keeps what is read.
- Calls run one after another (the local server takes one request at a time). The provider is whatever the
  router has active (hard rule 3).
"""

import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage

from app.analysis.reading.check import problems
from app.analysis.reading.schema import FeedbackReading
from app.analysis.reading.select import UnreadFeedback
from app.core.llm import LLMOutputError, LLMRouter, LLMUnavailable, limit_of
from app.core.model_io import UNWATCHED, Watch, defuse
from app.core.prompts import load_prompt
from app.seed.world import Module

PROMPT = load_prompt("read_feedback")


@dataclass(frozen=True)
class ReadCall:
    """One model call, for the run log and the evals."""

    feedback_id: int
    ok: bool
    attempts: int  # 1 = valid at once, 2 = valid after the retry (or invalid twice when not ok)
    seconds: float
    check_failures: int = 0  # answers that passed the schema but failed the code check
    error: str = ""
    input_tokens: int | None = None
    output_tokens: int | None = None


@dataclass(frozen=True)
class ReadBatch:
    """What one pass of the model over some feedback gave: the answers by feedback id, as validated."""

    answers: dict[int, FeedbackReading] = field(default_factory=dict)
    failed: dict[int, str] = field(default_factory=dict)  # id → error after the retry: left unread
    calls: tuple[ReadCall, ...] = ()
    stopped: str | None = None  # the provider became unreachable: items not attempted stay unread
    stopped_limit: dict[str, Any] | None = (
        None  # the provider's limit when that is why (`limits.limit_view`, rev 3)
    )


def render_catalogue(modules: Sequence[Module]) -> str:
    """The modules a need may be tagged with: one line per module of the canon, its key and its name. Labels
    only: no status, no feature, no limit (what exists is grounding's question, against the documentation)."""
    lines = [f"- [{m.id}] {m.name}" for m in modules]
    if not lines:
        raise ValueError("the product catalogue has no module to describe")
    return "\n".join(lines)


def system_prompt(modules: Sequence[Module]) -> str:
    """The instructions sent with every call of a run: trusted context only, never customer text."""
    return PROMPT.render_system(modules=render_catalogue(modules))


def render_feedback(item: UnreadFeedback) -> str:
    """The feedback as delimited data, after its parent work item's title for a comment."""
    block = f'<retour_client canal="{item.channel}">\n{defuse(item.text)}\n</retour_client>'
    if item.parent_title:
        return f"<ticket>\n{defuse(item.parent_title)}\n</ticket>\n\n{block}"
    return block


def messages_for(system: str, item: UnreadFeedback) -> list[BaseMessage]:
    return [SystemMessage(system), HumanMessage(PROMPT.render_user(retours=render_feedback(item)))]


def checker(text: str) -> Callable[[FeedbackReading], FeedbackReading]:
    """The router's code check of one answer: grounded against the text the model saw (defused)."""

    def check(answer: FeedbackReading) -> FeedbackReading:
        if found := problems(answer, text):
            raise ValueError("La lecture doit être corrigée : " + " ; ".join(found) + ".")
        return answer

    return check


async def read_one(
    router: LLMRouter, system: str, item: UnreadFeedback
) -> tuple[ReadCall, FeedbackReading | None]:
    """One call, one retry on an invalid answer. `LLMUnavailable` propagates: the caller stops."""
    check, failures = checker(defuse(item.text)), 0

    def counted(answer: FeedbackReading) -> FeedbackReading:
        nonlocal failures
        try:
            return check(answer)
        except ValueError:
            failures += 1
            raise

    t0 = time.monotonic()
    try:
        result = await router.structured(FeedbackReading, messages_for(system, item), check=counted)
    except LLMOutputError as e:
        return ReadCall(item.id, False, 2, time.monotonic() - t0, failures, error=str(e)), None
    call = ReadCall(
        item.id,
        True,
        result.attempts,
        result.seconds,
        failures,
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
    )
    return call, result.value


async def read_items(
    router: LLMRouter,
    items: Sequence[UnreadFeedback],
    *,
    modules: Sequence[Module],
    on_call: Callable[[ReadCall], None] | None = None,
    watch: Watch[int, FeedbackReading] = UNWATCHED,
) -> ReadBatch:
    """Read every item with the active provider, one call at a time, against the canon's `modules`; `watch`
    is told each feedback by its id."""
    if len({i.id for i in items}) != len(items):
        raise ValueError("duplicate feedback ids")
    system = system_prompt(modules)
    answers: dict[int, FeedbackReading] = {}
    failed: dict[int, str] = {}
    calls: list[ReadCall] = []
    for item in items:
        watch.began(item.id)
        try:
            call, answer = await read_one(router, system, item)
        except LLMUnavailable as e:
            return ReadBatch(answers, failed, tuple(calls), stopped=str(e), stopped_limit=limit_of(e))
        calls.append(call)
        watch.ended(item.id, answer)
        if on_call is not None:
            on_call(call)
        if answer is None:
            failed[item.id] = call.error
        else:
            answers[item.id] = answer
    return ReadBatch(answers, failed, tuple(calls))
