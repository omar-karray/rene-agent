"""`get_object(ref)`: one fetcher per object type, each a thin view over the reader a screen already uses.

Reusing the screens' readers and builders means the chat cannot disagree with them (ADR-054).

- `request` (`fetch_request`): the request's page (`screens.requests.build_request_detail`): theme, backlog
  match, stories, a bug's triage; a feature's place in the plan (`AssistantData.plan`, TV.1: its position, its
  RICE rank, the cut line, its category, Won't read « Pas cet horizon », code's « why » lines), the cited
  feedback's key quotes; a request removed since says where it went (`AssistantData.fates`); its needs
  (`need_rows`), each with what grounding found against the wiki, so René can say « limite connue » and cite
  the section; its first accounts (`accounts_shown`) and its totals beside the samples it shows (`taille`).
- `theme` (`fetch_theme`): its Analyse row (`screens.catalog.build_themes`): size, accounts, trend, channels,
  sentiment, requests, quote ids, and every customer problem the analysis named (1 to 4, TV.1 decision 18).
- `feedback` (`fetch_feedback`): the feedback sheet's reader: channel, date, account, kind, themes, requests,
  the key quote (none when flagged); its needs, each with its verdict against the wiki (ADR-059, `need_view`),
  the sections cited as `wiki:<id>`; and whether it is in Plane (`backlog.feedback_in_plane`).
- `story` (`fetch_story`): the stories graph's card, with its Plane reference from the backlog snapshot.
- `backlog` (`backlog.fetch_backlog`): a Plane work item as Flux reads it, with the requests and feedback
  behind it.
- `wiki`, `doc` (`knowledge.fetch_wiki`, `fetch_doc`): a section of the Cadenza wiki or of René's docs, whole,
  with its page's other headings and its public link.
- `account`, `module` (`canon.fetch_account`, `fetch_module`): a customer company with its feedback counted as
  `count_feedback` counts it (never a contact); a module of the product canon with its features and limits.

`FETCHERS` covers every type of the grammar (`refs.py`); `get_object`'s grammar, the prefetch and the
answer's links follow it. A fetcher's errors are `ToolError`s in French that name the tool that would help
(« le thème 99 n'existe pas : trouve son id avec get_themes »). Customer words go through `model_text` or
`customer_text` (rule 11); a flagged feedback keeps `signale: true` and no text.
"""

from collections.abc import Awaitable, Callable, Mapping, Sequence
from typing import Any

from pydantic import Field, field_validator

from app.analysis.grounding.views import RESOLUTION_LABELS, GroundedNeedView
from app.analysis.views import NeedView
from app.assistant.refs import ObjectRef, ObjectType, Refs, parse_ref, work_item_number
from app.assistant.tools.args import StrictArgs
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.ports import StoryCard
from app.assistant.tools.readers.backlog import feedback_in_plane, fetch_backlog
from app.assistant.tools.readers.canon import fetch_account, fetch_module, request_account_rows
from app.assistant.tools.readers.counts import account_number
from app.assistant.tools.readers.knowledge import fetch_doc, fetch_wiki, keys_in_rows
from app.assistant.tools.result import ToolError, ToolResult, merge_refs
from app.assistant.tools.rows import amount, day, int_ids, keyed, keys_of, shown_of
from app.assistant.tools.text import QUOTE_CHARS, customer_text, model_text
from app.domain.trends import WINDOW
from app.prioritization.views import FeatureItem, PlanView
from app.screens.catalog import ThemeView
from app.screens.feedback import FeedbackRow
from app.screens.requests import RequestDetail, TriagedPriority
from app.screens.triage import TriageView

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
    """A « recent vs previous » pair as an object shows it, with its signed difference written by code
    (rule 1, ADR-082): a model left to subtract writes a figure the answer check refuses. The difference is
    a signed text (« +16 »), so the check reads its figure (16) whatever its sign; the window says what it
    compares. No ratio: the screens define none (they show the two counts and sort by this difference,
    `web/lib/dashboard.ts`)."""
    diff = recent - previous
    signed = f"{diff:+d}" if diff else "0"
    return {
        "window_days": WINDOW_DAYS,
        "recent": recent,
        "previous": previous,
        "ecart": f"{signed} ({WINDOW_DAYS} derniers jours contre les {WINDOW_DAYS} d'avant)",
    }


