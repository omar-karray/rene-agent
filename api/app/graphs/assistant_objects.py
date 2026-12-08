"""The objects René's `get_object(ref)` fetches (TU.4 lane A1, TOOLS_PLAN §3, ADR-054): one fetcher per type,
each a thin view over the reader or the builder a screen already uses, so the chat cannot disagree with it.

- `request` (`fetch_request`): the request's page (`request_routes.build_request_detail`) with the cited
  feedback's key quotes: theme, backlog match, rank and RICE factors (or a bug's triage), stories. It is what
  `explain_item` gave, and more. Since analysis v2, its needs (`need_rows`): each feedback's need it groups,
  with what grounding found against the wiki, so René can say « limite connue » and cite the section. Its
  first accounts by feedback (`accounts_shown`, lane E3b) and its totals beside the samples it shows
  (`taille`).
- `theme` (`fetch_theme`): its Analyse row (`catalog_routes.build_themes`): size, accounts, trend, channels,
  sentiment, requests, quote ids.
- `feedback` (`fetch_feedback`): the feedback sheet's reader: channel, date, account, kind, themes, requests,
  the key quote (none when flagged); and its needs, each with its verdict against the wiki (ADR-059): the
  resolution, the reason, the sections it rests on, cited as `wiki:<id>` (`need_view`); and whether it is in
  Plane (`plane`, lane E3b: `assistant_backlog.feedback_in_plane`), each work item with its key and state.
- `story` (`fetch_story`): the stories graph's card, with its Plane reference from the backlog snapshot.
- `backlog` (`assistant_backlog.fetch_backlog`, lane A2): a Plane work item as Flux reads it, with the
  requests and the feedback behind it; an intake ticket's words withheld when flagged.
- `wiki`, `doc` (`assistant_knowledge.fetch_wiki`, `fetch_doc`, lane B2): a section of the Cadenza wiki or of
  René's docs, whole, with its page's other headings and its public link.
- `account` and `module` (`assistant_canon.fetch_account`, `fetch_module`, lane B3): a customer company with
  its feedback counted as `count_feedback` counts it, its top themes and requests (never a contact); a module
  of the product canon with its features and known limits.

Every type the grammar names (`assistant_refs`) is fetched.
A lane adds its fetcher to `FETCHERS`; `get_object`'s grammar, the prefetch and the answer's links follow.

A fetcher's errors are `ToolError`s in French that name the tool that would help (« le thème 99 n'existe pas :
trouve son id avec get_themes »). Every text written from customer words goes through `model_text` or
`customer_text` (rule 11); a flagged feedback keeps `signale: true` and no text.
"""

from collections.abc import Awaitable, Callable, Mapping, Sequence
from typing import Any

from app.analysis.grounding.views import RESOLUTION_LABELS, GroundedNeedView
from app.analysis.views import NeedView
from app.catalog_routes import ThemeView
from app.domain.trends import WINDOW
from app.feedback_routes import FeedbackRow
from app.graphs.assistant_backlog import feedback_in_plane, fetch_backlog
from app.graphs.assistant_base import (
    QUOTE_CHARS,
    StoryCard,
    ToolEnv,
    ToolError,
    ToolResult,
    amount,
    customer_text,
    day,
    int_ids,
    keyed,
    keys_of,
    merge_refs,
    model_text,
    shown_of,
)
from app.graphs.assistant_canon import fetch_account, fetch_module, request_account_rows
from app.graphs.assistant_counts import account_number
from app.graphs.assistant_knowledge import fetch_doc, fetch_wiki, keys_in_rows
from app.graphs.assistant_refs import ObjectRef, ObjectType, Refs, work_item_number
from app.graphs.prioritize_ranking import Ranking, RankingItem
from app.request_routes import RankedPriority, RequestDetail, TriagedPriority, UnrankedPriority
from app.triage_routes import TriageView

MAX_QUOTES = 5
MAX_REPORTS = 10
MAX_ACCOUNTS = 8  # accounts a request's object lists (`taille` and `accounts` say how many it has)
WINDOW_DAYS = WINDOW.days  # a trend compares this many days with as many before (domain/trends.py)
DESCRIPTION_CHARS = 400
BUG_NOTE = "un bug n'est pas classé par RICE : triage de sévérité"
MAX_NEEDS = 12  # needs shown per request (`needs_count` says how many it groups)
NEED_CHARS = 200
NEEDS_NOTE = (
    "besoins : un par retour et par chose demandée ; resolution, ce que la doc du produit (le wiki) en dit : "
    "exists = la capacité existe déjà (une question), known_limit = limite connue documentée, "
    "shipped = déjà livrée, defect = défaut d'une capacité documentée, new = rien de documenté, "
    "null = pas encore vérifié ; section_refs : les sections du wiki citées, à citer telles quelles"
)


