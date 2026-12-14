"""The `write_requests` step's model call (prompt `write_requests` v5). Lane Q.

One call per group, one at a time (the local server's gate). The model reads **all** the group's distinct
statements (v2's « écris celle qui revient le plus » removed: it is what lost SMS and Asana), in buckets of
near-identical needs (`group.buckets_of`): a cohesive group is one bucket, so one request; a low-cohesion
group is several, and the model says which buckets are one capability and which are several (1 to 4
requests). Each bucket shows its distinct statements, the canon module, and at most `MAX_QUOTES` verbatim
quotes of the needs closest to its centre.

Code checks what a schema cannot (hard rule 2), on the router's single retry with the problems fed back:
- the partition (`model.partition_problems`): every bucket in exactly one request, no unknown key;
- a title of its own: not a saved request's, not one written earlier in the run, not twice in the plan;
- no figure absent from what the model read (`core/text_checks.invented_numbers`): counts are code's.

Still wrong after the retry (plan §13): when the last answer's text is sound, code completes its partition (an
unknown or doubled key dropped, a bucket left out joins the request of the group whose centroid is nearest,
the request marked `recovered`); otherwise the group is one request written by code (title: the statement
closest to the group's centre), recorded in `failed`. Never singletons from a failure. Either way the run
records it (`repaired`, `failed`, and the ids of the requests code completed in the run's `recovered`).

A flagged feedback's statements and quotes never reach the prompt (rule 11): its needs are placed by code in
the written request nearest to them; a group of flagged needs only makes no request. Statements are model text
written from customer words: delimited and defused like customer text.
"""

import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

import numpy as np
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage

from app.analysis.reading.check import statement_key
from app.analysis.requests.group import buckets_of, distinct_statements
from app.analysis.requests.model import (
    Bucket,
    NeedGroup,
    OpenNeed,
    PlannedRequest,
    RequestPlan,
    WrittenRequest,
    partition_problems,
    unit_mean,
)
from app.core.llm import LLMOutputError, LLMRouter, LLMUnavailable, limit_of
from app.core.model_io import UNWATCHED, CallReport, Watch, defuse
from app.core.prompts import load_prompt
from app.core.text_checks import invented_numbers, numbers_in
from app.domain.clustering import representatives

PROMPT = load_prompt("write_requests")

MAX_STATEMENTS = 8  # distinct statements shown per bucket: past that they repeat each other in other words
MAX_QUOTES = 2  # verbatim quotes per bucket, from the needs closest to its centre
QUOTE_CHARS = 300
CODE_TITLE_CHARS = 120  # `PlannedRequest.title`'s bound, for a title written by code
CODE_STATEMENTS = 5  # statements listed in a description written by code


@dataclass(frozen=True)
class Writing:
    written: tuple[WrittenRequest, ...] = ()
    partitioned: tuple[str, ...] = ()  # group keys shown in several buckets
    repaired: dict[str, str] = field(
        default_factory=dict
    )  # group key → error: its partition completed by code
    failed: dict[str, str] = field(default_factory=dict)  # group key → error: one request written by code
    flagged_only: tuple[str, ...] = ()  # groups of flagged needs only: no request, the needs stay open
    calls: tuple[CallReport, ...] = ()
    stopped: str | None = None  # the provider became unreachable: the groups not written stay open
    stopped_limit: dict[str, Any] | None = (
        None  # the provider's limit when that is why (`limits.limit_view`, rev 3)
    )


# ── What the model reads ────────────────────────────────────────────────────────────────────────────


def _needs(group: NeedGroup, ids: Sequence[int]) -> list[OpenNeed]:
    wanted = set(ids)
    return [n for n in group.needs if n.id in wanted]


def quotes_of(needs: Sequence[OpenNeed], limit: int = MAX_QUOTES) -> list[str]:
    """The first quote of the needs closest to their centre (ties: need id), each once, never a flagged
    one's."""
    shown = [n for n in needs if not n.suspicious]
    if not shown:
        return []
    centre = unit_mean([n.vector for n in shown])
    picked = representatives([str(n.id) for n in shown], [n.vector for n in shown], centre, len(shown))
    by_id = {str(n.id): n for n in shown}
    quotes: list[str] = []
    for i in picked:
        quote = by_id[i].quotes[0][:QUOTE_CHARS] if by_id[i].quotes else ""
        if quote and quote not in quotes:
            quotes.append(quote)
        if len(quotes) == limit:
            break
    return quotes