# What the plan calls each MoSCoW category: Won't means « not in this horizon », never « rejected » (TV.1).
CATEGORY_LABEL: dict[str, str] = {
    "must": "Must",
    "should": "Should",
    "could": "Could",
    "wont": "Pas cet horizon",
}
PLAN_NOTE = (
    "position : l'ordre du plan (MoSCoW, puis RICE dans chaque catégorie) ; rice_rank : le rang par le seul "
    "RICE ; prochain_sprint : au-dessus de la ligne de coupe ; ligne_de_coupe : combien de demandes, depuis "
    "le haut, tiennent dans le prochain sprint (un nombre de demandes, pas une position) ; "
    "derniere_au_dessus et premiere_sous_la_ligne : les deux demandes qui bordent la ligne, avec leur "
    "position ; « Pas cet horizon » (wont) : hors de la capacité de l'horizon, pas rejetée"
)
# Said only when the PO pinned something (ADR-092), so a plan without pins reads as before.
PINS_NOTE = (
    "epingle_sprint : le choix de la PO sur le prochain sprint ; « in » passe au-dessus de la ligne de coupe "
    "en premier, quelle que soit sa catégorie, « out » reste dessous ; le code remplit le reste ; la "
    "catégorie MoSCoW ne change pas"
)


def plan_row(item: FeatureItem) -> dict[str, Any]:
    """A feature of the plan as a list shows it: its place (position, RICE rank, cut line, category, the
    PO's pin when she set one), its RICE and the factors' levels, every number as the screen rounds it."""
    category = item.moscow.category
    pin = None if item.override is None else item.override.sprint
    return {
        "position": item.position,
        **keyed("request", item.request_id, model_text(item.title, 120)),
        "rice_rank": item.rice_rank,
        "rice": round(item.rice, 2),
        "reach_accounts": item.reach.accounts,
        "impact_level": item.impact.level,
        "confidence_level": item.confidence.level,
        "effort_points": round(item.effort.points, 1),
        "moscow": category,
        "categorie": CATEGORY_LABEL[category],
        "prochain_sprint": item.next_sprint,
        **({} if pin is None else {"epingle_sprint": pin}),
        "flags": item.flags,
        "matched_ref": item.matched_ref,
    }


def plan_head(plan: PlanView) -> dict[str, Any]:
    """What a plan states besides its rows: the lens, the day it was judged, the horizon and its capacity,
    the cut line and, when the PO pinned features in, their points against the sprint's; every number
    code's."""
    h = plan.horizon
    pins: dict[str, Any] = {}
    if any(f.override is not None and f.override.sprint is not None for f in plan.features):
        pins = {
            "epingles": {
                "points": round(plan.pinned_points, 1),
                "depassent_le_prochain_sprint": plan.pinned_over_capacity,
            },
            "note_epingles": PINS_NOTE,
        }
    return {
        "lens": plan.lens,
        "scored_on": None if plan.run is None else day(plan.run.judged_at),
        "horizon": {
            "sprints": h.sprints,
            "points": round(h.total_points, 1),
            "reserve_bugs_points": round(h.reserve_points, 1),
            "fonctionnalites_points": round(h.feature_points, 1),
            "prochain_sprint_points": round(h.next_sprint_points, 1),
        },
        "ligne_de_coupe": plan.cut_line,  # the features above it, from the top: « prochain sprint »
        **cut_line_sides(plan),
        "plan_note": PLAN_NOTE,
        **pins,
    }


def _beside_the_line(plan: PlanView) -> tuple[FeatureItem | None, FeatureItem | None]:
    """The last feature above the cut line and the first below it (`cut_line` counts the features above,
    from the top of `features`); None where the plan holds none."""
    line = plan.cut_line
    above = plan.features[line - 1] if 0 < line <= len(plan.features) else None
    below = plan.features[line] if 0 <= line < len(plan.features) else None
    return above, below