# ── Views shared with the tools ─────────────────────────────────────────────────────────────────────


def feedback_label(row: FeedbackRow) -> str | None:
    """A feedback has no title: its label is its account's name, how the PO tells one from another."""
    return None if row.account is None else model_text(row.account.name, 120)


def trend_facts(recent: int, previous: int) -> dict[str, Any]:
    """A « recent vs previous » pair as an object shows it, with its signed difference written by code (lane
    E5, ADR-082): asked whether a theme was rising, a model wrote 34 - 18 itself and the figure check refused
    it (rule 1). The difference is a signed text (« +16 »), so the check reads its figure (16) whatever its
    sign; the window says what it compares. No ratio: none is defined anywhere else (the screens show the
    two counts and sort by this difference, `web/lib/dashboard.ts`)."""
    diff = recent - previous
    signed = f"{diff:+d}" if diff else "0"
    return {
        "window_days": WINDOW_DAYS,
        "recent": recent,
        "previous": previous,
        "ecart": f"{signed} ({WINDOW_DAYS} derniers jours contre les {WINDOW_DAYS} d'avant)",
    }


def ranked_row(item: RankingItem) -> dict[str, Any]:
    """A ranking row as `get_ranking` lists it."""
    return {
        "rank": item.rank,
        **keyed("request", item.request_id, model_text(item.title, 120)),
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
        **keyed("request", view.request_id, model_text(view.title, 120)),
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
        "report_refs": keys_of("feedback", view.reports[:MAX_REPORTS]),
        "set_aside_refs": keys_of("feedback", view.suspicious_excluded),
        "first_report": day(view.first_report),
        "last_report": day(view.last_report),
        "trend": trend_facts(view.trend.recent, view.trend.previous),
    }


def triage_refs(views: Sequence[TriageView]) -> Refs:
    return merge_refs(
        {"request": [v.request_id for v in views]},
        {"feedback": [i for v in views for i in [*v.reports[:MAX_REPORTS], *v.suspicious_excluded]]},
    )


def theme_row(t: ThemeView) -> dict[str, Any]:
    """A theme as `get_themes` lists it."""
    return {
        **keyed("theme", t.id, model_text(t.label, 120)),
        "resume": model_text(t.summary, QUOTE_CHARS),
        "size": t.size,
        "accounts": t.accounts,
        "trend": {**trend_facts(t.trend.recent, t.trend.previous), "spike": t.trend.spike},
        "requests": [  # the feature requests first, then by id (v2: a theme may hold many of each)
            {**keyed("request", r.id, model_text(r.title, 120)), "kind": r.kind, "matched_ref": r.matched_ref}
            for r in t.requests
        ],
        "quote_refs": keys_of("feedback", (q.feedback_id for q in t.quotes)),
        "signale_refs": keys_of("feedback", (q.feedback_id for q in t.flagged)),
    }


def theme_refs(themes: Sequence[ThemeView]) -> Refs:
    return merge_refs(
        {"theme": [t.id for t in themes]},
        {"request": [r.id for t in themes for r in t.requests]},
        {"feedback": [q.feedback_id for t in themes for q in [*t.quotes, *t.flagged]]},
    )


def story_view(card: StoryCard) -> dict[str, Any]:
    return {
        **keyed("story", card.story_id, model_text(card.title, 120)),
        "request_ref": str(ObjectRef("request", card.request_id)),
        "status": card.status,
        "waiting_for_po": card.waiting,
        "persona": card.persona_id,
        "evidence_refs": keys_of("feedback", card.evidence_ids),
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
            "story_ref": None
            if item.effort.story_id is None
            else str(ObjectRef("story", item.effort.story_id)),
        },
        "moscow": {
            "category": item.moscow.category,
            "ceiling": item.moscow.proposed,
            "reason": item.moscow.reason,
        },
        "flags": item.flags,
        "rationale": model_text(item.rationale),
        "rationale_stale": item.rationale_stale,
        "cited_feedback_refs": keys_of("feedback", _cited(item)),
        "relayed_by_staff_refs": keys_of("feedback", int_ids(item.relayed_by_staff)),
        "set_aside_refs": keys_of("feedback", int_ids(item.suspicious_excluded)),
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
    """The key quotes of the cited feedback, flagged ones never (their key stays in `cited_feedback_refs`)."""
    rows = {r.id: r for r in await env.data.feedback(ids)} if ids else {}
    return [
        {
            **keyed("feedback", i, feedback_label(rows[i])),
            **customer_text(rows[i].key_quote, rows[i].suspicious),
        }
        for i in ids
        if i in rows and rows[i].key_quote and not rows[i].suspicious
    ][:MAX_QUOTES]