def render_group(group: NeedGroup, buckets: Sequence[Bucket]) -> str:
    """The group as delimited data: its kind, then each bucket under its key with its modules, its distinct
    statements and a few quotes."""
    kind = "bug" if group.kind == "bug" else "demande de fonctionnalité"
    lines = [f"Type : {kind}"]
    for bucket in buckets:
        needs = _needs(group, bucket.need_ids)
        modules = sorted({n.module for n in needs if n.module})
        lines.append("")
        lines.append(f"[{bucket.key}]" + (f" Module : {', '.join(modules)}" if modules else ""))
        lines += [f"- {defuse(s)}" for s in bucket.statements[:MAX_STATEMENTS]]
        lines += [f"  « {defuse(q)} »" for q in quotes_of(needs)]
    return "<groupe>\n" + "\n".join(lines) + "\n</groupe>"


def messages_for(group: NeedGroup, buckets: Sequence[Bucket]) -> list[BaseMessage]:
    return [
        SystemMessage(PROMPT.render_system()),
        HumanMessage(PROMPT.render_user(groupe=render_group(group, buckets))),
    ]


def shown_text(group: NeedGroup, buckets: Sequence[Bucket]) -> str:
    """The words the model read (statements and quotes, not the keys): the figures it may write."""
    parts: list[str] = []
    for bucket in buckets:
        parts += bucket.statements[:MAX_STATEMENTS]
        parts += quotes_of(_needs(group, bucket.need_ids))
    return "\n".join(parts)


# ── The code check ──────────────────────────────────────────────────────────────────────────────────


def _clean(plan: RequestPlan) -> RequestPlan:
    return RequestPlan(
        requests=[
            PlannedRequest(
                title=r.title.strip().strip(".«»\"' "),
                description=r.description.strip(),
                buckets=[k.strip() for k in r.buckets],
            )
            for r in plan.requests
        ]
    )


def text_problems(plan: RequestPlan, taken: set[str], allowed: set[Decimal]) -> list[str]:
    """A title another request already has (saved, earlier in the run, or twice here), a figure absent from
    what the model read; in French, for the retry."""
    problems = []
    keys = [statement_key(r.title) for r in plan.requests]
    for r, key in zip(plan.requests, keys, strict=True):
        if key in taken or keys.count(key) > 1:
            problems.append(
                f"le titre « {r.title} » est déjà celui d'une autre demande : nomme ce qui la distingue"
            )
    figures: list[str] = []
    for r in plan.requests:
        figures += [f for f in invented_numbers(f"{r.title} {r.description}", allowed) if f not in figures]
    if figures:
        problems.append(
            f"chiffres absents des besoins : {', '.join(figures)} ; n'écris aucun chiffre sur la demande "
            "(le code les calcule)"
        )
    return problems


def checked_plan(
    keys: tuple[str, ...], taken: set[str], allowed: set[Decimal], answers: list[RequestPlan]
) -> Callable[[RequestPlan], RequestPlan]:
    """The router's check: a partition with titles of their own and no invented figure. Every answer that
    passed the schema is kept in `answers`, so code can complete the last one if the retry fails too."""

    def check(plan: RequestPlan) -> RequestPlan:
        plan = _clean(plan)
        answers.append(plan)
        if problems := partition_problems(plan, keys) + text_problems(plan, taken, allowed):
            raise ValueError(" ; ".join(problems))
        return plan

    return check


# ── From an answer to requests ──────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Part:
    """One request of a plan: its text, its buckets, and whether code added one."""

    title: str
    description: str
    buckets: tuple[str, ...]
    recovered: bool = False


def _cosine(a: Sequence[float], b: Sequence[float]) -> float:
    return float(np.dot(unit_mean([a]), unit_mean([b])))


def _nearest(vector: Sequence[float], centres: Sequence[Sequence[float]]) -> int:
    """The index of the centre most similar to `vector` (ties: the lowest index)."""
    scores = [_cosine(vector, c) for c in centres]
    return max(range(len(centres)), key=lambda k: (scores[k], -k))


def completed(plan: RequestPlan, group: NeedGroup, buckets: Sequence[Bucket]) -> list[Part]:
    """The plan made a partition by code: a key unknown or seen before dropped, a request left without a
    bucket dropped, a bucket left out joining the request whose buckets' centre is nearest (`recovered`).
    Empty when no request keeps a bucket."""
    by_key = {b.key: b for b in buckets}
    seen: set[str] = set()
    parts: list[Part] = []
    for r in plan.requests:
        mine = tuple(dict.fromkeys(k for k in r.buckets if k in by_key and k not in seen))
        seen |= set(mine)
        if mine:
            parts.append(Part(r.title, r.description, mine))
    if not parts:
        return []

    def centre(keys: Sequence[str]) -> list[float]:
        return unit_mean([n.vector for k in keys for n in _needs(group, by_key[k].need_ids)])

    for bucket in buckets:
        if bucket.key in seen:
            continue
        k = _nearest(centre([bucket.key]), [centre(p.buckets) for p in parts])
        parts[k] = Part(parts[k].title, parts[k].description, (*parts[k].buckets, bucket.key), True)
    return parts