def cut_line_sides(plan: PlanView) -> dict[str, Any]:
    """The two features that border the cut line, each with its position (ADR-099): a model read
    `ligne_de_coupe: 3` as « position 3 » for the request just below it, which is 4th."""
    sides: dict[str, Any] = {}
    names = ("derniere_au_dessus", "premiere_sous_la_ligne")
    for name, item in zip(names, _beside_the_line(plan), strict=True):
        if item is not None:
            sides[name] = {
                **keyed("request", item.request_id, model_text(item.title, 120)),
                "position": item.position,
            }
    return sides


def cut_line_refs(plan: PlanView) -> Refs:
    """The keys `cut_line_sides` shows: citable once a plan read renders them."""
    return {"request": [i.request_id for i in _beside_the_line(plan) if i is not None]}


def bug_lane_row(plan: PlanView, request_id: int) -> dict[str, Any] | None:
    """A bug's place in the plan's bug lane (inside the reserve), or None when the lane does not hold it."""
    bug = next((b for b in plan.bugs if b.request_id == request_id), None)
    if bug is None:
        return None
    return {"position": bug.position, "severity": bug.severity, "a_traiter_maintenant": bug.now}


def triage_row(view: TriageView) -> dict[str, Any]:
    """A bug's triage as `get_bug_triage` lists it: severity, the rules it meets, its reports, its trend."""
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
    """The keys triage rows show: the bugs and the reports listed beside them, set-aside ones included."""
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
        "requests": [  # the feature requests first, then by id (a theme may hold many of each)
            {**keyed("request", r.id, model_text(r.title, 120)), "kind": r.kind, "matched_ref": r.matched_ref}
            for r in t.requests
        ],
        "quote_refs": keys_of("feedback", (q.feedback_id for q in t.quotes)),
        "signale_refs": keys_of("feedback", (q.feedback_id for q in t.flagged)),
    }


def theme_refs(themes: Sequence[ThemeView]) -> Refs:
    """The keys theme rows show: the themes, their requests, their quoted and flagged feedback."""
    return merge_refs(
        {"theme": [t.id for t in themes]},
        {"request": [r.id for t in themes for r in t.requests]},
        {"feedback": [q.feedback_id for t in themes for q in [*t.quotes, *t.flagged]]},
    )


def story_view(card: StoryCard) -> dict[str, Any]:
    """A story card as the chat reads it: status, persona, evidence, points, INVEST verdict."""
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


async def plan_or_refusal(env: ToolEnv, lens: str | None) -> PlanView:
    """The plan under `lens`; an unknown lens is a refusal that lists the known ones."""
    try:
        return await env.data.plan(lens)
    except ValueError as e:
        raise ToolError(unknown_lens(lens)) from e


def unknown_lens(lens: str | None) -> str:
    """The refusal for a lens the ranking does not know."""
    return f"lentille inconnue : {lens!r} (croissance_enterprise, retention_smb, ou aucune)"


# ── request: its page, its priority, its needs ──────────────────────────────────────────────────────


def why_lines(item: FeatureItem) -> dict[str, list[str]]:
    """Code's « why » of a feature's place, in its four blocks (French, every number formatted by code): what
    sets the place (the plan's rules) comes first, so René says the cause before the factors."""
    w = item.why
    return {
        "ce_qui_fixe_sa_place": [model_text(line, 200) or "" for line in w.placement],
        "ce_qui_le_porte": [model_text(line, 200) or "" for line in w.carries],
        "ce_qui_le_freine": [model_text(line, 200) or "" for line in w.holds_back],
        "ce_qui_le_ferait_monter": [model_text(line, 200) or "" for line in w.would_move],
    }


