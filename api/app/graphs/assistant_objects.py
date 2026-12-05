"""The objects René's `get_object(ref)` fetches (TU.4 lane A1, TOOLS_PLAN §3, ADR-054): one fetcher per type,
each a thin view over the reader or the builder a screen already uses, so the chat cannot disagree with it.

- `request` (`fetch_request`): the request's page (`request_routes.build_request_detail`) with the cited
  feedback's key quotes: theme, backlog match, rank and RICE factors (or a bug's triage), stories. It is what
  `explain_item` gave, and more.
- `theme` (`fetch_theme`): its Analyse row (`catalog_routes.build_themes`): size, accounts, trend, channels,
  sentiment, requests, quote ids.
- `feedback` (`fetch_feedback`): the feedback sheet's reader: channel, date, account, kind, themes, requests,
  the key quote (none when flagged).
- `story` (`fetch_story`): the stories graph's card, with its Plane reference from the backlog snapshot.

Not fetched yet, though the grammar names them (`assistant_refs`): `backlog` (lane A2, the Plane snapshot),
`wiki` and `doc` (lane B2, the knowledge index), `account` and `module` (lane B3, the canon; never contacts).
A lane adds its fetcher to `FETCHERS`; `get_object`'s grammar, the prefetch and the answer's links follow.

A fetcher's errors are `ToolError`s in French that name the tool that would help (« le thème 99 n'existe pas :
trouve son id avec get_themes »). Every text written from customer words goes through `model_text` or
`customer_text` (rule 11); a flagged feedback keeps `signale: true` and no text.
"""

from collections.abc import Awaitable, Callable, Sequence
from typing import Any

from app.catalog_routes import ThemeView
from app.domain.trends import WINDOW
from app.graphs.assistant_base import (
    QUOTE_CHARS,
    StoryCard,
    ToolEnv,
    ToolError,
    ToolResult,
    customer_text,
    day,
    int_ids,
    merge_refs,
    model_text,
)
from app.graphs.assistant_refs import ObjectRef, ObjectType, Refs, work_item_number
from app.graphs.prioritize_ranking import Ranking, RankingItem
from app.request_routes import RankedPriority, RequestDetail, TriagedPriority, UnrankedPriority
from app.triage_routes import TriageView

MAX_QUOTES = 5
MAX_REPORTS = 10
WINDOW_DAYS = WINDOW.days  # a trend compares this many days with as many before (domain/trends.py)
DESCRIPTION_CHARS = 400
BUG_NOTE = "un bug n'est pas classé par RICE : triage de sévérité"


# ── Views shared with the tools ─────────────────────────────────────────────────────────────────────


def ranked_row(item: RankingItem) -> dict[str, Any]:
    """A ranking row as `get_ranking` lists it."""
    return {
        "rank": item.rank,
        "id": item.request_id,
        "title": model_text(item.title, 120),
        "rice": round(item.rice, 2),
        "reach_accounts": item.reach.accounts,
        "impact_level": item.impact.level,
        "confidence_level": item.confidence.level,
        "effort_points": round(item.effort.points, 1),
        "moscow": item.moscow.category,
        "flags": item.flags,
        "matched_ref": item.matched_ref,
    }


def triage_row(view: TriageView) -> dict[str, Any]:
    return {
        "id": view.request_id,
        "title": model_text(view.title, 120),
        "severity": view.severity,
        "blocking": {
            "met": view.blocking.met,
            "accounts": view.blocking.accounts,
            "threshold": view.blocking.threshold,
        },
        "large": {
            "met": view.large.met,
            "accounts": view.large.accounts,
            "enterprise": view.large.enterprise,
            "threshold": view.large.threshold,
        },
        "accounts_by_segment": dict(view.accounts),
        "reports": len(view.reports),
        "report_ids": view.reports[:MAX_REPORTS],
        "set_aside_ids": view.suspicious_excluded,
        "first_report": day(view.first_report),
        "last_report": day(view.last_report),
        "trend": {"window_days": WINDOW_DAYS, "recent": view.trend.recent, "previous": view.trend.previous},
    }