def by_code(group: NeedGroup, buckets: Sequence[Bucket]) -> Part:
    """The group as one request written by code: the statement closest to its centre as the title, its
    distinct statements as the description."""
    shown = [n for n in group.needs if not n.suspicious]
    [closest] = representatives([str(n.id) for n in shown], [n.vector for n in shown], group.centroid, 1)
    title = next(n.statement for n in shown if str(n.id) == closest).strip()[:CODE_TITLE_CHARS]
    statements = distinct_statements(shown)[:CODE_STATEMENTS]
    description = "Besoins exprimés : " + " ; ".join(f"« {s} »" for s in statements) + "."
    return Part(title, description, tuple(b.key for b in buckets), recovered=True)


def requests_of(
    group: NeedGroup, buckets: Sequence[Bucket], parts: Sequence[Part]
) -> tuple[WrittenRequest, ...]:
    """Each part with its needs: its buckets' needs, plus each flagged need placed by code in the part
    nearest to it. Key: the group's, or `<group key>/<n>` when the group gave several requests."""
    by_key = {b.key: b for b in buckets}
    members = [[n for k in p.buckets for n in _needs(group, by_key[k].need_ids)] for p in parts]
    centres = [unit_mean([n.vector for n in m]) for m in members]
    for flagged in (n for n in group.needs if n.suspicious):
        members[_nearest(flagged.vector, centres)].append(flagged)
    single = len(parts) == 1
    return tuple(
        WrittenRequest(
            key=group.key if single else f"{group.key}/{k}",
            kind=group.kind,
            title=p.title,
            description=p.description,
            need_ids=tuple(sorted(n.id for n in m)),
            centroid=unit_mean([n.vector for n in m]),
            recovered=p.recovered,
        )
        for k, (p, m) in enumerate(zip(parts, members, strict=True), start=1)
    )


# ── The step ────────────────────────────────────────────────────────────────────────────────────────


async def write_requests(
    router: LLMRouter,
    groups: Sequence[NeedGroup],
    *,
    taken_titles: Sequence[str] = (),
    on_call: Callable[[CallReport], None] | None = None,
    watch: Watch[NeedGroup, tuple[WrittenRequest, ...]] = UNWATCHED,
) -> Writing:
    """One call per group with something to show, in order; an unreachable provider stops at once and keeps
    what is written. `watch` is told each group shown to the model, and the requests written from it (by the
    model, or by code after the retry)."""
    taken = {statement_key(t) for t in taken_titles}
    written: list[WrittenRequest] = []
    partitioned: list[str] = []
    repaired: dict[str, str] = {}
    failed: dict[str, str] = {}
    flagged_only: list[str] = []
    calls: list[CallReport] = []

    def writing(stopped: str | None = None, stopped_limit: dict[str, Any] | None = None) -> Writing:
        return Writing(
            tuple(written),
            tuple(partitioned),
            repaired,
            failed,
            tuple(flagged_only),
            tuple(calls),
            stopped,
            stopped_limit,
        )

    for group in groups:
        buckets = buckets_of(group)
        if not buckets:
            flagged_only.append(group.key)
            continue
        watch.began(group)
        allowed = numbers_in(shown_text(group, buckets))
        answers: list[RequestPlan] = []
        check = checked_plan(tuple(b.key for b in buckets), taken, allowed, answers)
        t0 = time.monotonic()
        try:
            result = await router.structured(RequestPlan, messages_for(group, buckets), check=check)
        except LLMUnavailable as e:
            return writing(stopped=str(e), stopped_limit=limit_of(e))
        except LLMOutputError as e:
            report = CallReport(group.key, False, 2, time.monotonic() - t0, str(e))
            last = answers[-1] if answers else None  # the last answer that passed the schema
            if last is not None and not text_problems(last, taken, allowed):
                parts = completed(last, group, buckets)
            else:
                parts = []
            if parts:
                repaired[group.key] = report.error
            else:
                parts = [by_code(group, buckets)]
                failed[group.key] = report.error
        else:
            report = CallReport(group.key, True, result.attempts, result.seconds)
            parts = [Part(r.title, r.description, tuple(r.buckets)) for r in result.value.requests]
        if len(buckets) > 1:
            partitioned.append(group.key)
        requests = requests_of(group, buckets, parts)
        taken |= {statement_key(r.title) for r in requests}
        written += requests
        watch.ended(group, requests)
        calls.append(report)
        if on_call is not None:
            on_call(report)
    return writing()
