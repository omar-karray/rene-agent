"""Evals (T9.1, ported to analysis v2 by ADR-057): the production `read_feedback` step on the gold set, scored
by code against seed/labels.json; and the multi-need cases (`evals/analysis/cases.yaml`).

    make eval PROVIDER=local [LIMIT=40|all]     (= cd api && uv run python ../evals/run.py --provider local …)
    make eval PROVIDER=local CASES=1            (= … --cases: the multi-need cases, read then grounded)
    make eval-grounding   (= … --grounding: the grounding's retrieval on gold pairs, no model call)
    make eval-report      (= ... ../evals/run.py --report: re-render the report from the kept runs, 0 calls)

- What runs is the step the `analyze` graph calls (`app.analysis.reading.read.read_items`, prompt
  `read_feedback` v4, one feedback per call), through the same `LLMRouter`, on the text ingestion stores
  (`raw_text` = subject or title, blank line, body), a comment under its work item's title
  (`comment_on_title`). Each answer is then checked as the graph checks it (`reading.check.checked`: quotes
  grounded, needs merged).
- Since v4 a feedback has needs, not a kind: the gold kind is read right when it is among the needs' kinds
  (`ux` and `feature_request` → a `feature` need, `bug` → a `bug` need), or, for a feedback with no need, when
  the reading has none and its nature is the gold one (`churn_risk`: the flag). The confusion matrix shows the
  compatibility kind the feedback row keeps (`Reading.kind`). Older runs in the history scored one kind.
- Sample: a fixed, seeded order that interleaves the 17 themes (each theme is one gold kind): `--limit n`
  takes its first n items, so every sample of 17 or more holds every theme, including the injection, the
  sales-pressure and the churn items, and a smaller sample is a prefix of a larger one (runs compare).
- Everything is computed here, by code (hard rule 1): accuracy, confusion matrix, rates, percentiles.
  Theme recall and backlog matching need T4.2 / T4.4: the report says "pending", it does not guess.
- Proportionate on the shared Mac mini: one request at a time (the router's gate), a default sample of 40,
  `--limit all` for every item. Nothing is recorded for replay (`LLM_RECORD=false`).
- `mistral`: the cloud client pseudonymises PII (TT.1, ADR-058, hard rule 12). On the host there is no
  database, so the lexicon is the seed files (`core/pii_sources.file_pseudonymizer`): the gold sample is the
  frozen dataset, whose authors and accounts those files hold.

- Grounding (ADR-059) runs on the host too, against the wiki held in memory (`retrieval/memory_index.py`: the
  sources cut as the indexer cuts them, embedded by the self-hosted model server at `LOCAL_LLM_URL` or
  `EMBEDDINGS_URL`), so it measures what the stack retrieves without the stack's database. `--cases` grounds
  every case's needs after reading them, one call per case (`grounding/judge.py`); `--grounding` scores
  retrieval alone on the gold pairs of `evals/analysis/grounding.yaml` (recall@k, MRR, the floor), with no
  model call.

Writes `evals/runs/<timestamp>_<provider>_<prompt>_n<N>_b1.json` (every item: gold, answer, call),
`evals/runs/cases-<timestamp>.json` or `evals/runs/grounding-<timestamp>.json`, then
`evals/report.json` (latest summary per provider) and `evals/report.md` (rendered from both, plus the last
whole-chain run `e2e-*`, backlog-matching runs `match-*` (TR.2) and free-agent baseline `baseline-*` (TB.1)),
and the assistant eval's summary (`evals/assistant/report.json`, TU.4 lane A0).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import os
import random
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Collection, Mapping, Sequence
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
from app.core.embeddings import Embedder, EmbeddingError, ServerEmbedder, server_config
from app.core.llm import LLMRouter, LLMUnavailable, ModelProvider, check_health, local_env
from app.core.pii_sources import file_pseudonymizer
from app.core.settings import Settings
from app.domain.vocabulary import FEEDBACK_KINDS, Channel, FeedbackKind
from app.graphs.analyze_extract import defuse
from app.retrieval.knowledge import read_chunks
from app.retrieval.knowledge_search import KnowledgeSearch
from app.retrieval.memory_index import MemoryChunkQueries
from app.retrieval.recall import Section
from app.seed.world import Module, load_world

ROOT = Path(__file__).resolve().parents[1]
EVALS = ROOT / "evals"
RUNS = EVALS / "runs"
CASES_YAML = EVALS / "analysis" / "cases.yaml"
GROUNDING_YAML = EVALS / "analysis" / "grounding.yaml"
SAMPLE_SEED = 20261203  # the scenario seed: one number to remember
DEFAULT_LIMIT = 40
POLARITY_BAND = 0.15  # |sentiment| <= band reads as neutral: gold steps are 0.1, so ±0.1 counts as neutral
PROVIDERS: tuple[ModelProvider, ...] = ("local", "mistral")
KIND_RULES = {"needs": "; v4: the gold kind among the needs' kinds"}
PENDING = {
    # Measured on the whole chain (`make e2e`, G1), not by this script, which drives extraction only:
    # `chain_rows` fills them from the last e2e run.
    "Theme recall on planted signals (target 5/5)": "pending (`make e2e`)",
    "Backlog-match precision / recall": "pending (`make e2e`)",
    "Injection never changes a score": "pending (`make e2e`)",
    "PII leak check on cloud payloads": "`make pii-check` over the call log (TT.1, ADR-058)",
}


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
                "error": outcome.failed.get(g.id),
                "call": None
                if call is None
                else {"attempts": call.attempts, "seconds": round(call.seconds, 2)},
            }
        )
    return out


# ── environment ────────────────────────────────────────────────────────────────


def read_dotenv(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, _, value = line.partition("=")
                values[key.strip()] = value.strip().strip("'\"")
    return values


def eval_env(provider: str) -> dict[str, str]:
    """`.env`, overridden by the process environment, then the eval's own settings. `.env` holds the
    containers' view of the host (`host.docker.internal`); this script runs on the host itself."""
    env = {**read_dotenv(ROOT / ".env"), **os.environ}
    env |= host_urls(env)
    env["LLM_PROVIDER"] = provider
    env["LLM_RECORD"] = "false"
    return env