def _ranked(plan: PlanView, item: FeatureItem) -> dict[str, Any]:
    """Why a feature stands where it does in the plan: its position and RICE rank, the cut line, RICE and its
    factors, its category (Won't read « Pas cet horizon »), code's why lines, the rationale, the evidence."""
    c = item.confidence
    m = item.moscow
    rationale = item.rationale
    return {
        "state": "ranked",
        "lens": plan.lens,
        "out_of": len(plan.features),
        "position": item.position,
        "rice_rank": item.rice_rank,
        "prochain_sprint": item.next_sprint,
        "ligne_de_coupe": plan.cut_line,
        **cut_line_sides(plan),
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
            "okr": item.impact.okr,
        },
        "confidence": {
            "level": c.level,
            "percent": round(c.value * 100),
            "accounts": c.accounts,
            "channels": c.channels,
            "single_account_pressure": c.pressure_cap,
        },
        "effort": {
            "points": round(item.effort.points, 1),
            "source": item.effort.source,
            "story_refs": keys_of("story", item.effort.story_ids),
        },
        "moscow": {
            "category": m.category,
            "categorie": CATEGORY_LABEL[m.category],
            "ceiling": m.proposed,
            "capped": m.capped,
            "reason": m.reason,
        },
        "pourquoi": why_lines(item),
        "flags": item.flags,
        "rationale": None if rationale is None else model_text(rationale.text),
        "rationale_stale": None if rationale is None else rationale.stale,
        "evalue_sur_les_besoins_actuels": item.judged_on_current_needs,
        "cited_feedback_refs": keys_of("feedback", _cited(item)),
        "relayed_by_staff_refs": keys_of("feedback", int_ids(item.relayed_by_staff)),
        "set_aside_refs": keys_of("feedback", int_ids(item.suspicious_excluded)),
        "po_overrides": None if item.override is None else item.override.model_dump(exclude_none=True),
    }


def _cited(item: FeatureItem) -> list[int]:
    """The feedback a planned feature cites (impact and rationale), each once, in order."""
    rationale = [] if item.rationale is None else item.rationale.cited_feedback_ids
    return list(dict.fromkeys(int_ids([*item.impact.cited_feedback_ids, *rationale])))


async def _priority(
    env: ToolEnv, detail: RequestDetail, lens: str | None
) -> tuple[dict[str, Any], Refs, FeatureItem | None]:
    """A request's priority (its place in the plan, triaged as a bug, or unranked with its reason), the keys
    it shows, and the planned feature when it is one."""
    priority = detail.priority
    if isinstance(priority, TriagedPriority):
        triage: dict[str, Any] = {"state": "triaged", "note": BUG_NOTE, "triage": triage_row(priority.triage)}
        lane = bug_lane_row(await plan_or_refusal(env, lens), detail.id)
        if lane is not None:
            triage["voie_bugs"] = lane
        return triage, triage_refs([priority.triage]), None
    plan = await plan_or_refusal(env, lens)
    item = next((f for f in plan.features if f.request_id == detail.id), None)
    if item is None:
        left = next((u for u in plan.unscored if u.request_id == detail.id), None)
        return {"state": "unranked", "reason": "no_evidence" if left is None else left.reason}, {}, None
    refs = merge_refs(
        {
            "feedback": [
                *_cited(item),
                *int_ids(item.relayed_by_staff),
                *int_ids(item.suspicious_excluded),
            ]
        },
        {"story": list(item.effort.story_ids)},
        cut_line_refs(plan),
    )
    return _ranked(plan, item), refs, item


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
    """The needs a request groups, as René reads them: the feedback each comes from, its kind and module,
    René's statement, and what grounding found against the wiki (`resolution`, the sections it cites as
    `wiki:<id>`, its reason). A flagged feedback's need keeps its keys and verdict, never its words."""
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


FATE_MERGED = (
    "la demande {ref} n'existe plus : la PO l'a fusionnée dans {into}, qui porte ses besoins ; lis {into}"
)
FATE_DELETED = (
    "la demande {ref} n'existe plus : la PO l'a retirée (« Pas une demande »), ses besoins sont mis de côté"
)
NOT_FOUND = "la demande {ref} n'existe pas : trouve sa clé avec get_ranking ou get_themes"


async def gone(ref: ObjectRef, env: ToolEnv) -> str:
    """Why a request cannot be read: what the change log says became of it (merged, set aside by the PO,
    ADR-065), else that it does not exist."""
    fate = (await env.data.fates([ref])).get(ref)
    if fate is None:
        return NOT_FOUND.format(ref=ref)
    if fate.operation == "merge" and fate.into is not None:
        return FATE_MERGED.format(ref=ref, into=ObjectRef("request", fate.into))
    return FATE_DELETED.format(ref=ref)