def triage_refs(views: Sequence[TriageView]) -> Refs:
    return merge_refs(
        {"request": [v.request_id for v in views]},
        {"feedback": [i for v in views for i in [*v.reports[:MAX_REPORTS], *v.suspicious_excluded]]},
    )


def theme_row(t: ThemeView) -> dict[str, Any]:
    """A theme as `get_themes` lists it."""
    return {
        "id": t.id,
        "label": model_text(t.label, 120),
        "resume": model_text(t.summary, QUOTE_CHARS),
        "size": t.size,
        "accounts": t.accounts,
        "trend": {
            "window_days": WINDOW_DAYS,
            "recent": t.trend.recent,
            "previous": t.trend.previous,
            "spike": t.trend.spike,
        },
        "requests": [  # at most one per kind, the feature request first (TU.8)
            {"id": r.id, "title": model_text(r.title, 120), "kind": r.kind, "matched_ref": r.matched_ref}
            for r in t.requests
        ],
        "quote_ids": [q.feedback_id for q in t.quotes],
        "signale_ids": [q.feedback_id for q in t.flagged],
    }


def theme_refs(themes: Sequence[ThemeView]) -> Refs:
    return merge_refs(
        {"theme": [t.id for t in themes]},
        {"request": [r.id for t in themes for r in t.requests]},
        {"feedback": [q.feedback_id for t in themes for q in [*t.quotes, *t.flagged]]},
    )


def story_view(card: StoryCard) -> dict[str, Any]:
    return {
        "story_id": card.story_id,
        "request_id": card.request_id,
        "status": card.status,
        "waiting_for_po": card.waiting,
        "title": model_text(card.title, 120),
        "persona": card.persona_id,
        "evidence_ids": list(card.evidence_ids),
        "points": card.points,
        "invest_passed": card.invest_passed,
    }


async def ranking_or_refusal(env: ToolEnv, lens: str | None) -> Ranking:
    try:
        return await env.data.ranking(lens)
    except ValueError as e:
        raise ToolError(unknown_lens(lens)) from e


def unknown_lens(lens: str | None) -> str:
    return f"lentille inconnue : {lens!r} (croissance_enterprise, retention_smb, ou aucune)"


# ── request: the merged view (its page + what `explain_item` gave) ──────────────────────────────────


def _ranked(priority: RankedPriority) -> dict[str, Any]:
    """Why a feature stands where it does: rank, RICE and its factors, MoSCoW, the rationale, the evidence."""
    item = priority.item
    c = item.confidence
    return {
        "state": "ranked",
        "lens": priority.lens,
        "out_of": priority.out_of,
        "rank": item.rank,
        "rice": round(item.rice, 2),
        "value": round(item.value, 2),
        "quadrant": item.quadrant,
        "reach": {
            "accounts": item.reach.accounts,
            "by_segment": dict(item.reach.by_segment),
            "value": round(item.reach.value, 2),
            "weighted": item.reach.weighted,
        },
        "impact": {
            "level": item.impact.level,
            "value": round(item.impact.value, 2),
            "justification": model_text(item.impact.justification),
        },
        "confidence": {
            "level": c.level,
            "percent": round(c.value * 100),
            "feedback_counted": c.items,
            "channels": c.channels,
            "single_account_pressure": c.pressure_cap,
        },
        "effort": {
            "points": round(item.effort.points, 1),
            "source": item.effort.source,
            "story_id": item.effort.story_id,
        },
        "moscow": {
            "category": item.moscow.category,
            "ceiling": item.moscow.proposed,
            "reason": item.moscow.reason,
        },
        "flags": item.flags,
        "rationale": model_text(item.rationale),
        "rationale_stale": item.rationale_stale,
        "cited_feedback_ids": _cited(item),
        "relayed_by_staff_ids": int_ids(item.relayed_by_staff),
        "set_aside_ids": int_ids(item.suspicious_excluded),
        "po_overrides": None if item.overrides is None else item.overrides.model_dump(exclude_none=True),
    }


