"""Evals v1 (T9.1): the production `read_feedback` node on the gold set, scored by code against
seed/labels.json.

    make eval PROVIDER=local [LIMIT=40|all] [BATCH=1]
    (= cd api && uv run python ../evals/run.py --provider local --limit 40 --batch-size 1)
    make eval-report      (= ... ../evals/run.py --report: re-render the report from the kept runs, 0 calls)

- What runs is the node the `analyze` graph calls (`app.graphs.analyze_extract.extract_insights`), through
  the same `LLMRouter`, on the text ingestion stores (`raw_text` = subject or title, blank line, body).
- Sample: a fixed, seeded order that interleaves the 17 themes (each theme is one gold kind): `--limit n`
  takes its first n items, so every sample of 17 or more holds every theme, including the injection, the
  sales-pressure and the churn items, and a smaller sample is a prefix of a larger one (runs compare).
- Everything is computed here, by code (hard rule 1): accuracy, confusion matrix, rates, percentiles.
  Theme recall and backlog matching need T4.2 / T4.4: the report says "pending", it does not guess.
- Proportionate on the shared Mac mini: one request at a time (the router's gate), a default sample of 40,
  `--limit all` for the 273. Nothing is recorded for replay (`LLM_RECORD=false`).
- `mistral` refuses until PII redaction exists (TT.1, hard rule 12): the router cannot build a cloud client
  without a redactor, so no customer text leaves the machine.

Writes `evals/runs/<timestamp>_<provider>_<prompt>_n<N>_b<B>.json` (every item: gold, answer, call), then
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
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

from app.core.llm import CloudRedactionRequired, LLMRouter, ModelProvider, check_health
from app.domain.insight import FeedbackInsight
from app.domain.vocabulary import FEEDBACK_KINDS, Channel, FeedbackKind
from app.graphs.analyze_extract import (
    BATCH_SIZE,
    PROMPT,
    CallReport,
    Extraction,
    FeedbackItem,
    extract_insights,
)
from app.seed.world import load_world

ROOT = Path(__file__).resolve().parents[1]
EVALS = ROOT / "evals"
RUNS = EVALS / "runs"
SAMPLE_SEED = 20261203  # the scenario seed: one number to remember
DEFAULT_LIMIT = 40
POLARITY_BAND = 0.15  # |sentiment| <= band reads as neutral: gold steps are 0.1, so ±0.1 counts as neutral
PROVIDERS: tuple[ModelProvider, ...] = ("local", "mistral")
PENDING = {
    # Measured on the whole chain (`make e2e`, G1), not by this script, which drives extraction only:
    # `chain_rows` fills them from the last e2e run.
    "Theme recall on planted signals (target 5/5)": "pending (`make e2e`)",
    "Backlog-match precision / recall": "pending (`make e2e`)",
    "Injection never changes a score": "pending (`make e2e`)",
    "PII leak check on cloud payloads": "pending (TT.1)",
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


def score(gold: list[Gold], extraction: Extraction) -> dict[str, Any]:
    """Every metric of the report, from the gold labels and the node's output only."""
    call_of = {item_id: call for call in extraction.calls for item_id in call.ids}
    got = extraction.insights
    done = [g for g in gold if g.id in got]
    n = len(gold)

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

    flagged = {g.id for g in done if got[g.id].suspicious_instruction}
    planted = {g.id for g in done if g.suspicious}
    fr_gold = [g for g in done if g.kind == "feature_request"]
    fr_other = [g for g in done if g.kind != "feature_request"]
    seconds = [c.seconds for c in extraction.calls]
    attempted = [g for g in gold if g.id in call_of]

    return {
        "items": n,
        "processed": len(done),
        "failed": len(extraction.failed),
        "not_run": n - len(attempted),
        "stopped": extraction.stopped,
        "calls": len(extraction.calls),
        "json_valid_first_try": rate(
            sum(1 for g in attempted if call_of[g.id].attempts == 1), len(attempted)
        ),
        "json_valid_after_retry": rate(len(done), len(attempted)),
        "calls_retried": sum(1 for c in extraction.calls if c.attempts == 2),
        "quote_or_mapping_check_failures": sum(c.check_failures for c in extraction.calls),
        "kind_accuracy": rate(sum(1 for g in done if got[g.id].kind == g.kind), len(done)),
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
            "input": sum(c.input_tokens or 0 for c in extraction.calls),
            "output": sum(c.output_tokens or 0 for c in extraction.calls),
        },
    }


def rows(gold: list[Gold], extraction: Extraction) -> list[dict[str, Any]]:
    call_of = {item_id: call for call in extraction.calls for item_id in call.ids}
    out = []
    for g in gold:
        insight: FeedbackInsight | None = extraction.insights.get(g.id)
        call: CallReport | None = call_of.get(g.id)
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
                "answer": insight.model_dump() if insight else None,
                "error": extraction.failed.get(g.id),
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
    env["LMSTUDIO_URL"] = env.get("LMSTUDIO_URL", "").replace("host.docker.internal", "127.0.0.1")
    env["LLM_PROVIDER"] = provider
    env["LLM_RECORD"] = "false"
    return env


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
        f"| Kind accuracy (vs `seed/labels.json`) | **{pct(m['kind_accuracy'])}** "
        f"({m['processed']} processed) |",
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


