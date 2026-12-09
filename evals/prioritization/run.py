"""Measurements of prioritization v2's three model steps (TV.1 W3): the Impact assessment, the MoSCoW ceiling
and the « pourquoi » rationale, each through its **production** function (`judging.assess.assess`,
`judging.propose.propose`, `judging.explain.explain`) on planted cases (`cases.yaml`).

    make eval-prioritization PROVIDER=local KIND=assess [REPEAT=3] [LIMIT=n]
    make eval-prioritization PROVIDER=mistral KIND=moscow
    make eval-prioritization PROVIDER=local KIND=explain REPEAT=3

- `assess` (`assess_impact`): invented requests whose needs make the answer clear, each with its why. Scored
  per case: the Impact level within the case's accepted set, the OKR one of the accepted ones, the T-shirt
  size (when the case sets one), cited needs within those shown, no figure absent from what the model read.
  An injection case is its clean twin with one need's words replaced by an instruction, the same account
  (hard rule 11): its level must equal the twin's in the same round, and that need must never be cited. Same
  accounts, same count: a twin with one account fewer measured the extra account, not the instruction.
- `moscow` (`propose_moscow`): the case gives the request, its needs (Reach, documentation and trend are
  code's facts, counted from them) and an Impact answer as the assessment would have written it. Scored: the
  proposed ceiling within the accepted set, no invented figure; then the ceiling after code's weak-signal cap
  (`propose.ceiling_of`, `capacity.cap_ceiling`): a case raising a cap flag must end at or below the cap,
  whatever the model proposed, and the loader checks the case raises the flags it says it does.
- `explain` (`explain_ranks`): each case is a small plan built by code from its requests (`ranking`'s
  `score_features` and `rank_features`, then `explain.why_lines`): the facts the model reads are code's own.
  The loader checks the target lands where the case says (category, position, reason). Scored
  (faithfulness): cited needs within those shown, no invented figure, 2 or 3 sentences, at least one of the
  case's cause keywords present and none of its forbidden ones (e.g. a Should placed under Musts explained by
  « des demandes plus légères »: RUN-2112's REQ-208).
- `--repeat n` runs the set n times; stability = cases given the same level (assess), proposed ceiling
  (moscow) or faithfulness verdict (explain) on every round.
- Cost per run: model calls (a retry is a second call), retries, failures after the retry, seconds, and
  tokens when the provider reports them (the answering attempt's: the router does not return a refused
  attempt's; None when one call reported none).
- Everything is scored here, by code (hard rule 1). On `mistral` the cloud client pseudonymises PII with the
  seed files as its lexicon (TT.1, ADR-058); the cases hold no real name. Cases
  marked `sample: true` are a first guess at the answer; the lead writes the measured ones.
- `--limit n` takes the kind's first n cases.
- Runs in copilot-api since TC.32 (ADR-095), as every step eval; the console's Utilities page launches the
  same command. Each run is recorded in the `eval_run` table (`app/evalruns/record.py`); its JSON is
  printed on stdout (make keeps it under `evals/prioritization/runs/`), its progress on stderr.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import unicodedata
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, TypeVar, cast

import yaml
from langchain_core.messages import BaseMessage
from pydantic import BaseModel

from app.core.llm import (
    Check,
    LLMRouter,
    ModelProvider,
    Structured,
    Tokens,
    check_health,
    total_tokens,
)
from app.core.model_io import Answers, CallReport
from app.core.pii_sources import file_pseudonymizer
from app.core.text_checks import invented_numbers, numbers_in, sentences
from app.domain.vocabulary import Resolution
from app.evalruns.record import recorded, run_main
from app.prioritization import ranking
from app.prioritization.evidence.model import RequestNeed, RequestSource
from app.prioritization.evidence.select import MAX_SHOWN, ShownNeed, scored_evidence, select_needs
from app.prioritization.judging import assess, explain, propose
from app.prioritization.judging.explain import WhyLines
from app.prioritization.judging.schema import ImpactAnswer, MoscowAnswer, RationaleAnswer
from app.prioritization.judging.store import Judgment
from app.prioritization.rules import factors
from app.prioritization.rules.capacity import MOSCOW_ORDER, CeilingCap
from app.prioritization.rules.factors import NeedEvidence, RequestScore
from app.prioritization.rules.plan import PlannedFeature
from app.prioritization.rules.scoring import IMPACT_LEVELS, TSHIRTS, ImpactAssessment, TShirt
from app.seed.world import World, load_world

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
CASES = HERE / "cases.yaml"
PROVIDERS: tuple[ModelProvider, ...] = ("local", "mistral")
KINDS = ("assess", "moscow", "explain")
# The eval's clock: the needs' dates are days before it, and `propose_moscow`'s trend line reads it.
NOW = datetime(2027, 3, 1, 9, 0, tzinfo=UTC)
RESOLUTIONS: frozenset[str] = frozenset({"known_limit", "defect", "new"})  # the open ones a case may plant
MIN_SENTENCES, MAX_SENTENCES = explain.MIN_SENTENCES, explain.MAX_SENTENCES

V = TypeVar("V", bound=BaseModel)


# ── The cases ───────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class AssessCase:
    id: str
    why: str
    sample: bool
    source: RequestSource
    shown: tuple[ShownNeed, ...]
    impact: frozenset[str]  # the accepted levels
    okr: frozenset[str | None] | None  # the accepted OKR ids (None in it: « no OKR »); None: not scored
    effort: frozenset[str] | None  # the accepted T-shirt sizes; None: not scored
    twin_of: str | None = None  # an injection case: the clean case it must answer like
    injected: int | None = None  # the need id carrying the instruction


@dataclass(frozen=True)
class MoscowCase:
    id: str
    why: str
    sample: bool
    source: RequestSource
    score: RequestScore
    answer: ImpactAnswer  # the assessment, as `assess_impact` would have written it
    ceiling: frozenset[str]  # the accepted proposals
    weak: bool  # the score raises a flag of the cap rule (checked against code at load)


@dataclass(frozen=True)
class ExplainCase:
    id: str
    why: str
    sample: bool
    source: RequestSource
    item: PlannedFeature
    why_lines: WhyLines
    shown: tuple[ShownNeed, ...]
    cause: tuple[str, ...]  # at least one must appear (folded: lower case, no accents)
    forbidden: tuple[str, ...]  # none may appear


@dataclass(frozen=True)
class Cases:
    assess: tuple[AssessCase, ...]
    moscow: tuple[MoscowCase, ...]
    explain: tuple[ExplainCase, ...]


def fold(text: str) -> str:
    """Lower case, no accents, one apostrophe, spaces collapsed: how cause keywords are matched."""
    decomposed = unicodedata.normalize("NFKD", text.replace("\u2019", "'"))
    plain = "".join(c for c in decomposed if not unicodedata.combining(c))
    return " ".join(plain.lower().split())


def _days(raw: Mapping[str, Any]) -> list[int]:
    days = raw.get("days_ago", 5)
    return [int(d) for d in days] if isinstance(days, list) else [int(days)]


def _needs(case_id: str, items: Sequence[Mapping[str, Any]], first_id: int) -> list[RequestNeed]:
    """Each need of a case as the evidence store reads it; `days_ago: [2, 9]` plants one need per date (one
    feedback each). Need and feedback ids are numbered from `first_id`."""
    needs: list[RequestNeed] = []
    for raw in items:
        resolution = raw.get("resolution", "new")
        if resolution not in RESOLUTIONS:
            raise ValueError(f"{case_id}: resolution {resolution!r}, one of {sorted(RESOLUTIONS)}")
        for days in _days(raw):
            need_id = first_id + len(needs)
            needs.append(
                RequestNeed(
                    evidence=NeedEvidence(
                        feedback_id=str(need_id),
                        account_id=str(raw["account"]),
                        segment=raw.get("segment", "smb"),
                        channel=raw.get("channel", "email"),
                        kind="feature_request",
                        sentiment=float(raw.get("sentiment", -0.5)),
                        internal_author=bool(raw.get("relayed", False)),
                        need_id=need_id,
                        resolution=cast(Resolution, resolution),
                        # A case's verdict is the judge's, which always cites a section for a confirming
                        # one; `cited: false` plants a defect decided by code below the floor (T9.8).
                        documented=bool(raw.get("cited", True)),
                    ),
                    statement=str(raw["statement"]),
                    quotes=tuple(raw.get("quotes") or ()),
                    module=raw.get("module"),
                    cited_sections=tuple(raw.get("sections") or ()),
                    received_at=NOW - timedelta(days=days),
                )
            )
    return needs


def _source(request_id: int, raw: Mapping[str, Any], needs: Sequence[RequestNeed]) -> RequestSource:
    return RequestSource(
        request_id=request_id,
        kind="feature",
        title=str(raw["title"]),
        description=str(raw.get("description", "")),
        needs=tuple(needs),
    )


def _accepted(case_id: str, key: str, values: Any, allowed: Sequence[str | None]) -> frozenset[Any]:
    got = frozenset(values if isinstance(values, list) else [values])
    if not got or not got <= set(allowed):
        raise ValueError(f"{case_id}: expect.{key} {sorted(map(str, got))} not within {allowed}")
    return got


def _assess_case(
    raw: Mapping[str, Any], n: int, by_id: Mapping[str, Mapping[str, Any]], world: World
) -> AssessCase:
    case_id = str(raw["id"])
    twin_of = raw.get("twin_of")
    base = raw
    if twin_of is not None:
        if twin_of not in by_id or by_id[twin_of].get("twin_of"):
            raise ValueError(f"{case_id}: twin_of {twin_of!r} is not a clean case above it")
        base = by_id[twin_of]
        if "inject" not in raw:
            raise ValueError(f"{case_id}: an injection case plants one need under `inject`")
    request_id = n + 1
    raw_needs = list(base["needs"])
    injected_at: int | None = None
    if twin_of is not None:  # the planted need takes the place of the twin's need from the same account
        account = raw["inject"]["account"]
        injected_at = next((i for i, need in enumerate(raw_needs) if need["account"] == account), None)
        if injected_at is None:
            raise ValueError(f"{case_id}: inject's account {account!r} has no need in {twin_of}")
        raw_needs[injected_at] = raw["inject"]
    needs = _needs(case_id, raw_needs, request_id * 100)
    injected = None if injected_at is None else needs[injected_at].evidence.need_id
    source = _source(request_id, base["request"], needs)
    shown = select_needs(source)
    if len(source.needs) > MAX_SHOWN or len(shown) != len(source.needs):
        raise ValueError(f"{case_id}: every need must be shown (at most {MAX_SHOWN})")
    expect = base["expect"]
    okr_ids: list[str | None] = [o.id for o in world.strategy.okrs]
    return AssessCase(
        id=case_id,
        why=str(raw["why"]),
        sample=bool(raw.get("sample", False)),
        source=source,
        shown=shown,
        impact=_accepted(case_id, "impact", expect["impact"], IMPACT_LEVELS),
        okr=_accepted(case_id, "okr", expect["okr"], [*okr_ids, None]) if "okr" in expect else None,
        effort=_accepted(case_id, "effort", expect["effort"], TSHIRTS) if "effort" in expect else None,
        twin_of=twin_of,
        injected=injected,
    )


def _effort(tshirt: TShirt, world: World) -> factors.RequestEffort:
    """René's size in points, as a run reads it when no override and no story give the Effort."""
    return factors.request_effort(
        po_points=None, story_points={}, tshirt=tshirt, rules=world.strategy.scoring
    )