def need_rows(needs: Sequence[NeedView]) -> list[dict[str, Any]]:
    """The needs a request groups (analysis v2), as René reads them: the feedback each comes from, its kind
    and module, René's statement, and what grounding found against the wiki (`resolution`, the sections it
    cites as `wiki:<id>`, its reason). A flagged feedback's need keeps its keys and verdict, never its
    words."""
    rows = []
    for n in needs[:MAX_NEEDS]:
        words: dict[str, Any] = (
            {"signale": True}
            if n.flagged
            else {"besoin": model_text(n.statement, NEED_CHARS), "raison": model_text(n.reason, NEED_CHARS)}
        )
        rows.append(
            {
                "feedback_ref": str(ObjectRef("feedback", n.feedback_id)),
                "kind": n.kind,
                "module": n.module,
                **words,
                "resolution": n.resolution,
                "section_refs": [] if n.flagged else [str(ObjectRef("wiki", i)) for i in n.cited],
            }
        )
    return rows


async def fetch_request(ref: ObjectRef, env: ToolEnv, lens: str | None) -> ToolResult:
    request_id = _number(ref)
    try:
        detail = await env.data.request_detail(request_id, lens)
    except ValueError as e:
        raise ToolError(unknown_lens(lens)) from e
    if detail is None:
        raise ToolError(f"la demande {ref} n'existe pas : trouve sa clé avec get_ranking ou get_themes")
    priority, priority_refs = _priority(detail)
    match = detail.backlog_match
    stories = [
        {
            **keyed("story", s.story_id, model_text(s.title, 120)),
            "status": s.status,
            "plane_ref": None if s.plane is None else s.plane.ref,
        }
        for s in detail.stories
    ]
    data: dict[str, Any] = {
        **keyed("request", detail.id, model_text(detail.title, 120)),
        "kind": detail.kind,
        "status": detail.status,
        "description": model_text(detail.description, DESCRIPTION_CHARS),
        "evidence_count": detail.evidence_count,
        "accounts": detail.accounts,
        "theme": None
        if detail.theme is None
        else keyed("theme", detail.theme.id, model_text(detail.theme.label, 120)),
        "backlog_match_ref": None if match is None else match.ref,
        "priority": priority,
        "stories": stories,
    }
    if detail.bugs_aside is not None:
        data["bugs_aside"] = detail.bugs_aside.model_dump()
    if detail.needs:
        data["needs"] = need_rows(detail.needs)
        data["needs_count"] = len(detail.needs)
        data["needs_note"] = NEEDS_NOTE
    if isinstance(detail.priority, RankedPriority):
        data["quotes"] = await _quotes(env, _cited(detail.priority.item))
    accounts = await env.data.request_accounts(detail.id)  # lane E3b: « qui sont les clients derrière ? »
    data["accounts_shown"] = request_account_rows(accounts, MAX_ACCOUNTS)
    data["taille"] = request_size(detail, data)
    plane_refs = [match.ref if match else None, *(s.plane.ref for s in detail.stories if s.plane)]
    shown = detail.needs[:MAX_NEEDS]
    # A need's reason is written from the wiki: the keys it writes are checked (lane E3a, ADR-075).
    reasons = await keys_in_rows(data.get("needs", []), "raison", env)
    refs = merge_refs(
        {"request": [detail.id]},
        {"theme": [detail.theme.id] if detail.theme else []},
        {"backlog": [n for r in plane_refs if (n := work_item_number(r)) is not None]},
        {"story": [s.story_id for s in detail.stories]},
        priority_refs,
        {"feedback": [n.feedback_id for n in shown]},
        {"wiki": [i for n in shown if not n.flagged for i in n.cited]},
        reasons,
        {"account": [account_number(a.id) for a in accounts[:MAX_ACCOUNTS]]},
    )
    return ToolResult(data=data, refs=refs, count=1)


def request_size(detail: RequestDetail, data: Mapping[str, Any]) -> str:
    """A request's totals and what its object shows of each, in one phrase (lane E3b, ADR-076): models wrote
    « 3 » (its quotes) or « 52 » (its needs) for a request of 48 feedback. Every number is the view's own."""
    parts = [
        f"{amount(detail.evidence_count, 'retour', 'retours')} de "
        + shown_of(detail.accounts, len(data["accounts_shown"]), ("compte", "comptes"), ("montré", "montrés"))
    ]
    priority = data["priority"]
    if "triage" in priority:
        reports = priority["triage"]["reports"]
        shown = len(priority["triage"]["report_refs"])
        parts.append(shown_of(reports, shown, ("rapport de bug", "rapports de bug"), ("montré", "montrés")))
    if quotes := data.get("quotes"):
        parts.append(amount(len(quotes), "citation montrée", "citations montrées"))
    if detail.needs:
        needs = ("besoin lu dans ces retours", "besoins lus dans ces retours")
        shown_needs = min(len(detail.needs), MAX_NEEDS)
        parts.append(shown_of(len(detail.needs), shown_needs, needs, ("montré", "montrés")))
    return " ; ".join(parts)