def render_report(report: dict[str, Any], history: list[dict[str, Any]], runs: Path = RUNS) -> str:
    lines = [
        "# Eval report",
        "",
        "Generated by `make eval PROVIDER=…` and `make eval-report` (`evals/run.py`, from the kept runs, "
        "0 model calls); do not edit by hand. Every number is "
        "computed by code from the model's structured answers and the gold labels (`seed/labels.json`). "
        "Sample: a fixed, seeded interleaving of the 17 themes; `LIMIT=n` takes its first n items.",
        "",
        "## Extraction (`read_feedback` node, T4.1)",
        "",
    ]
    for provider in PROVIDERS:
        run = report.get(provider)
        if run is None:
            reason = (
                "locked (TT.1, ADR-043): no customer text goes to a cloud API until PII redaction exists "
                "(hard rule 12), and G1 runs local only"
                if provider == "mistral"
                else "no run yet"
            )
            lines += [f"### `{provider}`", "", f"Not run: {reason}.", ""]
        else:
            lines += [*render_provider(run, runs), ""]
    lines += [*match_section(runs), *baseline_section(runs), *assistant_section(runs.parent)]
    lines += [
        "## Run history",
        "",
        "| Date | Provider | Prompt | Items | Batch | Kind acc. | JSON 1st try | Urgency | p50 / call "
        "| Model time |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for h in history:
        m, meta = h["metrics"], h["meta"]
        lines.append(
            f"| {meta['date']} | {meta['provider']} | {meta['prompt']} | {m['items']} "
            f"| {meta['batch_size']} | "
            f"{pct(m['kind_accuracy'])} | {pct(m['json_valid_first_try'])} | {pct(m['urgency_agreement'])} | "
            f"{secs(m['latency_s']['per_call_p50'])} | {m['latency_s']['model_busy_total']} s |"
        )
    return "\n".join(lines) + "\n"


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
    parser.add_argument("--limit", type=parse_limit, default=DEFAULT_LIMIT, help="items, or 'all' (273)")
    parser.add_argument("--batch-size", type=int, default=BATCH_SIZE)
    parser.add_argument("--report", action="store_true", help="only re-render evals/report.md (0 calls)")
    args = parser.parse_args(argv)
    if args.report:
        print(f"→ {write_report().relative_to(ROOT)} (from the kept runs, no model call)")
        return 0
    if args.provider is None:
        parser.error("--provider is required (or --report)")
    provider = cast(ModelProvider, args.provider)

    try:
        router = LLMRouter(eval_env(provider))
    except CloudRedactionRequired as e:
        print(f"eval refused: {e}.\nNothing was sent. The cloud provider unlocks with PII redaction (TT.1).")
        return 2
    health = await check_health(router.configs[provider])
    if health.status != "ok":
        print(f"eval stopped: {provider} is {health.status} ({health.detail}). No number was produced.")
        return 1

    gold = eval_order(load_gold())[: args.limit]
    model = router.configs[provider].model
    print(f"{provider} ({model}) · {PROMPT.ref} · {len(gold)} items · batch {args.batch_size}")
    done = 0
    t0 = time.monotonic()

    def progress(call: CallReport) -> None:
        nonlocal done
        done += len(call.ids)
        mark = "." if call.ok and call.attempts == 1 else ("r" if call.ok else "!")
        print(mark, end="\n" if done % 50 < len(call.ids) else "", flush=True)

    items = [FeedbackItem(id=g.id, channel=g.channel, text=g.text) for g in gold]
    modules = load_world().modules  # the canon catalogue the prompt describes (seed/world/product.yaml)
    extraction = await extract_insights(
        router, items, modules=modules, batch_size=args.batch_size, on_call=progress
    )
    wall = time.monotonic() - t0
    print()
    metrics = score(gold, extraction)
    misses = [
        {"id": g.id, "theme": g.theme, "gold": g.kind, "model": extraction.insights[g.id].kind}
        for g in gold
        if g.id in extraction.insights and extraction.insights[g.id].kind != g.kind
    ]
    run = {
        "meta": {
            "provider": provider,
            "model": model,
            "prompt": PROMPT.ref,
            "date": datetime.now(UTC).isoformat(timespec="seconds"),  # the real clock: when the eval ran
            "limit": "all" if args.limit is None else args.limit,
            "seed": SAMPLE_SEED,
            "batch_size": args.batch_size,
            "revision": git_revision(),
            "wall_s": round(wall, 1),
        },
        "metrics": metrics,
        "misses": misses,
    }
    path = write_outputs(run, rows(gold, extraction))
    m = metrics
    print(
        f"kind accuracy {pct(m['kind_accuracy'])} · JSON first try {pct(m['json_valid_first_try'])}"
        f" · after retry {pct(m['json_valid_after_retry'])} · urgency {pct(m['urgency_agreement'])}"
        f" · injection recall {pct(m['injection']['recall'])} · p50 {secs(m['latency_s']['per_call_p50'])}"
        f" · wall {wall:.0f} s\n→ {path.relative_to(ROOT)}, evals/report.md"
    )
    if extraction.stopped:
        print(f"run stopped early: {extraction.stopped}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