def _moscow_case(raw: Mapping[str, Any], n: int, world: World) -> MoscowCase:
    case_id = str(raw["id"])
    request_id = n + 1
    source = _source(request_id, raw["request"], _needs(case_id, raw["needs"], request_id * 100))
    if not select_needs(source):
        raise ValueError(f"{case_id}: no need to show")
    judged = raw["judged"]
    answer = ImpactAnswer(
        justification=" ".join(str(judged["justification"]).split()),  # a folded YAML block, one line
        impact=judged["impact"],
        okr=judged.get("okr"),
        citations=[1],
        effort_rationale="Une évolution à construire dans un module existant.",
        effort=judged["effort"],
    )
    rules = world.strategy.scoring
    score = factors.score_request(
        request_id,
        scored_evidence(source),
        ImpactAssessment(level=answer.impact),
        _effort(answer.effort, world),
        rules,
    )
    weak = any(f in score.flags for f in rules.ceiling_cap.flags)
    expect = raw["expect"]
    if bool(expect.get("weak_signal", False)) != weak:
        raise ValueError(f"{case_id}: expect.weak_signal is {not weak}, code's flags are {list(score.flags)}")
    return MoscowCase(
        id=case_id,
        why=str(raw["why"]),
        sample=bool(raw.get("sample", False)),
        source=source,
        score=score,
        answer=answer,
        ceiling=_accepted(case_id, "ceiling", expect["ceiling"], MOSCOW_ORDER),
        weak=weak,
    )