def _cited(item: RankingItem) -> list[int]:
    return list(dict.fromkeys(int_ids([*item.impact.cited_feedback_ids, *item.rationale_cited_ids])))


def _priority(detail: RequestDetail) -> tuple[dict[str, Any], Refs]:
    priority = detail.priority
    if isinstance(priority, RankedPriority):
        item = priority.item
        refs = merge_refs(
            {
                "feedback": [
                    *_cited(item),
                    *int_ids(item.relayed_by_staff),
                    *int_ids(item.suspicious_excluded),
                ]
            },
            {"story": [item.effort.story_id] if item.effort.story_id else []},
        )
        return _ranked(priority), refs
    if isinstance(priority, TriagedPriority):
        triage = {"state": "triaged", "note": BUG_NOTE, "triage": triage_row(priority.triage)}
        return triage, triage_refs([priority.triage])
    assert isinstance(priority, UnrankedPriority)
    return {"state": "unranked", "reason": priority.reason}, {}


async def _quotes(env: ToolEnv, ids: Sequence[int]) -> list[dict[str, Any]]:
    """The key quotes of the cited feedback, flagged ones never (their id stays in `cited_feedback_ids`)."""
    rows = {r.id: r for r in await env.data.feedback(ids)} if ids else {}
    return [
        {"id": i, **customer_text(rows[i].key_quote, rows[i].suspicious)}
        for i in ids
        if i in rows and rows[i].key_quote and not rows[i].suspicious
    ][:MAX_QUOTES]


async def fetch_request(ref: ObjectRef, env: ToolEnv, lens: str | None) -> ToolResult:
    request_id = _number(ref)
    try:
        detail = await env.data.request_detail(request_id, lens)
    except ValueError as e:
        raise ToolError(unknown_lens(lens)) from e
    if detail is None:
        raise ToolError(
            f"la demande {request_id} n'existe pas : trouve son id avec get_ranking ou get_themes"
        )
    priority, priority_refs = _priority(detail)
    match = detail.backlog_match
    stories = [
        {
            "story_id": s.story_id,
            "title": model_text(s.title, 120),
            "status": s.status,
            "plane_ref": None if s.plane is None else s.plane.ref,
        }
        for s in detail.stories
    ]
    data: dict[str, Any] = {
        "id": detail.id,
        "title": model_text(detail.title, 120),
        "kind": detail.kind,
        "status": detail.status,
        "description": model_text(detail.description, DESCRIPTION_CHARS),
        "evidence_count": detail.evidence_count,
        "accounts": detail.accounts,
        "theme": None
        if detail.theme is None
        else {"id": detail.theme.id, "label": model_text(detail.theme.label, 120)},
        "backlog_match": None if match is None else {"ref": match.ref},
        "priority": priority,
        "stories": stories,
    }
    if detail.bugs_aside is not None:
        data["bugs_aside"] = detail.bugs_aside.model_dump()
    if isinstance(detail.priority, RankedPriority):
        data["quotes"] = await _quotes(env, _cited(detail.priority.item))
    plane_refs = [match.ref if match else None, *(s.plane.ref for s in detail.stories if s.plane)]
    refs = merge_refs(
        {"request": [detail.id]},
        {"theme": [detail.theme.id] if detail.theme else []},
        {"backlog": [n for r in plane_refs if (n := work_item_number(r)) is not None]},
        {"story": [s.story_id for s in detail.stories]},
        priority_refs,
    )
    return ToolResult(data=data, refs=refs, count=1)


# ── theme, feedback, story ──────────────────────────────────────────────────────────────────────────


