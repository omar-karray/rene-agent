"""`read_feedback` node of the `analyze` graph (ARCHITECTURE §4.2, T4.1): feedback items → `FeedbackInsight`
per id.

- One prompt file (`prompts/read_feedback.md`, versioned) and one schema path for every call: a call
  carries `batch_size` items as numbered `<retour_client>` blocks and answers an `InsightBatch`. With
  `batch_size=1` it is the same request with one block, so the batching decision is a measured setting, not
  two code paths (decision and numbers: `BATCH_SIZE` below, `evals/report.md`, journal T4.1).
- Code checks what a schema cannot (hard rule 2): one answer per block, and each `key_quote` found in its own
  text and replaced by the customer's verbatim span. A failed check spends the router's single retry, with
  the error fed back; after that the call's items stay unprocessed (`failed`) and the run goes on.
- Customer text is data (hard rule 11): it only ever appears inside its block, and a delimiter forged in the
  text is defused, so a customer can neither close the block nor open another.
- The instructions carry what Cadenza does today, one line per module of the canon
  (`seed/world/product.yaml`), rendered by code once per run: the model tells "how do I use X" (a question)
  from "I need X" (a request) against the catalogue, not from guesswork. The caller passes the modules, so
  the node reads no file.
- Calls run one after another: the local server takes one request at a time (`LLM_LOCAL_CONCURRENCY=1`),
  and a sequential loop keeps per-call latency honest (no time spent queued behind the gate).
- The provider is whatever the router has active (hard rule 3). If it becomes unreachable the run stops at
  once and keeps what is done (`stopped`): the remaining items are simply not processed yet.
"""

import re
import time
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from functools import cache

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, ConfigDict, Field, create_model

from app.core.llm import LLMOutputError, LLMRouter, LLMUnavailable
from app.core.prompts import load_prompt
from app.domain.insight import FeedbackInsight, ground_quote
from app.domain.vocabulary import Channel
from app.seed.world import Module

PROMPT = load_prompt("read_feedback")

# Items per call. 1, measured against 5 on the same stratified sample on the local model (journal T4.1):
# see the decision there and in evals/report.md. Kept a parameter so a faster provider can be re-measured.
BATCH_SIZE = 1

# Every block tag a prompt wraps untrusted text in: feedback (every graph), the need a story or a feature
# request is drafted from (T6.1, T4.4), the candidate and the computed facts of prioritize (T5.2), the backlog
# work items a request is matched against (T4.4: Plane text, written by anyone with access), the drafted story
# and the critic's fixes the stories graph reviews, revises and estimates (T6.2, T6.3: model text written from
# customer words), the documentation grounding judges needs against (ADR-059: a customer quote must not
# forge a wiki section), and the requests a theme is named from (ADR-069).
_DELIMITER = re.compile(
    r"<(/?)(retour_client|besoin|candidat|faits|ticket|story|critique|documentation|section|demande)",
    re.IGNORECASE,
)


class FeedbackItem(BaseModel):
    """What extraction needs from a `Feedback` row: its id (as text), channel and `raw_text`."""

    model_config = ConfigDict(frozen=True)

    id: str
    channel: Channel
    text: str


class IndexedInsight(BaseModel):
    index: int = Field(ge=1, description="Le numéro du retour, repris de l'attribut index de sa balise.")
    insight: FeedbackInsight


class InsightBatch(BaseModel):
    insights: list[IndexedInsight] = Field(
        min_length=1, description="Exactement une analyse par retour reçu, dans l'ordre des index."
    )


@cache
def batch_schema(size: int) -> type[InsightBatch]:
    """The answer schema of a call with `size` blocks: exactly `size` insights. The bound is in the JSON
    schema, so a grammar-constrained server cannot stop after the first block (measured: with only a lower
    bound, the local model answered one block of five in most calls)."""
    return create_model(
        f"InsightBatch{size}",
        __base__=InsightBatch,
        insights=(
            list[IndexedInsight],
            Field(
                min_length=size,
                max_length=size,
                description=f"Exactement {size} analyse(s), une par retour reçu, dans l'ordre des index.",
            ),
        ),
    )


@dataclass(frozen=True)
class CallReport:
    """One model call, for the run log, progress events and the evals."""

    ids: tuple[str, ...]
    ok: bool
    attempts: int  # 1 = valid at once, 2 = valid after the retry (or invalid twice when not ok), 0 = replay
    seconds: float
    check_failures: int = 0  # answers that passed the schema but failed the code check (quote, indices)
    error: str = ""
    input_tokens: int | None = None
    output_tokens: int | None = None


@dataclass(frozen=True)
class Extraction:
    insights: dict[str, FeedbackInsight] = field(default_factory=dict)
    failed: dict[str, str] = field(default_factory=dict)  # id → error, after the retry: left unprocessed
    calls: tuple[CallReport, ...] = ()
    stopped: str | None = None  # the provider became unreachable: items not attempted are not processed

    def raise_if_stopped(self) -> None:
        if self.stopped is not None:
            raise LLMUnavailable(self.stopped)