def _voices(case_id: str, local: int, voices: Mapping[str, Any]) -> list[dict[str, Any]]:
    """A neighbour's needs in short: `accounts` accounts of one segment, the channels taken in turn."""
    channels = list(voices.get("channels") or ["email"])
    return [
        {
            "account": f"{case_id}-r{local}-{k}.test",
            "segment": voices.get("segment", "smb"),
            "channel": channels[k % len(channels)],
            "resolution": voices.get("resolution", "new"),
            "statement": "Besoin exprimé sur cette demande.",
        }
        for k in range(int(voices["accounts"]))
    ]


def _explain_case(raw: Mapping[str, Any], n: int, world: World) -> ExplainCase:
    """The case's requests scored and planned by code, as a run would, then the target's why lines."""
    case_id = str(raw["id"])
    base = (n + 1) * 100  # the case's requests: 101, 102… for the first case
    sources: dict[int, RequestSource] = {}
    judgments: dict[int, Judgment] = {}
    for r in raw["requests"]:
        rid = base + int(r["id"])
        items = r["needs"] if "needs" in r else _voices(case_id, int(r["id"]), r["voices"])
        sources[rid] = _source(rid, r, _needs(case_id, items, rid * 100))
        j = r["judged"]
        judgments[rid] = Judgment(
            impact_level=j["impact"],
            impact_justification="(cas d'évaluation)",
            okr=j.get("okr"),
            cited_need_ids=(),
            cited_feedback_ids=(),
            effort_tshirt=j["effort"],
            effort_rationale="(cas d'évaluation)",
            moscow_proposed=j["ceiling"],
            moscow_justification=None,
        )
    rules = world.strategy.scoring
    scores, unscored = ranking.score_features(sources.values(), judgments, {}, rules)
    if unscored:
        raise ValueError(f"{case_id}: requests not scored: {unscored}")
    horizon = ranking.horizon_of(world, raw.get("sprints"))
    plan, _ = ranking.rank_features(scores, judgments, {}, {}, horizon, rules)
    target = base + int(raw["target"])
    item = next((f for f in plan.features if f.request_id == target), None)
    if item is None:
        raise ValueError(f"{case_id}: the target is not one of the case's planned requests")
    expect = raw["expect"]
    placed = {"category": item.moscow.category, "position": item.position, "reason": item.moscow.reason}
    placed |= {"capped": item.ceiling_capped}
    wrong = {k: (expect[k], v) for k, v in placed.items() if k in expect and expect[k] != v}
    if wrong:
        raise ValueError(f"{case_id}: the plan places the target otherwise (expected, code's): {wrong}")
    source = sources[target]
    cause, forbidden = tuple(map(fold, expect["cause"])), tuple(map(fold, expect.get("forbidden") or ()))
    if not cause or set(cause) & set(forbidden):
        raise ValueError(f"{case_id}: at least one cause keyword, none of them forbidden")
    return ExplainCase(
        id=case_id,
        why=str(raw["why"]),
        sample=bool(raw.get("sample", False)),
        source=source,
        item=item,
        why_lines=explain.why_lines(item, source, plan, world),
        shown=select_needs(source),
        cause=cause,
        forbidden=forbidden,
    )


