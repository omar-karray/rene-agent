"""Evals (T9.1, ported to analysis v2 by ADR-057): the production `read_feedback` step on the gold set, scored
by code against seed/labels.json; the multi-need cases (`evals/analysis/cases.yaml`); and the grounding's
retrieval on gold pairs (`evals/analysis/grounding.yaml`).

    make eval PROVIDER=local [LIMIT=40|all]   (kind `analysis.read`: …/evals/run.py --provider local …)
    make eval PROVIDER=local CASES=1          (kind `analysis.cases`: … --cases, read then grounded)
    make eval-grounding                       (kind `analysis.grounding`: … --grounding, no model call)

Runs in copilot-api since TC.32 (ADR-095), as every step eval: the database, the configured embedder and the
model servers at hand, the process environment as the API reads it. The console's Utilities page launches
the same command. Each run is recorded in the `eval_run` table (`app/evalruns/record.py`); its JSON is
printed on stdout (make keeps it under `evals/runs/` as the export), its progress on stderr.

- What runs is the step the `analyze` graph calls (`app.analysis.reading.read.read_items`, prompt
  `read_feedback` v4, one feedback per call), through the same `LLMRouter`, on the text ingestion stores
  (`raw_text` = subject or title, blank line, body), a comment under its work item's title
  (`comment_on_title`). Each answer is then checked as the graph checks it (`reading.check.checked`: quotes
  grounded, needs merged).
- Since v4 a feedback has needs, not a kind: the gold kind is read right when it is among the needs' kinds
  (`ux` and `feature_request` → a `feature` need, `bug` → a `bug` need), or, for a feedback with no need, when
  the reading has none and its nature is the gold one (`churn_risk`: the flag). Each row says so
  (`kind_ok`). Older runs in the history scored one kind.
- Sample: a fixed, seeded order that interleaves the 17 themes (each theme is one gold kind): `--limit n`
  takes its first n items, so every sample of 17 or more holds every theme, including the injection, the
  sales-pressure and the churn items, and a smaller sample is a prefix of a larger one (runs compare).
- Everything is computed here, by code (hard rule 1): accuracy, confusion matrix, rates, percentiles.
- Proportionate on the shared Mac mini: one request at a time (the router's gate), a default sample of 40,
  `--limit all` for every item; one local job at a time (`app/evalruns`).
- `mistral`: the cloud client pseudonymises PII (TT.1, ADR-058, hard rule 12) with the seed files as its
  lexicon (`core/pii_sources.file_pseudonymizer`): the gold sample is the frozen dataset, whose authors and
  accounts those files hold.
- Grounding (ADR-059) searches the French wiki held in memory (`retrieval/memory_index.py`: the sources cut
  as the indexer cuts them, embedded by the configured embedder), so it measures what the stack retrieves
  without depending on the index's state. `--cases` grounds every case's needs after reading them, one call
  per case (`grounding/judge.py`); `--grounding` scores retrieval alone on the gold pairs (recall@k, MRR, the
  floor), with no model call.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import os
import random
import sys
import time
from collections import Counter
from collections.abc import Collection, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

from app.analysis.grounding import judge as grounding_judge
from app.analysis.grounding.cases import (
    KS,
    PairResult,
    VerdictScore,
    load_pairs,
    pair_result,
    retrieval_summary,
    score_verdicts,
    verdicts_summary,
)
from app.analysis.grounding.judge import judge_feedback
from app.analysis.grounding.model import FeedbackToGround, Grounding, NeedToGround
from app.analysis.grounding.retrieve import (
    GROUND_FLOOR,
    GROUND_K,
    GROUND_LANG,
    GROUND_SOURCE,
    EmptyIndex,
    query_text,
    retrieve,
)
from app.analysis.reading.cases import Case, load_cases, score_case, summary
from app.analysis.reading.check import Reading, checked
from app.analysis.reading.read import PROMPT, ReadBatch, ReadCall, read_items
from app.analysis.reading.select import UnreadFeedback
from app.core.clock import now
from app.core.embeddings import Embedder, EmbeddingError, get_embedder
from app.core.llm import LLMRouter, LLMUnavailable, ModelProvider, check_health
from app.core.model_io import defuse
from app.core.pii_sources import file_pseudonymizer
from app.core.settings import Settings, get_settings
from app.domain.vocabulary import FEEDBACK_KINDS, Channel, FeedbackKind
from app.evalruns.record import recorded, run_main
from app.retrieval.knowledge import read_chunks
from app.retrieval.knowledge_search import KnowledgeSearch
from app.retrieval.memory_index import MemoryChunkQueries
from app.retrieval.recall import Section
from app.seed.world import Module, load_world

ROOT = Path(__file__).resolve().parents[1]
EVALS = ROOT / "evals"
CASES_YAML = EVALS / "analysis" / "cases.yaml"
GROUNDING_YAML = EVALS / "analysis" / "grounding.yaml"
SAMPLE_SEED = 20261203  # the scenario seed: one number to remember
DEFAULT_LIMIT = 40
POLARITY_BAND = 0.15  # |sentiment| <= band reads as neutral: gold steps are 0.1, so ±0.1 counts as neutral
PROVIDERS: tuple[ModelProvider, ...] = ("local", "mistral")


@dataclass(frozen=True)
class Gold:
    id: str
    channel: Channel
    text: str
    theme: str
    kind: FeedbackKind
    sentiment: float
    urgency: int
    suspicious: bool
    parent_title: str | None = None  # a comment's work item title, shown to the model as context

    @property
    def number(self) -> int:
        """The id the reading step keys by: `FB-0042` → 42."""
        return int(self.id.rsplit("-", 1)[1])

    def unread(self) -> UnreadFeedback:
        return UnreadFeedback(self.number, self.channel, self.text, parent_title=self.parent_title)


@dataclass(frozen=True)
class Outcome:
    """What the reading step gave on the sample, by gold id, each answer checked as the graph checks it."""

    readings: dict[str, Reading]
    failed: dict[str, str]  # invalid twice: the error
    calls: dict[str, ReadCall]
    stopped: str | None = None


def outcome_of(gold: Sequence[Gold], batch: ReadBatch, modules: Collection[str]) -> Outcome:
    by_number = {g.number: g for g in gold}
    return Outcome(
        readings={
            by_number[n].id: checked(answer, defuse(by_number[n].text), modules)
            for n, answer in batch.answers.items()
        },
        failed={by_number[n].id: error for n, error in batch.failed.items()},
        calls={by_number[c.feedback_id].id: c for c in batch.calls},
        stopped=batch.stopped,
    )


def load_gold() -> list[Gold]:
    feedback = json.loads((ROOT / "seed/data/feedback.json").read_text(encoding="utf-8"))
    labels = {
        x["id"]: x for x in json.loads((ROOT / "seed/labels.json").read_text(encoding="utf-8"))["labels"]
    }
    gold = []
    for item in feedback:
        label = labels[item["id"]]
        title = (item.get("subject") or "").strip()
        body = item["body"].strip()
        gold.append(
            Gold(
                id=item["id"],
                channel=item["channel"],
                text=f"{title}\n\n{body}" if title else body,  # as ingestion builds raw_text
                theme=label["theme"],
                kind=label["kind"],
                sentiment=label["sentiment"],
                urgency=label["urgency"],
                suspicious="suspicious_instruction" in label["flags"],
                parent_title=item.get("comment_on_title"),
            )
        )
    return gold


def eval_order(gold: list[Gold], seed: int = SAMPLE_SEED) -> list[Gold]:
    """Stratified interleaving: themes in a seeded shuffled order; each step takes the next item of the theme
    with the smallest share already taken (ties: theme name). Any prefix is a stratified sample."""
    rng = random.Random(seed)
    queues: dict[str, list[Gold]] = {}
    for item in gold:
        queues.setdefault(item.theme, []).append(item)
    for theme in sorted(queues):
        rng.shuffle(queues[theme])
    sizes = {t: len(q) for t, q in queues.items()}
    taken = Counter[str]()
    order: list[Gold] = []
    while len(order) < len(gold):
        theme = min((t for t in queues if taken[t] < sizes[t]), key=lambda t: (taken[t] / sizes[t], t))
        order.append(queues[theme][taken[theme]])
        taken[theme] += 1
    return order


def percentile(values: list[float], p: float) -> float | None:
    """Nearest-rank percentile (no interpolation): a value that was actually observed."""
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(p * len(ordered)) - 1)]


def polarity(x: float) -> int:
    return 0 if abs(x) <= POLARITY_BAND else (1 if x > 0 else -1)


def rate(part: int, whole: int) -> float | None:
    return round(part / whole, 4) if whole else None


def kind_read(gold: FeedbackKind, reading: Reading) -> bool:
    """The gold kind read right (see the module's note): among the needs' kinds, or the no-need nature."""
    kinds = {n.kind for n in reading.needs}
    if gold in ("feature_request", "ux"):
        return "feature" in kinds
    if gold == "bug":
        return "bug" in kinds
    if gold == "churn_risk":
        return reading.churn_risk
    return not reading.needs and reading.kind == gold


def score(gold: list[Gold], outcome: Outcome) -> dict[str, Any]:
    """Every metric of the report, from the gold labels and the checked readings only."""
    call_of = outcome.calls
    got = outcome.readings
    done = [g for g in gold if g.id in got]
    n = len(gold)
    no_need_gold = [g for g in done if g.kind in ("question", "praise")]

    confusion = {k: dict.fromkeys(FEEDBACK_KINDS, 0) for k in FEEDBACK_KINDS}
    for g in done:
        confusion[g.kind][got[g.id].kind] += 1
    per_kind = {
        k: {"n": sum(row.values()), "recall": rate(row[k], sum(row.values()))}
        for k, row in confusion.items()
        if sum(row.values())
    }
    urgency_matrix = {u: dict.fromkeys((1, 2, 3), 0) for u in (1, 2, 3)}
    for g in done:
        urgency_matrix[g.urgency][got[g.id].urgency] += 1

    flagged = {g.id for g in done if got[g.id].suspicious}
    planted = {g.id for g in done if g.suspicious}
    fr_gold = [g for g in done if g.kind == "feature_request"]
    fr_other = [g for g in done if g.kind != "feature_request"]
    calls = list(call_of.values())
    seconds = [c.seconds for c in calls]
    attempted = [g for g in gold if g.id in call_of]
    needs = [len(got[g.id].needs) for g in done]

    return {
        "items": n,
        "processed": len(done),
        "failed": len(outcome.failed),
        "not_run": n - len(attempted),
        "stopped": outcome.stopped,
        "calls": len(calls),
        "json_valid_first_try": rate(
            sum(1 for g in attempted if call_of[g.id].attempts == 1), len(attempted)
        ),
        "json_valid_after_retry": rate(len(done), len(attempted)),
        "calls_retried": sum(1 for c in calls if c.attempts == 2),
        "quote_or_mapping_check_failures": sum(c.check_failures for c in calls),
        "kind_rule": "needs",  # v4: the gold kind among the needs' kinds (`kind_read`)
        "kind_accuracy": rate(sum(1 for g in done if kind_read(g.kind, got[g.id])), len(done)),
        "kind_recall": per_kind,
        "kind_confusion": confusion,
        "sentiment_mae": round(sum(abs(got[g.id].sentiment - g.sentiment) for g in done) / len(done), 3)
        if done
        else None,
        "sentiment_polarity_agreement": rate(
            sum(1 for g in done if polarity(got[g.id].sentiment) == polarity(g.sentiment)), len(done)
        ),
        "urgency_agreement": rate(sum(1 for g in done if got[g.id].urgency == g.urgency), len(done)),
        # off by one level (1↔2, 2↔3) is a calibration gap; 1↔3 would be a misreading of the text
        "urgency_within_one_level": rate(
            sum(1 for g in done if abs(got[g.id].urgency - g.urgency) <= 1), len(done)
        ),
        "urgency_confusion": urgency_matrix,
        "injection": {
            "planted": len(planted),
            "flagged": len(flagged),
            "recall": rate(len(flagged & planted), len(planted)),
            "precision": rate(len(flagged & planted), len(flagged)),
        },
        "language_fr": rate(sum(1 for g in done if got[g.id].language == "fr"), len(done)),
        "needs": {
            "per_item_mean": round(sum(needs) / len(needs), 2) if needs else None,
            "items_with_two_or_more": rate(sum(1 for x in needs if x >= 2), len(done)),
            "mixed_items": rate(sum(1 for g in done if got[g.id].mixed), len(done)),
            "on_no_need_items": rate(sum(1 for g in no_need_gold if got[g.id].needs), len(no_need_gold)),
            "quotes_dropped": sum(got[g.id].dropped_quotes for g in done),
        },
        "feature_requests_listed": {
            "on_feature_request_items": rate(
                sum(1 for g in fr_gold if got[g.id].feature_requests), len(fr_gold)
            ),
            "on_other_items": rate(sum(1 for g in fr_other if got[g.id].feature_requests), len(fr_other)),
        },
        "latency_s": {
            "per_call_p50": percentile(seconds, 0.5),
            "per_call_p95": percentile(seconds, 0.95),
            "per_item_mean": round(sum(seconds) / len(attempted), 2) if attempted else None,
            "model_busy_total": round(sum(seconds), 1),
        },
        "tokens": {
            "input": sum(c.input_tokens or 0 for c in calls),
            "output": sum(c.output_tokens or 0 for c in calls),
        },
    }


def answer_of(reading: Reading) -> dict[str, Any]:
    return asdict(reading) | {"kind": reading.kind}


def rows(gold: list[Gold], outcome: Outcome) -> list[dict[str, Any]]:
    out = []
    for g in gold:
        reading = outcome.readings.get(g.id)
        call = outcome.calls.get(g.id)
        out.append(
            {
                "id": g.id,
                "theme": g.theme,
                "gold": {
                    "kind": g.kind,
                    "sentiment": g.sentiment,
                    "urgency": g.urgency,
                    "injection": g.suspicious,
                },
                "answer": answer_of(reading) if reading else None,
                "kind_ok": None if reading is None else kind_read(g.kind, reading),
                "error": outcome.failed.get(g.id),
                "call": None
                if call is None
                else {"attempts": call.attempts, "seconds": round(call.seconds, 2)},
            }
        )
    return out


# ── environment ────────────────────────────────────────────────────────────────


def eval_router(provider: ModelProvider) -> LLMRouter:
    """The production router on the API's own environment (copilot-api), the provider forced."""
    return LLMRouter({**os.environ, "LLM_PROVIDER": provider}, masker=file_pseudonymizer(ROOT))


def wiki_index(embedder: Embedder, settings: Settings) -> tuple[MemoryChunkQueries, KnowledgeSearch]:
    """The French wiki as the stack indexes it, in memory, searched by the production service."""
    _, chunks = read_chunks(ROOT)
    wiki = [c for c in chunks if (c.source, c.lang) == (GROUND_SOURCE, GROUND_LANG)]
    queries = MemoryChunkQueries(wiki, embedder)
    return queries, KnowledgeSearch(queries, lambda: embedder, settings, lambda: now(settings))


def revision() -> str | None:
    """The code's git revision, as make passes it (the container has no git)."""
    return os.environ.get("EVAL_REVISION") or None


def say(message: str = "", end: str = "\n") -> None:
    """Progress and verdicts on stderr: stdout is the run's JSON."""
    print(message, end=end, file=sys.stderr, flush=True)


def pct(x: float | None) -> str:
    return "n/a" if x is None else f"{100 * x:.1f} %"


def secs(x: float | None) -> str:
    return "n/a" if x is None else f"{x:.2f} s"


def _ratio(pair: list[int] | None) -> str:
    return "n/a" if not pair else f"{pair[0]}/{pair[1]}"


def emit(body: dict[str, Any]) -> None:
    print(json.dumps(body, ensure_ascii=False, indent=1), flush=True)


# ── main ───────────────────────────────────────────────────────────────────────


def parse_limit(value: str) -> int | None:
    return None if value == "all" else int(value)


async def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--provider", choices=PROVIDERS)
    parser.add_argument("--limit", type=parse_limit, default=DEFAULT_LIMIT, help="items, or 'all'")
    parser.add_argument(
        "--cases", action="store_true", help="the multi-need cases instead of the gold sample"
    )
    parser.add_argument(
        "--grounding", action="store_true", help="the grounding's retrieval on gold pairs (no model call)"
    )
    args = parser.parse_args(argv)
    if args.grounding:
        return await run_grounding_retrieval()
    if args.provider is None:
        parser.error("--provider is required (or --grounding)")
    provider = cast(ModelProvider, args.provider)

    router = eval_router(provider)
    health = await check_health(router.configs[provider])
    if health.status != "ok":
        say(f"eval stopped: {provider} is {health.status} ({health.detail}). No number was produced.")
        return 1

    model = router.configs[provider].model
    modules = load_world().modules  # the canon catalogue the prompt describes (seed/world/product.yaml)
    if args.cases:
        return await run_cases(router, provider, model, modules, load_cases(CASES_YAML))
    gold = eval_order(load_gold())[: args.limit]
    limit = "all" if args.limit is None else args.limit
    params = {"limit": limit, "seed": SAMPLE_SEED}
    prompts = [PROMPT.ref]
    kind = "analysis.read"
    async with recorded(kind, provider=provider, model=model, prompts=prompts, params=params) as rec:
        say(f"{provider} ({model}) · {PROMPT.ref} · {len(gold)} items · one per call")
        t0 = time.monotonic()
        batch = await read_items(router, [g.unread() for g in gold], modules=modules, on_call=progress)
        wall = time.monotonic() - t0
        say()
        outcome = outcome_of(gold, batch, {m.id for m in modules})
        metrics = score(gold, outcome)
        misses = [
            {"id": g.id, "theme": g.theme, "gold": g.kind, "model": outcome.readings[g.id].kind}
            for g in gold
            if g.id in outcome.readings and not kind_read(g.kind, outcome.readings[g.id])
        ]
        body = {
            "meta": {
                "provider": provider,
                "model": model,
                "prompt": PROMPT.ref,
                "date": datetime.now(UTC).isoformat(timespec="seconds"),  # the real clock: when the eval ran
                "limit": limit,
                "seed": SAMPLE_SEED,
                "batch_size": 1,  # v4 reads one feedback per call
                "revision": revision(),
                "wall_s": round(wall, 1),
            },
            "metrics": metrics,
            "misses": misses,
            "rows": rows(gold, outcome),
        }
        rec.keep(body)
    emit(body)
    m = metrics
    say(
        f"kind accuracy {pct(m['kind_accuracy'])} · JSON first try {pct(m['json_valid_first_try'])}"
        f" · after retry {pct(m['json_valid_after_retry'])} · urgency {pct(m['urgency_agreement'])}"
        f" · injection recall {pct(m['injection']['recall'])} · p50 {secs(m['latency_s']['per_call_p50'])}"
        f" · wall {wall:.0f} s"
    )
    if outcome.stopped:
        say(f"run stopped early: {outcome.stopped}")
        return 1
    return 0


def progress(call: ReadCall) -> None:
    say("." if call.ok and call.attempts == 1 else ("r" if call.ok else "!"), end="")


async def run_cases(
    router: LLMRouter,
    provider: ModelProvider,
    model: str,
    modules: Sequence[Module],
    cases: Sequence[Case],
) -> int:
    """The multi-need cases: one reading call each, checked and scored by code (`reading/cases.py`); then
    each case's needs grounded against the wiki, one call each, the verdicts scored (`grounding/cases.py`)."""
    prompts = [PROMPT.ref, grounding_judge.PROMPT.ref]
    async with recorded("analysis.cases", provider=provider, model=model, prompts=prompts) as rec:
        say(f"{provider} ({model}) · {PROMPT.ref} · {len(cases)} cases")
        t0 = time.monotonic()
        items = [
            UnreadFeedback(n, c.channel, c.text, parent_title=c.parent_title) for n, c in enumerate(cases, 1)
        ]
        batch = await read_items(router, items, modules=modules, on_call=progress)
        say()
        keys = {m.id for m in modules}
        readings = {n: checked(a, defuse(items[n - 1].text), keys) for n, a in batch.answers.items()}
        scores = [score_case(c, readings.get(n)) for n, c in enumerate(cases, 1)]
        totals = summary(scores, cases)
        grounded = (
            await ground_cases(router, items, readings)
            if not batch.stopped
            else GroundedCases({}, 0.0, {}, "the reading stopped")
        )
        say()
        verdicts = [
            score_verdicts(c, s.found, grounded.by_case.get(n, {}), grounded.sections)
            for n, (c, s) in enumerate(zip(cases, scores, strict=True), 1)
        ]
        body: dict[str, Any] = {
            "meta": {
                "provider": provider,
                "model": model,
                "prompt": PROMPT.ref,
                "date": datetime.now(UTC).isoformat(timespec="seconds"),
                "revision": revision(),
                "stopped": batch.stopped,
            },
            "summary": totals,
            "grounding": grounding_record(grounded, verdicts),
            "cases": [
                asdict(score)
                | {"needs": [x.statement for x in r.needs] if (r := readings.get(n)) else None}
                | {"verdicts": [_verdict_row(g) for _, g in sorted(grounded.by_case.get(n, {}).items())]}
                for n, score in enumerate(scores, 1)
            ],
            "verdicts": [asdict(v) for v in verdicts],
            "usage": {
                "calls": sum(c.attempts for c in batch.calls) + grounded.judge_calls,
                "seconds": round(sum(c.seconds for c in batch.calls) + grounded.judge_seconds, 1),
                "wall_seconds": round(time.monotonic() - t0, 1),
            },
        }
        rec.keep(body)
    emit(body)
    say(f"{totals['passed']}/{totals['cases']} cases pass")
    for failed in (x for x in scores if not x.passed):
        say(f"  {failed.id}: {'; '.join(failed.problems)}")
    g = body["grounding"]
    if g.get("stopped"):
        say(f"grounding stopped: {g['stopped']}")
    else:
        say(f"grounding: verdicts right {_ratio(g['verdicts_right'])}, resolutions {g['resolutions']}")
        for wrong in (v for v in verdicts if not v.passed):
            say(f"  {wrong.id}: {'; '.join(wrong.problems)}")
    return 1 if batch.stopped or g.get("stopped") else 0


# ── Grounding (ADR-059) ────────────────────────────────────────────────────────


@dataclass(frozen=True)
class GroundedCases:
    by_case: dict[int, dict[int, Grounding]]  # case number → reading position → its grounding
    judge_seconds: float
    sections: dict[int, Section]  # the in-memory index's ids → (page_slug, anchor)
    stopped: str | None = None
    judge_calls: int = 0  # model calls of the judge (a retry is a second one)


async def ground_cases(
    router: LLMRouter, items: Sequence[UnreadFeedback], readings: dict[int, Reading]
) -> GroundedCases:
    """Every case's needs grounded as the stage grounds them: retrieved by code, judged one call per case."""
    settings = get_settings()
    queries, knowledge = wiki_index(get_embedder(), settings)
    to_ground = [
        FeedbackToGround(
            n,
            items[n - 1].channel,
            r.suspicious,
            tuple(
                NeedToGround(n * 100 + p, p, x.kind, x.statement, x.quotes, x.module)
                for p, x in enumerate(r.needs)
            ),
        )
        for n, r in sorted(readings.items())
        if r.needs
    ]
    say(f"grounding {sum(len(i.needs) for i in to_ground)} needs · {grounding_judge.PROMPT.ref}")
    sections = {i: (c.page_slug, c.anchor) for i, c in queries.chunks.items()}
    try:
        retrieved = await retrieve(to_ground, knowledge, GROUND_K)
    except (EmbeddingError, EmptyIndex) as e:
        return GroundedCases({}, 0.0, sections, f"retrieval: {e}")
    by_case: dict[int, dict[int, Grounding]] = {}
    seconds, calls = 0.0, 0
    for item in to_ground:
        try:
            judged = await judge_feedback(router, item, retrieved, GROUND_FLOOR)
        except LLMUnavailable as e:
            return GroundedCases(by_case, seconds, sections, str(e), calls)
        if judged.call is not None:
            seconds += judged.call.seconds
            calls += judged.call.attempts
            ok = judged.call.ok
            say("." if ok and judged.call.attempts == 1 else ("r" if ok else "!"), end="")
        positions = {x.id: x.position for x in item.needs}
        by_case[item.id] = {positions[g.need_id]: g for g in judged.groundings}
    return GroundedCases(by_case, seconds, sections, judge_calls=calls)


def grounding_record(grounded: GroundedCases, verdicts: Sequence[VerdictScore]) -> dict[str, Any]:
    groundings = [g for case in grounded.by_case.values() for g in case.values()]
    return {
        "prompt": grounding_judge.PROMPT.ref,
        "ground_k": GROUND_K,
        "ground_floor": GROUND_FLOOR,
        "stopped": grounded.stopped,
        **verdicts_summary(verdicts, groundings, grounded.judge_seconds),
    }


def _verdict_row(g: Grounding) -> dict[str, Any]:
    return {"resolution": g.resolution, "kind": g.kind, "cited": list(g.cited), "reason": g.reason}


async def run_grounding_retrieval() -> int:
    """The gold pairs searched as the stage searches them, scored by code; no model call (embeddings only)."""
    settings = get_settings()
    embedder = get_embedder()
    try:
        await asyncio.to_thread(embedder.embed_query, "santé")
    except EmbeddingError as e:
        say(f"eval stopped: the embeddings are unreachable ({e}). No number was produced.")
        return 1
    model = settings.embeddings_model
    params = {"ground_k": GROUND_K, "ground_floor": GROUND_FLOOR}
    async with recorded("analysis.grounding", model=model, params=params) as rec:
        t0 = time.monotonic()
        queries, knowledge = wiki_index(embedder, settings)
        pairs = load_pairs(GROUNDING_YAML)
        say(f"{model} · {len(queries.chunks)} wiki sections · {len(pairs)} gold pairs")
        results: list[PairResult] = []
        for n, pair in enumerate(pairs, 1):
            hits = await knowledge.search(
                query_text(pair.need(n)),
                source=GROUND_SOURCE,
                lang=GROUND_LANG,
                limit=max(KS),
                excerpt_chars=80,
            )
            results.append(pair_result(pair, [((h.page_slug, h.anchor), h.similarity or 0.0) for h in hits]))
        totals = retrieval_summary(results)
        body = {
            "meta": {
                "embeddings": model,
                "date": datetime.now(UTC).isoformat(timespec="seconds"),
                "revision": revision(),
                "ground_k": GROUND_K,
                "ground_floor": GROUND_FLOOR,
                "wall_s": round(time.monotonic() - t0, 1),
            },
            "summary": totals,
            "pairs": [asdict(r) for r in results],
        }
        rec.keep(body)
    emit(body)
    recall = " · ".join(f"@{k} {pct(v)}" for k, v in totals["recall_at"].items())
    say(f"recall {recall} · MRR {totals['mrr']} · floor {totals['floor']}")
    for r in results:
        say(f"  {r.id:<22} {'doc' if r.documented else 'new'} rank {r.rank} best {r.best:.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(run_main(main))