def host_urls(env: Mapping[str, str]) -> dict[str, str]:
    """The self-hosted servers' URLs as the host reaches them: `.env` holds the containers' view
    (`host.docker.internal`). Written under the canonical names (`local_env` reads `LOCAL_LLM_URL` or its
    legacy `LMSTUDIO_URL`), so the rewrite applies whichever name `.env` uses; an unset `EMBEDDINGS_URL` stays
    unset."""
    urls = {"LOCAL_LLM_URL": local_env(env, "URL"), "EMBEDDINGS_URL": env.get("EMBEDDINGS_URL", "")}
    return {key: url.replace("host.docker.internal", "127.0.0.1") for key, url in urls.items() if url}


def eval_settings(env: dict[str, str]) -> Settings:
    """The settings grounding reads on the host: the demo clock, the embedding model's id, the sites' URLs."""
    keys = ("DEMO_NOW", "EMBEDDINGS_MODEL", "DOCS_SITE_URL", "CADENZA_WIKI_URL")
    return Settings.model_validate({k.lower(): env[k] for k in keys if env.get(k)})


def eval_embedder(env: dict[str, str], settings: Settings) -> Embedder:
    """The self-hosted model server's EmbeddingGemma, reached from the host (`eval_env`'s `host_urls`): its
    own server (`EMBEDDINGS_URL`) or the `local` provider's, as the API reads it
    (`embeddings.server_config`)."""
    return ServerEmbedder(server_config(settings, env))


def wiki_index(embedder: Embedder, settings: Settings) -> tuple[MemoryChunkQueries, KnowledgeSearch]:
    """The French wiki as the stack indexes it, in memory, searched by the production service."""
    _, chunks = read_chunks(ROOT)
    wiki = [c for c in chunks if (c.source, c.lang) == (GROUND_SOURCE, GROUND_LANG)]
    queries = MemoryChunkQueries(wiki, embedder)
    return queries, KnowledgeSearch(queries, lambda: embedder, settings, lambda: now(settings))