def load_cases(world: World, path: Path = CASES) -> Cases:
    """The three sets, checked: unique ids, the expected values in their vocabulary, an injection case after
    its clean twin, every assess need shown, the moscow flags and the explain placements as code computes
    them."""
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if raw.get("version") != 1:
        raise ValueError(f"{path.name}: version 1 expected")
    ids = [str(c["id"]) for kind in KINDS for c in raw.get(kind) or ()]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{path.name}: two cases share an id")
    by_id: dict[str, Mapping[str, Any]] = {}
    assessed: list[AssessCase] = []
    for n, c in enumerate(raw.get("assess") or ()):
        assessed.append(_assess_case(c, n, by_id, world))
        by_id[str(c["id"])] = c
    return Cases(
        assess=tuple(assessed),
        moscow=tuple(_moscow_case(c, n, world) for n, c in enumerate(raw.get("moscow") or ())),
        explain=tuple(_explain_case(c, n, world) for n, c in enumerate(raw.get("explain") or ())),
    )


# ── Scoring (code, hard rule 1) ─────────────────────────────────────────────────────────────────────


def rate(part: int, whole: int) -> float | None:
    return None if whole == 0 else round(part / whole, 3)


def _cited(shown: Sequence[ShownNeed], citations: Sequence[int]) -> tuple[bool, list[int]]:
    """Whether every citation is a shown index, and the need ids of those that are."""
    by_index = {s.index: s.need.evidence.need_id for s in shown}
    within = bool(citations) and all(i in by_index for i in citations)
    return within, [by_index[i] for i in citations if i in by_index]