async def fetch_request(ref: ObjectRef, env: ToolEnv, lens: str | None) -> ToolResult:
    """A request's object: its page, its priority under `lens`, its needs, quotes, accounts and totals."""
    request_id = _number(ref)
    try:
        detail = await env.data.request_detail(request_id, lens)
    except ValueError as e:
        raise ToolError(unknown_lens(lens)) from e
    if detail is None:
        raise ToolError(await gone(ref, env))
    priority, priority_refs, planned = await _priority(env, detail, lens)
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
    if detail.needs:
        data["needs"] = need_rows(detail.needs)
        data["needs_count"] = len(detail.needs)
        data["needs_note"] = NEEDS_NOTE
    if planned is not None:
        data["quotes"] = await _quotes(env, _cited(planned))
    accounts = await env.data.request_accounts(detail.id)  # « qui sont les clients derrière ? »
    data["accounts_shown"] = request_account_rows(accounts, MAX_ACCOUNTS)
    data["taille"] = request_size(detail, data)
    plane_refs = [match.ref if match else None, *(s.plane.ref for s in detail.stories if s.plane)]
    shown = detail.needs[:MAX_NEEDS]
    # A need's reason is written from the wiki: the keys it names are checked and citable (ADR-075).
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
    """A request's totals and what its object shows of each, in one phrase (ADR-076), so a model does not
    give a sample's length (its quotes, its needs) as the request's size. Every number is the view's own."""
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
    """A theme's object: its Analyse row with its problem, channels, sentiment and totals."""
    theme_id = _number(ref)
    theme = next((t for t in await env.data.themes() if t.id == theme_id), None)
    if theme is None:
        raise ToolError(f"le thème {ref} n'existe pas : trouve sa clé avec get_themes")
    s = theme.sentiment
    problems = theme.user_problems or [theme.user_problem]
    data = {
        **theme_row(theme),
        # every customer problem the analysis named, numbered (TV.1 decision 18), not the first one only
        "problemes": [
            {"numero": n, "probleme": model_text(text, QUOTE_CHARS)}
            for n, text in enumerate(problems, start=1)
        ],
        "channels": dict(theme.channels),
        "sentiment": {
            "negative": s.negative,
            "neutral": s.neutral,
            "positive": s.positive,
            "unknown": s.unknown,
        },
        # the theme's totals and the sample of them it shows, in one place
        "taille": " ; ".join(
            [
                f"{amount(theme.size, 'retour', 'retours')} de {amount(theme.accounts, 'compte', 'comptes')}",
                amount(len(theme.quotes), "citation montrée", "citations montrées"),
                amount(len(theme.requests), "demande", "demandes"),
                amount(len(problems), "problème client", "problèmes clients"),
            ]
        ),
    }
    return ToolResult(data=data, refs=theme_refs([theme]), count=1)


async def fetch_feedback(ref: ObjectRef, env: ToolEnv, lens: str | None) -> ToolResult:
    """A feedback's object: its sheet, its needs with their verdicts, and its place in Plane."""
    feedback_id = _number(ref)
    rows = await env.data.feedback([feedback_id])
    if not rows:
        raise ToolError(f"le retour {ref} n'existe pas : cherche-le avec search_feedback")
    row = rows[0]
    themes, requests = await env.data.feedback_links(feedback_id)
    needs = await env.data.feedback_needs(feedback_id)
    paths, path_themes = await theme_paths(env, row.id, [t.id for t in themes], [r.id for r in requests])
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
        # the feedback → request → theme path, by code (ADR-099): models wrote FB → TH, skipping the request
        "chemin_vers_le_theme": paths,
        "besoins": [need_view(n) for n in needs],
        **customer_text(row.key_quote, row.suspicious),
    }
    # A need's reason is written from the wiki: the keys it names are checked and citable (ADR-075).
    reasons = await keys_in_rows(data["besoins"], "raison", env)
    plane, plane_refs, links = await feedback_in_plane(env, row)  # « est-il dans Plane ? »
    data["plane"] = plane
    refs = merge_refs(
        {"feedback": [row.id]},
        {"theme": [t.id for t in themes]},
        {"theme": path_themes},
        {"request": [r.id for r in requests]},
        {"wiki": [s.id for n in needs for s in n.cited]},
        reasons,
        plane_refs,
    )
    return ToolResult(data=data, refs=refs, count=1, links=links)