async def fetch_theme(ref: ObjectRef, env: ToolEnv, lens: str | None) -> ToolResult:
    theme_id = _number(ref)
    theme = next((t for t in await env.data.themes() if t.id == theme_id), None)
    if theme is None:
        raise ToolError(f"le thème {theme_id} n'existe pas : trouve son id avec get_themes")
    s = theme.sentiment
    data = {
        **theme_row(theme),
        "user_problem": model_text(theme.user_problem, QUOTE_CHARS),
        "channels": dict(theme.channels),
        "sentiment": {
            "negative": s.negative,
            "neutral": s.neutral,
            "positive": s.positive,
            "unknown": s.unknown,
        },
    }
    return ToolResult(data=data, refs=theme_refs([theme]), count=1)


async def fetch_feedback(ref: ObjectRef, env: ToolEnv, lens: str | None) -> ToolResult:
    feedback_id = _number(ref)
    rows = await env.data.feedback([feedback_id])
    if not rows:
        raise ToolError(f"le retour {feedback_id} n'existe pas : cherche-le avec search_feedback")
    row = rows[0]
    themes, requests = await env.data.feedback_links(feedback_id)
    account = row.account
    data = {
        "id": row.id,
        "canal": row.channel,
        "date": day(row.received_at),
        "compte": None if account is None else model_text(account.name, 120),
        "segment": None if account is None else account.segment,
        "kind": row.kind,
        "urgence": row.urgency,
        "relaye_par_equipe": row.internal_author,
        "themes": [{"id": t.id, "label": model_text(t.label, 120)} for t in themes],
        "requests": [{"id": r.id, "title": model_text(r.title, 120), "kind": r.kind} for r in requests],
        **customer_text(row.key_quote, row.suspicious),
    }
    refs = merge_refs(
        {"feedback": [row.id]}, {"theme": [t.id for t in themes]}, {"request": [r.id for r in requests]}
    )
    return ToolResult(data=data, refs=refs, count=1)


async def fetch_story(ref: ObjectRef, env: ToolEnv, lens: str | None) -> ToolResult:
    story_id = _number(ref)
    card = await env.drafts.card(story_id)
    if card is None:
        raise ToolError(f"la story {story_id} n'existe pas")
    item = card.plane_issue_id
    plane_ref = (await env.data.work_item_refs({item})).get(item) if item else None
    data = {
        **story_view(card),
        "in_plane": item is not None,  # pushed after the PO's approval (rule 4)
        "plane_ref": plane_ref,  # CAD-185; null when not pushed, or not in the backlog snapshot yet
    }
    refs = merge_refs(
        {"story": [card.story_id]},
        {"request": [card.request_id]},
        {"feedback": list(card.evidence_ids)},
        {"backlog": [n] if (n := work_item_number(plane_ref)) is not None else []},
    )
    return ToolResult(data=data, refs=refs, count=1)


def _number(ref: ObjectRef) -> int:
    assert isinstance(ref.id, int)  # `parse_ref` gives every citable type an int id
    return ref.id


# ── The registry ────────────────────────────────────────────────────────────────────────────────────

Fetcher = Callable[[ObjectRef, ToolEnv, str | None], Awaitable[ToolResult]]

# The types `get_object` serves today; the grammar names more (backlog: A2; wiki, doc: B2; account, module:
# B3).
FETCHERS: dict[ObjectType, Fetcher] = {
    "request": fetch_request,
    "theme": fetch_theme,
    "feedback": fetch_feedback,
    "story": fetch_story,
}
FETCHABLE: tuple[ObjectType, ...] = tuple(FETCHERS)


async def fetch_object(ref: ObjectRef, env: ToolEnv, lens: str | None = None) -> ToolResult:
    """The object behind `ref`, as the model reads it; `lens` reads a request under a strategy lens."""
    fetcher = FETCHERS.get(ref.type)
    if fetcher is None:
        raise ToolError(f"{ref} : ce type d'objet n'est pas encore consultable")
    return await fetcher(ref, env, lens)