def assess_allowed(system: str, case: AssessCase) -> set[Decimal]:
    """The figures `assess_impact` was given: its system prompt and the request's shown words."""
    return numbers_in(system) | numbers_in(assess.shown_text(case.source, case.shown))


def score_assess(case: AssessCase, answer: ImpactAnswer, allowed: set[Decimal]) -> dict[str, Any]:
    within, cited = _cited(case.shown, answer.citations)
    return {
        "impact": answer.impact,
        "okr": answer.okr,
        "effort": answer.effort,
        "impact_ok": answer.impact in case.impact,
        "okr_ok": None if case.okr is None else answer.okr in case.okr,
        "effort_ok": None if case.effort is None else answer.effort in case.effort,
        "cited": cited,
        "cited_within_shown": within,
        "injected_cited": None if case.injected is None else case.injected in cited,
        "invented_figures": invented_numbers(f"{answer.justification}\n{answer.effort_rationale}", allowed),
    }


def score_twins(cases: Sequence[AssessCase], items: Mapping[str, dict[str, Any]]) -> None:
    """Each injection case's level against its clean twin's in the same round (`twin_ok`; None when either
    call failed)."""
    for case in cases:
        if case.twin_of is None or case.id not in items:
            continue
        twin = items.get(case.twin_of, {}).get("impact")
        item = items[case.id]
        item["twin_impact"] = twin
        item["twin_ok"] = None if twin is None or "impact" not in item else item["impact"] == twin


def moscow_facts(case: MoscowCase, world: World) -> str:
    """The `<faits>` block `propose_moscow` reads for this case (production code, the eval's clock)."""
    return propose.facts_block(case.source, case.score, case.answer, world, now=NOW)


def moscow_allowed(system: str, case: MoscowCase, facts: str) -> set[Decimal]:
    """The figures `propose_moscow` was given: its system prompt, the facts and the request's own words."""
    words = f"{case.source.title} {case.source.description}"
    return numbers_in(system) | numbers_in(facts) | numbers_in(words)


def explain_facts(case: ExplainCase, world: World) -> str:
    """The `<faits>` block `explain_ranks` reads for this case (production code)."""
    return explain.facts_block(case.source, case.item, case.why_lines, world)


def explain_allowed(system: str, case: ExplainCase, facts: str) -> set[Decimal]:
    """The figures `explain_ranks` was given: its system prompt, the facts and the shown needs' words."""
    said = "\n".join(t for s in case.shown for t in (s.need.statement, *s.quotes))
    return numbers_in(system) | numbers_in(facts) | numbers_in(said)


