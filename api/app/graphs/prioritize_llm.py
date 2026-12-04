"""What the three model steps of `prioritize` share (T5.2): what the model reads, how numbers are checked,
and the one-call-per-item loop.

- **What the model reads** is chosen by code (`shown_evidence`): only scorable evidence (`feature_request`,
  `ux`), never an item flagged `suspicious_instruction` (hard rule 11, planted signal #7), at most
  `MAX_SHOWN` items, one per account in turn so the model hears as many different customers as possible.
  Each is delimited in a `<retour_client>` block whose `index` the model cites; code maps an index back to its
  feedback id (hard rule 5), so a citation can only ever point at evidence the model was shown. Untrusted text
  goes through extraction's shared `defuse` (one regex lists every block tag of our prompts: this graph adds
  `<candidat>` and `<faits>`).
- **Numbers are code's** (hard rule 1): `invented_numbers` lists every figure of a model's text that appears
  nowhere in what it was given. The steps' checks refuse such a text on the router's single retry, so a
  rationale can quote a computed RICE, never a figure of its own (a count, a difference, a percentage).
  Known limit: a number written in words (« trois comptes ») is not caught.
- **One call per item, one at a time** (`ask_each`), as in analyze: the local server takes one request at a
  time, a small model judges one item better than a list, and an item's answer cannot depend on the other
  candidates (no implicit ranking in a prompt). An item whose answer fails twice is reported and the others go
  on; an unreachable provider stops the step at once.
"""

import re
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from decimal import Decimal

from langchain_core.messages import BaseMessage
from pydantic import BaseModel

from app.core.llm import Check, LLMOutputError, LLMRouter, LLMUnavailable
from app.domain.scoring import Evidence, FeatureScore, Flag, partition_evidence
from app.graphs.analyze_extract import defuse
from app.graphs.prioritize_store import CandidateSource
from app.seed.world import Okr, World

MAX_SHOWN = 8  # evidence items per candidate: enough voices to judge depth, short enough for an 8K context
MAX_SHOWN_CHARS = 1500  # per item, as in naming: a pasted log cannot flood the context

_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


# ── What the model reads ────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Shown:
    """One evidence item shown to the model, under the `index` it cites."""

    index: int
    evidence: Evidence
    text: str


def _id_key(feedback_id: str) -> tuple[int, str]:
    """Numeric ids in numeric order ("9" before "10"), any other id after them, alphabetically."""
    return (int(feedback_id), "") if feedback_id.isdigit() else (1 << 62, feedback_id)


def shown_evidence(source: CandidateSource, limit: int = MAX_SHOWN) -> tuple[Shown, ...]:
    """Scorable, unflagged evidence, one item per account in turn (accounts in id order, each account's items
    in id order), at most `limit`. Deterministic: the same candidate always shows the same items."""
    eligible, _ = partition_evidence(source.evidence)  # drops suspicious items, bugs and non-requests
    queues: dict[str, list[Evidence]] = {}
    for e in sorted(eligible, key=lambda e: (e.account_id, _id_key(e.feedback_id))):
        queues.setdefault(e.account_id, []).append(e)
    picked: list[Evidence] = []
    while len(picked) < limit and any(queues.values()):
        for queue in queues.values():
            if queue and len(picked) < limit:
                picked.append(queue.pop(0))
    return tuple(
        Shown(n, e, source.texts[e.feedback_id][:MAX_SHOWN_CHARS]) for n, e in enumerate(picked, start=1)
    )


RELAYED = ' relaye_par="equipe_commerciale"'


def render_evidence(shown: Sequence[Shown]) -> str:
    """Each item delimited as data; one written by Cadenza's sales team says so (`relaye_par`, TT.3): it
    reports a customer's demand, it is not the customer's own words."""
    return "\n\n".join(
        f'<retour_client index="{s.index}" canal="{s.evidence.channel}" segment="{s.evidence.segment}"'
        f"{RELAYED if s.evidence.internal_author else ''}>\n{defuse(s.text)}\n</retour_client>"
        for s in shown
    )


def render_candidate(source: CandidateSource) -> str:
    """The request itself. Its title and description were written by a model from customer text (T4.2/T4.4):
    data, delimited like the rest."""
    description = f"\nDescription : {defuse(source.description)}" if source.description else ""
    return f"<candidat>\nTitre : {defuse(source.title)}{description}\n</candidat>"


def render_okrs(okrs: Sequence[Okr]) -> str:
    """The semester's OKRs, one line per objective with its key results (the canon, trusted)."""
    return "\n".join(
        f"- {o.id} « {o.objective} » : " + " ; ".join(f"{kr.id} {kr.text}" for kr in o.key_results)
        for o in okrs
    )


def plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n <= 1 else many}"


FLAG_TEXT: dict[Flag, str] = {
    "single_account_pressure": "la demande vient d'un seul compte, ou seulement de collègues de Cadenza",
    "suspicious_evidence_excluded": (
        "un retour qui contenait une instruction adressée à une IA a été écarté de tous les calculs"
    ),
    "weak_signal": "signal faible : la confiance est au plus bas",
    "no_evidence": "aucun retour retenu",
}
CONFIDENCE_TEXT = {"low": "basse", "medium": "moyenne", "high": "haute"}