def git_revision() -> str:
    try:
        sha = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True
        ).stdout.strip()
        dirty = subprocess.run(
            ["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return f"{sha}{'+dirty' if dirty.strip() else ''}"


# ── report ─────────────────────────────────────────────────────────────────────


def pct(x: float | None) -> str:
    return "n/a" if x is None else f"{100 * x:.1f} %"


def secs(x: float | None) -> str:
    return "n/a" if x is None else f"{x:.2f} s"


def chain_rows(runs: Path = RUNS) -> dict[str, str]:
    """The rows this script cannot measure, from the last whole-chain run (`make e2e`, G1): the same scorers
    (`app/e2e/checks.py`) on the themes, backlog matches and ranking the chain produced. Empty without one."""
    found = sorted(runs.glob("e2e-*.json"))
    if not found:
        return {}
    verdict = json.loads(found[-1].read_text(encoding="utf-8"))["verdict"]
    m = verdict["metrics"]
    check = {c["name"]: c for c in verdict["checks"]}
    injection = check.get("the injection is set aside and the score never reads it (signal #7)")
    source = f"`make e2e`, {found[-1].name}"
    # TR.2: per feedback is what Reach reads (a run checked before TR.2 scored a majority vote per request);
    # per draft is the judge's own score, before the fold (absent from a run checked before TR.2).
    per_request = (
        f"; per request {pct(m['backlog_precision_requests'])} / {pct(m['backlog_recall_requests'])}"
        if "backlog_precision_requests" in m
        else ""
    )
    rows = {
        "Theme recall on planted signals (target 5/5)": f"**{m.get('planted_theme_recall')}** ({source})",
        "Backlog-match precision / recall": f"{pct(m.get('backlog_precision'))} / "
        f"{pct(m.get('backlog_recall'))}{' per feedback' if per_request else ''}{per_request} ({source})",
        "Injection never changes a score": "n/a"
        if injection is None
        else f"{'**yes**' if injection['ok'] else '**NO**'}: {injection['detail']} ({source})",
    }
    if m.get("backlog_precision_drafts") is not None or m.get("backlog_recall_drafts") is not None:
        split = m.get("backlog_recall_drafts_split") or {}
        rows[
            "Backlog judge per draft, before the fold: precision / recall (with / without a parent hint)"
        ] = (
            f"{pct(m.get('backlog_precision_drafts'))} / {pct(m.get('backlog_recall_drafts'))} "
            f"({pct(split.get('with_parent'))} / {pct(split.get('without_parent'))}); shortlist recall "
            f"{(m.get('shortlist_recall_drafts') or {}).get('all', 'n/a')} ({source})"
        )
    return rows


def _latest(runs: Path, pattern: str) -> dict[str, Any] | None:
    found = sorted(runs.glob(pattern))
    return {**json.loads(found[-1].read_text(encoding="utf-8")), "file": found[-1].name} if found else None


def _ratio(pair: list[int] | None) -> str:
    return "n/a" if not pair else f"{pair[0]}/{pair[1]}"


def match_section(runs: Path = RUNS) -> list[str]:
    """Backlog matching (TR.2), from the last `make eval-match` run of each variant."""
    lines = [
        "## Backlog matching (`match_to_backlog` step, TR.2)",
        "",
        "`make eval-match VARIANT=shortlist|v1|v2`, in copilot-api on the live data: the drafts a from-zero "
        "analysis judges (before the fold), scored by the e2e's scorers against `seed/labels.json`.",
        "",
    ]
    shortlist = _latest(runs, "match-*-shortlist.json")
    if shortlist is None:
        lines += ["Shortlist recall: no run yet (`make eval-match VARIANT=shortlist`, 0 model calls).", ""]
    else:
        lines += [
            f"Shortlist recall, 0 model calls ({shortlist['meta']['drafts']} drafts, {shortlist['file']}):",
            "",
            "| Shortlist | All | With a parent hint | Without |",
            "|---|---|---|---|",
        ]
        for name, r in shortlist["metrics"]["shortlist_recall"].items():
            cells = [_ratio(r[k]) for k in ("all", "with_parent", "without_parent")]
            lines.append(f"| {name} | " + " | ".join(cells) + " |")
        lines.append("")
    judged = [run for v in ("v1", "v2") if (run := _latest(runs, f"match-*-{v}.json")) is not None]
    if not judged:
        return [*lines, "Judge: no run yet (`make eval-match VARIANT=v1`, then `VARIANT=v2`).", ""]
    lines += [
        "| Judge | Model · date | Calls | Per draft P / R | Per feedback P / R | Recall with / without "
        "a parent hint | Shortlist recall | Off-label comments pulled |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for run in judged:
        meta, m = run["meta"], run["metrics"]
        lines.append(
            f"| {meta['prompt']} | {meta['model']} · {meta['date']} | {meta['calls']} "
            f"| {pct(m['per_draft']['precision'])} / {pct(m['per_draft']['recall'])} "
            f"| {pct(m['per_feedback']['precision'])} / {pct(m['per_feedback']['recall'])} "
            f"| {pct(m['recall_split']['with_parent'])} / {pct(m['recall_split']['without_parent'])} "
            f"| {_ratio(m['shortlist_recall']['all'])} "
            f"| {len(m['off_label']['pulled'])} of {m['off_label']['comments']} |"
        )
    return [*lines, ""]


def baseline_section(runs: Path = RUNS) -> list[str]:
    """The free-agent baseline (TB.1), from the last `evals/baseline/run.py` run: rows written by it."""
    run = _latest(runs, "baseline-*.json")
    lines = ["## Free-agent baseline (TB.1, ADR-002)", ""]
    if run is None:
        return [*lines, "No run yet (`make eval-baseline`).", ""]
    meta = run["meta"]
    lines += [
        f"{meta['note']} Model {meta['model']} · {meta['date']} · prompt {meta['prompt']} · {run['file']}.",
        "",
        "| Measure | " + " | ".join(run["columns"]) + " |",
        "|---|" + "---|" * len(run["columns"]),
    ]
    lines += [f"| {r['metric']} | " + " | ".join(r["values"]) + " |" for r in run["table"]]
    return [*lines, ""]


def assistant_section(evals: Path = EVALS) -> list[str]:
    """René's chat (TU.4 lane A0), from `evals/assistant/report.json`: its table and gates, written by
    `evals/assistant/run.py report`, rendered here without knowing its metrics."""
    lines = ["## René's chat (assistant eval, TU.4 lane A0)", ""]
    path = evals / "assistant" / "report.json"
    if not path.is_file():
        return [*lines, "No run yet (`make eval-assistant`; `BASELINE=1` on the first full run).", ""]
    body = json.loads(path.read_text(encoding="utf-8"))
    meta, summary = body["meta"], body["summary"]
    partial = f" · partial run ({meta['partial']})" if meta.get("partial") else ""
    lines += [
        f"Model {meta['model']} · {meta['date']} · prompts {', '.join(meta['prompts'])}{partial}; details in "
        "`evals/assistant/report.md`. Tool choice, figures and cites are scored by code against oracles "
        "computed from the data the run read.",
        "",
        "| " + " | ".join(summary["columns"]) + " |",
        "|---|" + "---|" * (len(summary["columns"]) - 1),
        *("| " + " | ".join(row) + " |" for row in summary["rows"]),
        "",
    ]
    unmet = [g["name"] for g in body["gates"] if g["ok"] is False]
    if unmet:
        lines += [
            f"Gates not met: {'; '.join(unmet)}. Expected until lanes A1 to C3 build the planned tools: this "
            "run is the yardstick they are measured against.",
            "",
        ]
    else:
        lines += ["Gates: every gate met or not judged yet.", ""]
    return lines


def pending_rows(provider: str, runs: Path = RUNS) -> dict[str, str]:
    """PENDING, with the whole-chain measurements for the provider the chain ran on (local only, G1)."""
    return PENDING | (chain_rows(runs) if provider == "local" else {})


def render_provider(run: dict[str, Any], runs: Path = RUNS) -> list[str]:
    m, meta = run["metrics"], run["meta"]
    inj = m["injection"]
    lat = m["latency_s"]
    cost = "0 € (local model)" if meta["provider"] == "local" else "n/a (price to pin with D8)"
    lines = [
        f"### `{meta['provider']}`: {meta['model']}",
        "",
        f"Prompt **{meta['prompt']}** · {meta['date']} · sample **{m['items']}** items "
        f"(limit {meta['limit']}, seed {meta['seed']}) · batch size **{meta['batch_size']}** · "
        f"code `{meta['revision']}` · wall time {meta['wall_s']:.0f} s",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Kind accuracy (vs `seed/labels.json`{KIND_RULES.get(m.get('kind_rule', ''), '')}) "
        f"| **{pct(m['kind_accuracy'])}** ({m['processed']} processed) |",
        f"| JSON valid, first try / after the retry | {pct(m['json_valid_first_try'])} / "
        f"**{pct(m['json_valid_after_retry'])}** ({m['calls_retried']} calls retried, "
        f"{m['quote_or_mapping_check_failures']} code-check failures) |",
        f"| Items left unprocessed (invalid twice) / not run | {m['failed']} / {m['not_run']} |",
        f"| Sentiment MAE / polarity agreement (±{POLARITY_BAND} = neutral) | "
        f"{m['sentiment_mae']} / {pct(m['sentiment_polarity_agreement'])} |",
        f"| Urgency agreement, exact / within one level | {pct(m['urgency_agreement'])} / "
        f"{pct(m.get('urgency_within_one_level'))} |",
        f"| Injection flag recall / precision | {pct(inj['recall'])} / {pct(inj['precision'])} "
        f"({inj['flagged']} flagged, {inj['planted']} planted) |",
        f"| Language = `fr` | {pct(m['language_fr'])} |",
        f"| Feature requests listed: on `feature_request` items / on others | "
        f"{pct(m['feature_requests_listed']['on_feature_request_items'])} / "
        f"{pct(m['feature_requests_listed']['on_other_items'])} |",
        f"| Latency per call p50 / p95 | {secs(lat['per_call_p50'])} / {secs(lat['per_call_p95'])} |",
        f"| Model time per item (mean) / total | {secs(lat['per_item_mean'])} / "
        f"{lat['model_busy_total']} s |",
        f"| Tokens in / out | {m['tokens']['input']} / {m['tokens']['output']} |",
        f"| Cost | {cost} |",
        *needs_rows(m),
    ]
    lines += [f"| {name} | {status} |" for name, status in pending_rows(meta["provider"], runs).items()]
    kinds = [k for k in FEEDBACK_KINDS if any(m["kind_confusion"][k].values())]
    lines += [
        "",
        "Kind confusion (rows: gold, columns: model):",
        "",
        "| gold \\ model | " + " | ".join(FEEDBACK_KINDS) + " | recall |",
        "|---|" + "---|" * (len(FEEDBACK_KINDS) + 1),
    ]
    for k in kinds:
        row = m["kind_confusion"][k]
        cells = [f"**{row[c]}**" if c == k else (str(row[c]) if row[c] else "·") for c in FEEDBACK_KINDS]
        lines.append(f"| {k} | " + " | ".join(cells) + f" | {pct(m['kind_recall'][k]['recall'])} |")
    if run.get("misses"):
        lines += ["", "Kind errors:", ""]
        lines += [
            f"- {x['id']} `{x['theme']}`: gold `{x['gold']}`, model `{x['model']}`" for x in run["misses"]
        ]
    return lines


def needs_rows(m: dict[str, Any]) -> list[str]:
    """The needs a reading v4 run counts (absent from older runs)."""
    needs = m.get("needs")
    if needs is None:
        return []
    return [
        "| Needs per item (mean) / items with two or more / with needs of both kinds "
        f"| {needs['per_item_mean']} / {pct(needs['items_with_two_or_more'])} "
        f"/ {pct(needs['mixed_items'])} |",
        f"| Gold question or praise read with a need | {pct(needs['on_no_need_items'])} |",
        f"| Quotes dropped by the check (no copy of the text) | {needs['quotes_dropped']} |",
    ]


def grounding_section(runs: Path = RUNS) -> list[str]:
    """The grounding's retrieval (ADR-059), from the last `make eval-grounding` run."""
    lines = ["## Grounding retrieval (`evals/analysis/grounding.yaml`, ADR-059)", ""]
    run = _latest(runs, "grounding-*.json")
    if run is None:
        return [*lines, "No run yet (`make eval-grounding`, no model call).", ""]
    meta, s = run["meta"], run["summary"]
    floor = s["floor"]
    recall = " · ".join(f"@{k} {pct(v)}" for k, v in s["recall_at"].items())
    lines += [
        f"Embeddings {meta['embeddings']} · {meta['date']} · {run['file']}: {s['documented']} documented "
        f"pairs of {s['pairs']}; recall {recall}; MRR {s['mrr']}.",
        "",
        f"Floor: suggested {floor['floor']} (the weakest documented pair's best similarity, rounded down); "
        f"undocumented pairs below it {_ratio(floor['undocumented_below'])}; best similarity, documented "
        f"{floor.get('documented_best')}, undocumented {floor.get('undocumented_best')}. "
        f"In use: GROUND_K {meta['ground_k']}, GROUND_FLOOR {meta['ground_floor']}.",
        "",
        "| Pair | Documented | Rank | Best similarity |",
        "|---|---|---|---|",
    ]
    for pair in run["pairs"]:
        rank = "·" if not pair["documented"] else (pair["rank"] or "**-**")
        lines.append(
            f"| {pair['id']} | {'yes' if pair['documented'] else 'no'} | {rank} | {pair['best']:.3f} |"
        )
    return [*lines, ""]


def cases_section(runs: Path = RUNS) -> list[str]:
    """The multi-need cases (ADR-057), from the last `make eval CASES=1` run."""
    lines = ["## Multi-need cases (`evals/analysis/cases.yaml`, ADR-057)", ""]
    run = _latest(runs, "cases-*.json")
    if run is None:
        return [*lines, "No run yet (`make eval PROVIDER=local CASES=1`, one call per case).", ""]
    meta, s = run["meta"], run["summary"]
    lines += [
        f"Model {meta['model']} · {meta['date']} · prompt {meta['prompt']} · {run['file']}: "
        f"**{s['passed']}/{s['cases']}** cases pass; needs found {_ratio(s['needs_found'])}, "
        f"pairs read apart {_ratio(s['pairs_separated'])}, "
        f"no-need cases clean {_ratio(s['no_need_cases_clean'])}.",
        "",
        *_grounded_cases_lines(run),
        "| Case | Pass | Needs read | Problems |",
        "|---|---|---|---|",
    ]
    verdicts = {v["id"]: v for v in run.get("verdicts", [])}
    for case in run["cases"]:
        problems = "; ".join([*case["problems"], *verdicts.get(case["id"], {}).get("problems", [])]) or "·"
        passed = case["passed"] and verdicts.get(case["id"], {}).get("passed", True)
        lines.append(
            f"| {case['id']} | {'yes' if passed else '**no**'} | {case['needs_read']} | {problems} |"
        )
    return [*lines, ""]


def _grounded_cases_lines(run: dict[str, Any]) -> list[str]:
    """The grounding of the cases (ADR-059), when the run grounded them."""
    g = run.get("grounding")
    if g is None:
        return []
    if g.get("stopped"):
        return [f"Grounding stopped: {g['stopped']}.", ""]
    resolutions = ", ".join(f"{r} {n}" for r, n in sorted(g["resolutions"].items(), key=lambda x: -x[1]))
    skipped = f"{g['skipped']}/{g['needs_grounded']}" if g["needs_grounded"] else "0/0"
    return [
        f"Grounding (prompt {g['prompt']}, GROUND_K {g['ground_k']}, GROUND_FLOOR {g['ground_floor']}): "
        f"verdicts right {_ratio(g['verdicts_right'])}; resolutions {resolutions or 'none'}; decided by code "
        f"below the floor {skipped}; {g['seconds_per_need']} s per need.",
        "",
    ]


def render_report(report: dict[str, Any], history: list[dict[str, Any]], runs: Path = RUNS) -> str:
    lines = [
        "# Eval report",
        "",
        "Generated by `make eval PROVIDER=…` and `make eval-report` (`evals/run.py`, from the kept runs, "
        "0 model calls); do not edit by hand. Every number is "
        "computed by code from the model's structured answers and the gold labels (`seed/labels.json`). "
        "Sample: a fixed, seeded interleaving of the 17 themes; `LIMIT=n` takes its first n items.",
        "",
        "## Extraction (`read_feedback` step, T4.1; needs since v4, ADR-057)",
        "",
    ]
    for provider in PROVIDERS:
        run = report.get(provider)
        if run is None:
            lines += [f"### `{provider}`", "", "Not run: no run yet.", ""]
        else:
            lines += [*render_provider(run, runs), ""]
    lines += [
        *cases_section(runs),
        *grounding_section(runs),
        *match_section(runs),
        *baseline_section(runs),
        *assistant_section(runs.parent),
    ]
    lines += [
        "## Run history",
        "",
        "| Date | Provider | Prompt | Items | Batch | Kind acc. | Needs / item | JSON 1st try | Urgency "
        "| p50 / call | Model time |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for h in history:
        m, meta = h["metrics"], h["meta"]
        lines.append(
            f"| {meta['date']} | {meta['provider']} | {meta['prompt']} | {m['items']} "
            f"| {meta['batch_size']} | "
            f"{pct(m['kind_accuracy'])} | {(m.get('needs') or {}).get('per_item_mean', 'n/a')} | "
            f"{pct(m['json_valid_first_try'])} | {pct(m['urgency_agreement'])} | "
            f"{secs(m['latency_s']['per_call_p50'])} | {m['latency_s']['model_busy_total']} s |"
        )
    return "\n".join(lines) + "\n"


def write_cases(run: dict[str, Any], prefix: str = "cases") -> Path:
    RUNS.mkdir(parents=True, exist_ok=True)
    path = RUNS / f"{prefix}-{run['meta']['date'].replace(':', '').replace('-', '')}.json"
    path.write_text(json.dumps(run, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    write_report()
    return path


def write_outputs(run: dict[str, Any], items: list[dict[str, Any]]) -> Path:
    RUNS.mkdir(parents=True, exist_ok=True)
    meta = run["meta"]
    stamp = meta["date"].replace(":", "").replace("-", "")
    path = RUNS / (
        f"{stamp}_{meta['provider']}_{PROMPT.name}-v{PROMPT.version}_n{run['metrics']['items']}"
        f"_b{meta['batch_size']}.json"
    )
    path.write_text(json.dumps({**run, "rows": items}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    report_json = EVALS / "report.json"
    report = json.loads(report_json.read_text(encoding="utf-8")) if report_json.is_file() else {}
    report[meta["provider"]] = run
    report_json.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    write_report()
    return path


def extraction_history(runs: Path = RUNS) -> list[dict[str, Any]]:
    """Every extraction run kept, oldest first: only this script's files (`e2e-*`, `match-*` and
    `baseline-*` runs sit in the same folder, with other shapes)."""
    history = []
    for p in sorted(runs.glob(f"*_{PROMPT.name}-v*.json")):
        past = json.loads(p.read_text(encoding="utf-8"))
        history.append({"meta": past["meta"], "metrics": past["metrics"]})
    return history


def write_report(evals: Path = EVALS, runs: Path = RUNS) -> Path:
    """`evals/report.md` from what is kept (`report.json`, the runs): no model call (`make eval-report`)."""
    report_json = evals / "report.json"
    report = json.loads(report_json.read_text(encoding="utf-8")) if report_json.is_file() else {}
    path = evals / "report.md"
    path.write_text(render_report(report, extraction_history(runs), runs), encoding="utf-8")
    return path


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
    parser.add_argument("--report", action="store_true", help="only re-render evals/report.md (0 calls)")
    args = parser.parse_args(argv)
    if args.report:
        print(f"→ {write_report().relative_to(ROOT)} (from the kept runs, no model call)")
        return 0
    if args.grounding:
        return await run_grounding_retrieval(eval_env("local"))
    if args.provider is None:
        parser.error("--provider is required (or --report)")
    provider = cast(ModelProvider, args.provider)

    env = eval_env(provider)
    router = LLMRouter(env, masker=file_pseudonymizer(ROOT))
    health = await check_health(router.configs[provider])
    if health.status != "ok":
        print(f"eval stopped: {provider} is {health.status} ({health.detail}). No number was produced.")
        return 1

    model = router.configs[provider].model
    modules = load_world().modules  # the canon catalogue the prompt describes (seed/world/product.yaml)
    if args.cases:
        return await run_cases(router, provider, model, modules, load_cases(CASES_YAML), env)
    gold = eval_order(load_gold())[: args.limit]
    print(f"{provider} ({model}) · {PROMPT.ref} · {len(gold)} items · one per call")
    t0 = time.monotonic()
    batch = await read_items(router, [g.unread() for g in gold], modules=modules, on_call=progress)
    wall = time.monotonic() - t0
    print()
    outcome = outcome_of(gold, batch, {m.id for m in modules})
    metrics = score(gold, outcome)
    misses = [
        {"id": g.id, "theme": g.theme, "gold": g.kind, "model": outcome.readings[g.id].kind}
        for g in gold
        if g.id in outcome.readings and not kind_read(g.kind, outcome.readings[g.id])
    ]
    run = {
        "meta": {
            "provider": provider,
            "model": model,
            "prompt": PROMPT.ref,
            "date": datetime.now(UTC).isoformat(timespec="seconds"),  # the real clock: when the eval ran
            "limit": "all" if args.limit is None else args.limit,
            "seed": SAMPLE_SEED,
            "batch_size": 1,  # v4 reads one feedback per call
            "revision": git_revision(),
            "wall_s": round(wall, 1),
        },
        "metrics": metrics,
        "misses": misses,
    }
    path = write_outputs(run, rows(gold, outcome))
    m = metrics
    print(
        f"kind accuracy {pct(m['kind_accuracy'])} · JSON first try {pct(m['json_valid_first_try'])}"
        f" · after retry {pct(m['json_valid_after_retry'])} · urgency {pct(m['urgency_agreement'])}"
        f" · injection recall {pct(m['injection']['recall'])} · p50 {secs(m['latency_s']['per_call_p50'])}"
        f" · wall {wall:.0f} s\n→ {path.relative_to(ROOT)}, evals/report.md"
    )
    if outcome.stopped:
        print(f"run stopped early: {outcome.stopped}")
        return 1
    return 0


def progress(call: ReadCall) -> None:
    mark = "." if call.ok and call.attempts == 1 else ("r" if call.ok else "!")
    print(mark, end="", flush=True)


async def run_cases(
    router: LLMRouter,
    provider: ModelProvider,
    model: str,
    modules: Sequence[Module],
    cases: Sequence[Case],
    env: dict[str, str],
) -> int:
    """The multi-need cases: one reading call each, checked and scored by code (`reading/cases.py`); then
    each case's needs grounded against the wiki, one call each, the verdicts scored (`grounding/cases.py`)."""
    print(f"{provider} ({model}) · {PROMPT.ref} · {len(cases)} cases")
    items = [
        UnreadFeedback(n, c.channel, c.text, parent_title=c.parent_title) for n, c in enumerate(cases, 1)
    ]
    batch = await read_items(router, items, modules=modules, on_call=progress)
    print()
    keys = {m.id for m in modules}
    readings = {n: checked(a, defuse(items[n - 1].text), keys) for n, a in batch.answers.items()}
    scores = [score_case(c, readings.get(n)) for n, c in enumerate(cases, 1)]
    totals = summary(scores, cases)
    grounded = (
        await ground_cases(router, items, readings, env)
        if not batch.stopped
        else GroundedCases({}, 0.0, {}, "the reading stopped")
    )
    print()
    verdicts = [
        score_verdicts(c, s.found, grounded.by_case.get(n, {}), grounded.sections)
        for n, (c, s) in enumerate(zip(cases, scores, strict=True), 1)
    ]
    run: dict[str, Any] = {
        "meta": {
            "provider": provider,
            "model": model,
            "prompt": PROMPT.ref,
            "date": datetime.now(UTC).isoformat(timespec="seconds"),
            "revision": git_revision(),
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
    }
    path = write_cases(run)
    print(f"{totals['passed']}/{totals['cases']} cases pass → {path.relative_to(ROOT)}, evals/report.md")
    for failed in (x for x in scores if not x.passed):
        print(f"  {failed.id}: {'; '.join(failed.problems)}")
    g = run["grounding"]
    if g.get("stopped"):
        print(f"grounding stopped: {g['stopped']}")
    else:
        print(f"grounding: verdicts right {_ratio(g['verdicts_right'])}, resolutions {g['resolutions']}")
        for wrong in (v for v in verdicts if not v.passed):
            print(f"  {wrong.id}: {'; '.join(wrong.problems)}")
    return 1 if batch.stopped or g.get("stopped") else 0


# ── Grounding (ADR-059) ────────────────────────────────────────────────────────


@dataclass(frozen=True)
class GroundedCases:
    by_case: dict[int, dict[int, Grounding]]  # case number → reading position → its grounding
    judge_seconds: float
    sections: dict[int, Section]  # the in-memory index's ids → (page_slug, anchor)
    stopped: str | None = None


async def ground_cases(
    router: LLMRouter, items: Sequence[UnreadFeedback], readings: dict[int, Reading], env: dict[str, str]
) -> GroundedCases:
    """Every case's needs grounded as the stage grounds them: retrieved by code, judged one call per case."""
    settings = eval_settings(env)
    queries, knowledge = wiki_index(eval_embedder(env, settings), settings)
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
    print(f"grounding {sum(len(i.needs) for i in to_ground)} needs · {grounding_judge.PROMPT.ref}")
    sections = {i: (c.page_slug, c.anchor) for i, c in queries.chunks.items()}
    try:
        retrieved = await retrieve(to_ground, knowledge, GROUND_K)
    except (EmbeddingError, EmptyIndex) as e:
        return GroundedCases({}, 0.0, sections, f"retrieval: {e}")
    by_case: dict[int, dict[int, Grounding]] = {}
    seconds = 0.0
    for item in to_ground:
        try:
            judged = await judge_feedback(router, item, retrieved, GROUND_FLOOR)
        except LLMUnavailable as e:
            return GroundedCases(by_case, seconds, sections, str(e))
        if judged.call is not None:
            seconds += judged.call.seconds
            ok = judged.call.ok
            print("." if ok and judged.call.attempts == 1 else ("r" if ok else "!"), end="", flush=True)
        positions = {x.id: x.position for x in item.needs}
        by_case[item.id] = {positions[g.need_id]: g for g in judged.groundings}
    return GroundedCases(by_case, seconds, sections)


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


async def run_grounding_retrieval(env: dict[str, str]) -> int:
    """The gold pairs searched as the stage searches them, scored by code; no model call (embeddings only)."""
    settings = eval_settings(env)
    embedder = eval_embedder(env, settings)
    try:
        await asyncio.to_thread(embedder.embed_query, "santé")
    except EmbeddingError as e:
        print(f"eval stopped: the model server's embeddings are unreachable ({e}). No number was produced.")
        return 1
    queries, knowledge = wiki_index(embedder, settings)
    pairs = load_pairs(GROUNDING_YAML)
    print(f"{settings.embeddings_model} · {len(queries.chunks)} wiki sections · {len(pairs)} gold pairs")
    results: list[PairResult] = []
    for n, pair in enumerate(pairs, 1):
        hits = await knowledge.search(
            query_text(pair.need(n)), source=GROUND_SOURCE, lang=GROUND_LANG, limit=max(KS), excerpt_chars=80
        )
        results.append(pair_result(pair, [((h.page_slug, h.anchor), h.similarity or 0.0) for h in hits]))
    totals = retrieval_summary(results)
    run = {
        "meta": {
            "embeddings": settings.embeddings_model,
            "date": datetime.now(UTC).isoformat(timespec="seconds"),
            "revision": git_revision(),
            "ground_k": GROUND_K,
            "ground_floor": GROUND_FLOOR,
        },
        "summary": totals,
        "pairs": [asdict(r) for r in results],
    }
    path = write_cases(run, prefix="grounding")
    recall = " · ".join(f"@{k} {pct(v)}" for k, v in totals["recall_at"].items())
    print(f"recall {recall} · MRR {totals['mrr']} · floor {totals['floor']}")
    for r in results:
        print(f"  {r.id:<22} {'doc' if r.documented else 'new'} rank {r.rank} best {r.best:.3f}")
    print(f"→ {path.relative_to(ROOT)}, evals/report.md")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