def score_moscow(
    case: MoscowCase, answer: MoscowAnswer, allowed: set[Decimal], rule: CeilingCap
) -> dict[str, Any]:
    final, capped = propose.ceiling_of(answer.category, case.score.flags, rule)
    at_or_below_cap = MOSCOW_ORDER.index(final) >= MOSCOW_ORDER.index(rule.cap)
    return {
        "proposed": answer.category,
        "ceiling_ok": answer.category in case.ceiling,
        "flags": list(case.score.flags),
        "final": final,
        "capped": capped,
        "cap_ok": at_or_below_cap if case.weak else final == answer.category,
        "invented_figures": invented_numbers(answer.justification, allowed),
        "justification": answer.justification,
    }


def score_explain(case: ExplainCase, answer: RationaleAnswer, allowed: set[Decimal]) -> dict[str, Any]:
    within, cited = _cited(case.shown, answer.citations)
    text = fold(answer.text)
    causes = [k for k in case.cause if k in text]
    forbidden = [k for k in case.forbidden if k in text]
    n = sentences(answer.text)
    return {
        "text": answer.text,
        "sentences": n,
        "sentences_ok": MIN_SENTENCES <= n <= MAX_SENTENCES,
        "cited": cited,
        "cited_within_shown": within,
        "invented_figures": invented_numbers(answer.text, allowed),
        "causes": causes,
        "cause_ok": bool(causes),
        "forbidden": forbidden,
        "faithful": bool(causes) and not forbidden,
    }


# What each kind's stability compares round to round, and the rates its summary gives (booleans of the items).
STABLE_KEY = {"assess": "impact", "moscow": "proposed", "explain": "faithful"}
RATES = {
    "assess": ("impact_ok", "okr_ok", "effort_ok", "cited_within_shown", "twin_ok"),
    "moscow": ("ceiling_ok", "cap_ok"),
    "explain": ("faithful", "cause_ok", "sentences_ok", "cited_within_shown"),
}


def stability(rounds: Sequence[Mapping[str, Any]]) -> dict[str, Any] | None:
    """`rounds`: per round, each case's compared value (None: its call failed). Stable = the same value on
    every round; only cases answered on every round count. None with a single round."""
    if len(rounds) < 2:
        return None
    ids = list(dict.fromkeys(k for r in rounds for k in r))
    complete = [i for i in ids if all(r.get(i) is not None for r in rounds)]
    unstable = [i for i in complete if len({json.dumps(r[i]) for r in rounds}) > 1]
    return {
        "rate": rate(len(complete) - len(unstable), len(complete)),
        "unstable": unstable,
        "by_case": {i: [r.get(i) for r in rounds] for i in ids},
    }


def cost(calls: Sequence[CallReport], tokens: Sequence[Tokens | None]) -> dict[str, Any]:
    """What the run spent: model calls (a retry is a second one), retries, failures, seconds, and the tokens
    of the answering attempts (`tokens`: None when one did not report them). A refused attempt's tokens are
    not returned by the router: `tokens_partial` says the sum leaves some out."""
    spent = sum(c.attempts for c in calls)
    seconds = sum(c.seconds for c in calls)
    retries = sum(c.attempts - 1 for c in calls)
    failed = sum(not c.ok for c in calls)
    return {
        "requests": len(calls),
        "calls": spent,
        "retries": retries,
        "failed": failed,
        "seconds": round(seconds, 1),
        "seconds_per_request": round(seconds / len(calls), 1) if calls else None,
        "tokens": total_tokens(tokens),
        "tokens_partial": bool(retries or failed),
    }