def render_factors(
    score: FeatureScore,
    world: World,
    *,
    justification: str,
    flags: Sequence[Flag] = ("single_account_pressure", "weak_signal"),
) -> list[str]:
    """The factors of one scored item as fact lines (French, numbers formatted by code): Impact with the
    assess step's justification, Reach by segment, Confidence with its three criteria, then the `flags`
    raised among those asked for."""
    rules = world.strategy.scoring.confidence
    segments = world.company.segments
    scale = {s.level: s.label for s in world.strategy.scoring.impact_scale}
    by_segment = ", ".join(f"{segments[s].label} {n}" for s, n in score.reach.by_segment.items())
    reach = f"Portée : {plural(len(score.reach.accounts), 'compte', 'comptes')} ({by_segment})"
    if score.reach.weights is not None:
        reach += f", portée pondérée par la lentille stratégique {fr_number(score.reach.value)}"
    c = score.confidence
    lines = [
        f"Impact : {scale[score.impact.level]} ({fr_number(score.impact.value)}) : {defuse(justification)}",
        reach,
        f"Confiance : {CONFIDENCE_TEXT[c.level]} ({fr_number(c.value * 100, 0)} %) : "
        f"{plural(c.items, 'retour retenu', 'retours retenus')} (seuil {rules.min_items}), "
        f"{plural(len(c.channels), 'canal', 'canaux')} "
        f"(seuil {rules.min_channels}), accord des sentiments {fr_number(c.agreement * 100, 0)} % "
        f"(seuil {fr_number(rules.min_agreement * 100, 0)} %)",
    ]
    raised = [FLAG_TEXT[f] for f in score.flags if f in flags]
    if raised:
        lines.append("Signaux : " + " ; ".join(raised))
    return lines


# ── Numbers ─────────────────────────────────────────────────────────────────────────────────────────


def numbers_in(text: str) -> set[Decimal]:
    """Every figure in a text, as a value: « 1,5 % », "1.50" and "1.5" are one number."""
    return {Decimal(m.replace(",", ".")) for m in _NUMBER.findall(text)}


def invented_numbers(text: str, allowed: set[Decimal]) -> list[str]:
    """The figures of `text` that are not among `allowed`, as written, in order, once each."""
    seen: list[str] = []
    for m in _NUMBER.findall(text):
        if Decimal(m.replace(",", ".")) not in allowed and m not in seen:
            seen.append(m)
    return seen


def fr_number(x: float, digits: int = 2) -> str:
    """A number as a French text shows it: rounded, no trailing zeros, decimal comma (2.50 → « 2,5 »)."""
    text = f"{round(x, digits):.{digits}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text.replace(".", ",")


def check_citations(citations: Sequence[int], shown: int) -> list[int]:
    """The cited indices, deduplicated in order; `ValueError` (French, for the retry) on one not shown."""
    unknown = sorted({i for i in citations if not 1 <= i <= shown})
    if unknown:
        raise ValueError(
            f"citations {unknown} : il n'y a que les retours d'index 1 à {shown} ; "
            "cite uniquement l'index de retours reçus"
        )
    return list(dict.fromkeys(citations))


# ── One call per item ───────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Request[V: BaseModel]:
    key: str  # the candidate id
    messages: list[BaseMessage]
    check: Check[V]


@dataclass(frozen=True)
class CallReport:
    """One item's call, for the run log and the console."""

    key: str
    ok: bool
    attempts: int  # 1 = valid at once, 2 = after the retry (or invalid twice when not ok), 0 = replay
    seconds: float
    error: str = ""


@dataclass(frozen=True)
class Answers[V: BaseModel]:
    values: dict[str, V] = field(default_factory=dict)
    failed: dict[str, str] = field(default_factory=dict)  # key → error, after the retry
    calls: tuple[CallReport, ...] = ()
    stopped: str | None = None  # the provider became unreachable: later items were not asked


async def ask_each[V: BaseModel](
    router: LLMRouter,
    schema: type[V],
    requests: Sequence[Request[V]],
    on_call: Callable[[CallReport], None] | None = None,
) -> Answers[V]:
    """Each request in order, one call at a time, with its code check on the router's single retry."""
    values: dict[str, V] = {}
    failed: dict[str, str] = {}
    calls: list[CallReport] = []
    for request in requests:
        t0 = time.monotonic()
        try:
            result = await router.structured(schema, request.messages, check=request.check)
        except LLMUnavailable as e:
            return Answers(values, failed, tuple(calls), stopped=str(e))
        except LLMOutputError as e:
            report = CallReport(request.key, False, 2, time.monotonic() - t0, str(e))
            failed[request.key] = report.error
        else:
            report = CallReport(request.key, True, result.attempts, result.seconds)
            values[request.key] = result.value
        calls.append(report)
        if on_call is not None:
            on_call(report)
    return Answers(values, failed, tuple(calls))