async def theme_paths(
    env: ToolEnv, feedback_id: int, theme_ids: Sequence[int], request_ids: Sequence[int]
) -> tuple[list[str], list[int]]:
    """How a feedback reaches its themes, one path per line, written by code (ADR-099): through each of its
    requests to that request's theme (« FB-<n> → REQ-<m> → TH-<k> »), a request with no theme ending at
    itself, then a theme of the feedback no request leads to, reached directly. The themes' request lists
    (`themes()`, the Analyse rows) say which theme groups a request. Returns the paths and the themes they
    reach (citable: the path names them)."""
    theme_of = {r.id: t.id for t in await env.data.themes() for r in t.requests} if request_ids else {}
    start = ObjectRef("feedback", feedback_id)
    paths: list[str] = []
    reached: list[int] = []
    for request_id in request_ids:
        steps = [start, ObjectRef("request", request_id)]
        if (theme_id := theme_of.get(request_id)) is not None:
            steps.append(ObjectRef("theme", theme_id))
            reached.append(theme_id)
        paths.append(" → ".join(map(str, steps)))
    paths += [f"{start} → {ObjectRef('theme', t)}" for t in theme_ids if t not in reached]
    return paths, list(dict.fromkeys(reached))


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
    """A story's object: its card, and its Plane key once pushed."""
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
    """A citable ref's number."""
    assert isinstance(ref.id, int)  # `parse_ref` gives every citable type an int id
    return ref.id


# ── The registry ────────────────────────────────────────────────────────────────────────────────────

Fetcher = Callable[[ObjectRef, ToolEnv, str | None], Awaitable[ToolResult]]

# The types `get_object` serves: every type of the grammar.
FETCHERS: dict[ObjectType, Fetcher] = {
    "request": fetch_request,
    "theme": fetch_theme,
    "feedback": fetch_feedback,
    "story": fetch_story,
    "backlog": fetch_backlog,
    "wiki": fetch_wiki,
    "doc": fetch_doc,
    "account": fetch_account,
    "module": fetch_module,
}
FETCHABLE: tuple[ObjectType, ...] = tuple(FETCHERS)


async def fetch_object(ref: ObjectRef, env: ToolEnv, lens: str | None = None) -> ToolResult:
    """The object behind `ref`, as the model reads it; `lens` reads a request under a strategy lens."""
    fetcher = FETCHERS.get(ref.type)
    if fetcher is None:
        raise ToolError(f"{ref} : ce type d'objet n'est pas encore consultable")
    return await fetcher(ref, env, lens)


class GetObjectArgs(StrictArgs):
    ref: str = Field(
        min_length=3,
        max_length=60,
        description="clé d'un objet déjà vu, nommé par la PO ou sélectionné à l'écran : REQ-<n> (demande), "
        "FB-<n> (retour), TH-<n> (thème), US-<n> (story), CAD-<n> (élément du backlog), ACC-<n> (compte), "
        "wiki:<n> ou doc:<n> (une section rendue par search_wiki ou search_docs), module:gantt (un module du "
        "produit) ; <n> : le numéro qu'un outil a rendu",
    )
    lens: str | None = Field(
        None, description="pour une demande seulement : lentille stratégique, comme get_ranking"
    )

    @field_validator("ref")
    @classmethod
    def _grammar(cls, value: str) -> str:
        return str(parse_ref(value, FETCHABLE))  # a `RefError` (a ValueError) shows the grammar for the retry

    def object(self) -> ObjectRef:
        """The validated ref, parsed."""
        return parse_ref(self.ref, FETCHABLE)


async def get_object(args: GetObjectArgs, env: ToolEnv) -> ToolResult:
    """The `get_object` tool: one object by its key."""
    return await fetch_object(args.object(), env, args.lens)