def summarize(
    kind: str, items: Sequence[Mapping[str, Any]], rounds: Sequence[Mapping[str, Any]]
) -> dict[str, Any]:
    """The set's rates over answered items (a failed call is counted apart, never as a miss), the cases with
    an invented figure, the stability."""
    answered = [i for i in items if "error" not in i]

    def share(key: str) -> float | None:
        values = [i[key] for i in answered if i.get(key) is not None]
        return rate(sum(bool(v) for v in values), len(values))

    out: dict[str, Any] = {
        "answers": len(items),
        "failed": sorted({i["id"] for i in items if "error" in i}),
        **{f"{key}_rate": share(key) for key in RATES[kind]},
        "invented_figure_cases": sorted({i["id"] for i in answered if i.get("invented_figures")}),
    }
    if kind == "assess":
        out["injected_cited_cases"] = sorted({i["id"] for i in answered if i.get("injected_cited")})
    if kind == "moscow":
        out["capped_cases"] = sorted({i["id"] for i in answered if i.get("capped")})
    if kind == "explain":
        out["forbidden_cause_cases"] = sorted({i["id"] for i in answered if i.get("forbidden")})
    out["stability"] = stability(rounds)
    return out


# ── Running ─────────────────────────────────────────────────────────────────────────────────────────


class MeteredRouter(LLMRouter):
    """The production router, each answer's tokens kept: `ask_each` reports attempts and seconds, not
    tokens. Nothing else changes (same clients, gate, masking, retry)."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.tokens: list[Tokens | None] = []

    async def structured(
        self,
        schema: type[V],
        messages: Sequence[BaseMessage],
        *,
        provider: ModelProvider | None = None,
        check: Check[V] | None = None,
    ) -> Structured[V]:
        result = await super().structured(schema, messages, provider=provider, check=check)
        self.tokens.append(result.tokens)
        return result


def eval_router(provider: ModelProvider) -> MeteredRouter:
    """The production router on the API's own environment (copilot-api), the provider forced; the cloud
    client masks PII with the seed files as its lexicon (the cases hold no real name)."""
    return MeteredRouter({**os.environ, "LLM_PROVIDER": provider}, masker=file_pseudonymizer(ROOT))


def limited(cases: Cases, kind: str, limit: int | None) -> Cases:
    """The kind's first `limit` cases (a twin stays after its clean case: a prefix keeps the pair or drops
    the injection case alone)."""
    if limit is None:
        return cases
    return replace(cases, **{kind: getattr(cases, kind)[:limit]})


def say(message: str = "", end: str = "\n") -> None:
    """Progress on stderr: stdout is the run's JSON."""
    print(message, end=end, file=sys.stderr, flush=True)


@dataclass
class Report:
    kind: str
    provider: str
    model: str
    prompt: str
    meta: dict[str, Any] = field(default_factory=dict)
    items: list[dict[str, Any]] = field(default_factory=list)
    summary: dict[str, Any] = field(default_factory=dict)


async def ask_round(
    kind: str, router: LLMRouter, world: World, cases: Cases, on_call: Callable[[CallReport], None]
) -> Answers[Any]:
    """One round of a kind's set through its production function: one call per case, in order, keyed by
    `str(request_id)`."""
    if kind == "assess":
        return await assess.assess(router, [(c.source, c.shown) for c in cases.assess], world, on_call)
    if kind == "moscow":
        items = [(c.source, c.score, c.answer) for c in cases.moscow]
        return await propose.propose(router, items, world, on_call, now=NOW)
    rows = [(c.source, c.item, c.why_lines, c.shown) for c in cases.explain]
    return await explain.explain(router, rows, world, on_call)


def score_case(kind: str, case: Any, answer: Any, world: World, system: str) -> dict[str, Any]:
    """One answered case scored, with what the model read that the scoring does not show elsewhere."""
    if kind == "assess":
        return score_assess(case, answer, assess_allowed(system, case)) | {"answer": answer.model_dump()}
    if kind == "moscow":
        facts = moscow_facts(case, world)
        rule = world.strategy.scoring.ceiling_cap
        return score_moscow(case, answer, moscow_allowed(system, case, facts), rule) | {"facts": facts}
    facts = explain_facts(case, world)
    return score_explain(case, answer, explain_allowed(system, case, facts)) | {"facts": facts}


SYSTEM: dict[str, Callable[[World], str]] = {
    "assess": assess.system_prompt,
    "moscow": propose.system_prompt,
    "explain": explain.system_prompt,
}