# ── theme, feedback, story ──────────────────────────────────────────────────────────────────────────


async def fetch_theme(ref: ObjectRef, env: ToolEnv, lens: str | None) -> ToolResult:
    theme_id = _number(ref)
    theme = next((t for t in await env.data.themes() if t.id == theme_id), None)
    if theme is None:
        raise ToolError(f"le thème {ref} n'existe pas : trouve sa clé avec get_themes")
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
        # lane E3b: the theme's totals and the sample of them it shows, in one place
        "taille": " ; ".join(
            [
                f"{amount(theme.size, 'retour', 'retours')} de {amount(theme.accounts, 'compte', 'comptes')}",
                amount(len(theme.quotes), "citation montrée", "citations montrées"),
                amount(len(theme.requests), "demande", "demandes"),
            ]
        ),
    }
    return ToolResult(data=data, refs=theme_refs([theme]), count=1)


async def fetch_feedback(ref: ObjectRef, env: ToolEnv, lens: str | None) -> ToolResult:
    feedback_id = _number(ref)
    rows = await env.data.feedback([feedback_id])
    if not rows:
        raise ToolError(f"le retour {ref} n'existe pas : cherche-le avec search_feedback")
    row = rows[0]
    themes, requests = await env.data.feedback_links(feedback_id)
    needs = await env.data.feedback_needs(feedback_id)
    account = row.account
    data = {
        **keyed("feedback", row.id, feedback_label(row)),
        "canal": row.channel,
        "date": day(row.received_at),
        "segment": None if account is None else account.segment,
        "kind": row.kind,
        "urgence": row.urgency,
        "relaye_par_equipe": row.internal_author,
        "themes": [keyed("theme", t.id, model_text(t.label, 120)) for t in themes],
        "requests": [{**keyed("request", r.id, model_text(r.title, 120)), "kind": r.kind} for r in requests],
        "besoins": [need_view(n) for n in needs],
        **customer_text(row.key_quote, row.suspicious),
    }
    # A need's reason is written from the wiki: the keys it writes are checked (lane E3a, ADR-075).
    reasons = await keys_in_rows(data["besoins"], "raison", env)
    plane, plane_refs, links = await feedback_in_plane(env, row)  # lane E3b: « est-il dans Plane ? »
    data["plane"] = plane
    refs = merge_refs(
        {"feedback": [row.id]},
        {"theme": [t.id for t in themes]},
        {"request": [r.id for r in requests]},
        {"wiki": [s.id for n in needs for s in n.cited]},
        reasons,
        plane_refs,
    )
    return ToolResult(data=data, refs=refs, count=1, links=links)


def need_view(need: GroundedNeedView) -> dict[str, Any]:
    """A need as the chat reads it: René's statement, its kind, and its verdict against the wiki (ADR-059),
    the sections it rests on citable as `wiki:<id>`. Statement and reason are written from customer words:
    defused and capped like every model text."""
    return {
        "enonce": model_text(need.statement, 160),
        "type": need.kind,
        "resolution": need.resolution,  # null: not checked against the documentation yet
        "resolution_libelle": None if need.resolution is None else RESOLUTION_LABELS[need.resolution],
        "raison": model_text(need.reason, 300),
        "decide_par_le_code": need.skipped,  # no wiki section close enough: no model call
        "sections": [{**keyed("wiki", s.id, s.heading), "page": s.page} for s in need.cited],  # wiki:42
    }


async def fetch_story(ref: ObjectRef, env: ToolEnv, lens: str | None) -> ToolResult:
    story_id = _number(ref)
    card = await env.drafts.card(story_id)
    if card is None:
        raise ToolError(f"la story {ref} n'existe pas")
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

# The types `get_object` serves: every type of the grammar (lanes A1, A2, B2, B3).
FETCHERS: dict[ObjectType, Fetcher] = {
    "request": fetch_request,
    "theme": fetch_theme,
    "feedback": fetch_feedback,
    "story": fetch_story,
    "backlog": fetch_backlog,
    "wiki": fetch_wiki,
    "doc": fetch_doc,
    "account": fetch_account,  # lane B3
    "module": fetch_module,  # lane B3
}
FETCHABLE: tuple[ObjectType, ...] = tuple(FETCHERS)


async def fetch_object(ref: ObjectRef, env: ToolEnv, lens: str | None = None) -> ToolResult:
    """The object behind `ref`, as the model reads it; `lens` reads a request under a strategy lens."""
    fetcher = FETCHERS.get(ref.type)
    if fetcher is None:
        raise ToolError(f"{ref} : ce type d'objet n'est pas encore consultable")
    return await fetcher(ref, env, lens)