def defuse(text: str) -> str:
    """A delimiter written in untrusted text has its `<` swapped for U+2039 (single angle quotation
    mark): it reads the same to the model but cannot close the block or open another. Shared by every prompt
    that delimits customer text (extraction, theme naming, story drafting)."""
    return _DELIMITER.sub("\u2039\\1\\2", text)


def render_blocks(items: Sequence[FeedbackItem]) -> str:
    return "\n\n".join(
        f'<retour_client index="{n}" canal="{item.channel}">\n{defuse(item.text)}\n</retour_client>'
        for n, item in enumerate(items, start=1)
    )


def render_modules(modules: Sequence[Module]) -> str:
    """What Cadenza does today: one line per module, its name then its features, as the canon words them.
    A module the canon marks `absent` is left out (it is not something Cadenza does), and so are the known
    limits: the list answers "does this exist?", the backlog answers "what is missing?"."""
    lines = [f"- {m.name} : {', '.join(m.features)}." for m in modules if m.status != "absent"]
    if not lines:
        raise ValueError("the product catalogue has no module to describe")
    return "\n".join(lines)


def system_prompt(modules: Sequence[Module]) -> str:
    """The instructions sent with every call of a run: trusted context only, never customer text."""
    return PROMPT.render_system(modules=render_modules(modules))


def messages_for(system: str, items: Sequence[FeedbackItem]) -> list[BaseMessage]:
    """Instructions in the system message, customer text only in the user message, inside its blocks."""
    return [SystemMessage(system), HumanMessage(PROMPT.render_user(retours=render_blocks(items)))]


def assemble(answer: InsightBatch, texts: Sequence[str]) -> InsightBatch:
    """The code check of one answer: one insight per block, each quote grounded in its own block's text
    (as the model saw it). Returns the insights in block order; `ValueError` lists every problem, in French,
    for the retry."""
    by_index: dict[int, IndexedInsight] = {}
    errors: list[str] = []
    for entry in answer.insights:
        if entry.index in by_index:
            errors.append(f"index {entry.index} en double")
        by_index[entry.index] = entry
    expected = range(1, len(texts) + 1)
    errors += [f"index {i} manquant" for i in expected if i not in by_index]
    errors += [f"index {i} inconnu" for i in sorted(by_index) if i not in expected]
    grounded: list[IndexedInsight] = []
    for i in expected:
        if i not in by_index:
            continue
        try:
            grounded.append(IndexedInsight(index=i, insight=ground_quote(by_index[i].insight, texts[i - 1])))
        except ValueError as e:
            errors.append(f"retour {i} : {e}")
    if errors:
        raise ValueError(
            f"Il faut exactement une analyse par retour, index 1 à {len(texts)}. " + " ; ".join(errors)
        )
    return InsightBatch(insights=grounded)


async def _call(
    router: LLMRouter, system: str, chunk: Sequence[FeedbackItem]
) -> tuple[CallReport, InsightBatch | None]:
    texts = [defuse(item.text) for item in chunk]
    ids = tuple(item.id for item in chunk)
    check_failures = 0

    def check(answer: InsightBatch) -> InsightBatch:
        nonlocal check_failures
        try:
            return assemble(answer, texts)
        except ValueError:
            check_failures += 1
            raise

    t0 = time.monotonic()
    try:
        result = await router.structured(batch_schema(len(chunk)), messages_for(system, chunk), check=check)
    except LLMOutputError as e:
        report = CallReport(ids, False, 2, time.monotonic() - t0, check_failures, error=str(e))
        return report, None
    report = CallReport(
        ids,
        True,
        result.attempts,
        result.seconds,
        check_failures,
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
    )
    return report, result.value


async def extract_insights(
    router: LLMRouter,
    items: Sequence[FeedbackItem],
    *,
    modules: Sequence[Module],
    batch_size: int = BATCH_SIZE,
    on_call: Callable[[CallReport], None] | None = None,
) -> Extraction:
    """Read every item with the active provider, `batch_size` items per call, one call at a time, against the
    product's `modules` (the canon's catalogue: `load_world(...).modules`)."""
    if duplicates := sorted(id_ for id_, n in Counter(i.id for i in items).items() if n > 1):
        raise ValueError(f"duplicate feedback ids: {duplicates}")
    if batch_size < 1:
        raise ValueError("batch_size must be at least 1")
    system = system_prompt(modules)
    insights: dict[str, FeedbackInsight] = {}
    failed: dict[str, str] = {}
    calls: list[CallReport] = []
    stopped: str | None = None
    for start in range(0, len(items), batch_size):
        chunk = items[start : start + batch_size]
        try:
            report, answer = await _call(router, system, chunk)
        except LLMUnavailable as e:
            stopped = str(e)
            break
        calls.append(report)
        if on_call is not None:
            on_call(report)
        if answer is None:
            failed.update(dict.fromkeys(report.ids, report.error))
        else:
            insights.update({chunk[e.index - 1].id: e.insight for e in answer.insights})
    return Extraction(insights=insights, failed=failed, calls=tuple(calls), stopped=stopped)