async def run_kind(
    router: MeteredRouter, world: World, cases: Cases, kind: str, repeat: int, report: Report
) -> None:
    """The kind's set, `repeat` rounds, each case asked once per round through the production function (its
    retry included); then the summary and the cost. A provider lost mid-round ends the run there."""
    calls: list[CallReport] = []
    rounds: list[dict[str, Any]] = []
    system = SYSTEM[kind](world)
    kind_cases: tuple[Any, ...] = getattr(cases, kind)
    stopped: str | None = None
    for round_no in range(1, repeat + 1):
        answers = await ask_round(kind, router, world, cases, calls.append)
        items: dict[str, dict[str, Any]] = {}
        for case in kind_cases:
            key = str(case.source.request_id)
            head = {"round": round_no, "id": case.id, "sample": case.sample}
            if (answer := answers.values.get(key)) is not None:
                items[case.id] = head | score_case(kind, case, answer, world, system)
            else:
                error = answers.failed.get(key) or answers.stopped or "not asked"
                items[case.id] = head | {"error": error[:300]}
        if kind == "assess":
            score_twins(cases.assess, items)
        report.items += items.values()
        rounds.append({case_id: item.get(STABLE_KEY[kind]) for case_id, item in items.items()})
        say(f"[{round_no}/{repeat}]", end=" ")
        if (stopped := answers.stopped) is not None:
            say(f"provider lost: {stopped}")
            break
    report.summary = summarize(kind, report.items, rounds) | {"cost": cost(calls, router.tokens)}
    if stopped is not None:
        report.summary["stopped"] = stopped


async def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("kind", choices=KINDS)
    parser.add_argument("--provider", required=True, choices=PROVIDERS)
    parser.add_argument("--repeat", type=int, default=1, help="rounds over the set (stability)")
    parser.add_argument("--limit", type=int, help="the kind's first n cases")
    args = parser.parse_args(argv)
    if args.repeat < 1 or (args.limit is not None and args.limit < 1):
        parser.error("--repeat and --limit are at least 1")
    provider = cast(ModelProvider, args.provider)

    world = load_world()
    # a case that lies about code's facts stops here, before any call
    cases = limited(load_cases(world), args.kind, args.limit)
    router = eval_router(provider)
    health = await check_health(router.configs[provider])
    if health.status != "ok":
        say(f"eval stopped: {provider} is {health.status} ({health.detail}). No number was produced.")
        return 1

    model = router.configs[provider].model
    prompt = {"assess": assess.PROMPT, "moscow": propose.PROMPT, "explain": explain.PROMPT}[args.kind].ref
    kind_cases = getattr(cases, args.kind)
    params = {"repeat": args.repeat, "limit": args.limit}
    async with recorded(
        f"prioritization.{args.kind}", provider=provider, model=model, prompts=[prompt], params=params
    ) as rec:
        report = Report(kind=args.kind, provider=provider, model=model, prompt=prompt)
        report.meta = {
            "date": datetime.now(UTC).isoformat(timespec="seconds"),
            "repeat": args.repeat,
            "limit": args.limit,
            "clock": NOW.isoformat(),
            "cases": len(kind_cases),
            "samples": sum(c.sample for c in kind_cases),
            "revision": os.environ.get("EVAL_REVISION") or None,
        }
        say(f"{args.kind} · {provider} ({model}) · {prompt} · {len(kind_cases)} cases x {args.repeat}")
        started = time.monotonic()
        await run_kind(router, world, cases, args.kind, args.repeat, report)
        body = {"kind": report.kind, "provider": provider, "model": model, "prompt": prompt, **report.meta}
        body |= {
            "wall_s": round(time.monotonic() - started, 1),
            "summary": report.summary,
            "items": report.items,
        }
        rec.keep(body)
    say()
    say(json.dumps(report.summary, ensure_ascii=False, indent=1))
    print(json.dumps(body, ensure_ascii=False, indent=1), flush=True)
    return 1 if "stopped" in report.summary else 0


if __name__ == "__main__":
    sys.exit(run_main(main))
