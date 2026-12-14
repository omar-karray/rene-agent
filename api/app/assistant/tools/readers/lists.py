"""The v2 set's `list_items` and `count_items` (ADR-068): one list and one count for every type, over the
readers the screens list with. Every row is an item (`readers/items.py`).

Per type: where the rows come from, the sorts (the first is the default), the filters.

- `feedback`: Flux's page and count (`screens.feed`), newest first; `recent`; status (a need's verdict), kind,
  theme, account, segment, channel, days.
- `need`: a request's needs (`need_reader`), by feedback then position; request (required), status (verdict),
  kind.
- `request`: the Demandes page (`screens.catalog`); `rank` reads the plan (`AssistantData.plan`, TV.1: plan
  order, with the RICE rank, the cut line and the horizon; with its lens), `severity` the bug triage, `size`
  the evidence; status, kind, theme.
- `theme`: the Analyse page (`build_themes`); `size`, `trend`; no filter.
- `story`: the Stories page; `recent`; status, request.
- `backlog`: `search_backlog`'s list (the Plane snapshot); `size` (the feedback behind); status (state group),
  `by_rene` (the items René pushed, `search_backlog`'s filter).
- `account`: `list_accounts`'s list; `size`, `recent`; status (health), segment, days.
- `module`: the canon (`product.yaml`), in catalogue order, the seed keys of its limits mapped as the v1 list
  maps them (`module_rows`); status.

- **`total` is code's**: Flux's own count for feedback (`count_feedback`'s), the length of the filtered list
  for every other type, never the rows shown.
- **A filter that does not apply to the type is refused** (`ToolError`, French): ignoring it would change the
  answer without saying so. A value outside the type's vocabulary is refused the same way. A sort that does
  not apply falls back to the type's own, and `tri` says which ran: the total does not move.
- **Requests**: features are ranked (`rank`, RICE, the lens), bugs triaged (`severity`): asked one way for the
  other kind, code switches and says so. `rank` shows the ranked requests only, and a note counts the others.
- **`next_cursor`** reads the next page: Flux's cursor for feedback, the position in the list otherwise.
- **`count_items`**: for feedback, `count_feedback` itself (Flux's count, distinct accounts, a split by
  channel, kind or segment); for the other types, the length of the list and a split of its rows by one fact
  (`GROUPS`), both counted by code (hard rule 1).
"""

from collections import Counter
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal, cast, get_args

from pydantic import Field, field_validator

from app.analysis.views import NeedView
from app.assistant.refs import KINDS, ObjectRef, Refs
from app.assistant.tools.args import CompactArgs, RequestKey, ThemeKey
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.readers.backlog import StateGroup, find_backlog
from app.assistant.tools.readers.canon import (
    ACCOUNTS_NOTE,
    MAX_ACCOUNTS,
    MODULE_STATUSES,
    MODULES_NOTE,
    RECENT_DAYS,
    AccountSort,
    Health,
    ListAccountsArgs,
    find_accounts,
    module_rows,
)
from app.assistant.tools.readers.counts import SUBJECT_CHARS, CountFeedbackArgs, count_feedback, feed_filters
from app.assistant.tools.readers.items import ItemType, as_ref, items_refs, rendered_refs, row_item
from app.assistant.tools.readers.objects import (
    NEEDS_NOTE,
    cut_line_refs,
    need_rows,
    plan_head,
    plan_or_refusal,
    plan_row,
    theme_row,
    triage_row,
)
from app.assistant.tools.result import ToolError, ToolResult, merge_refs
from app.assistant.tools.rows import day, keyed
from app.assistant.tools.text import customer_text, model_text
from app.domain.vocabulary import Channel, FeedbackKind, NeedKind, Resolution, Segment
from app.screens.catalog import RequestKind, RequestRow, RequestStatus, ThemeView
from app.screens.feed import MAX_DAYS, Cursor, FeedRow
from app.stories.store import Status

ItemStatus = Literal[
    "new",  # a request (also a need's verdict: nothing documented)
    "matched",
    "in_backlog",
    "draft",  # a story
    "approved",
    "pushed",
    "set_aside",  # ADR-127 (0038), was `rejected`
    "backlog",  # a Plane work item's state group
    "unstarted",
    "started",
    "completed",
    "cancelled",
    "exists",  # a need's verdict against the wiki (a feedback: one of its needs')
    "known_limit",
    "shipped",
    "defect",
    "vert",  # an account's health
    "orange",
    "rouge",
    "disponible",  # a module
    "partiel",
    "absent",
]
ItemKind = Literal["bug", "feature_request", "ux", "question", "praise", "churn_risk", "feature"]
Sort = Literal["recent", "rank", "size", "trend", "severity"]
GroupBy = Literal["channel", "kind", "segment", "status"]
Filter = Literal["status", "kind", "theme", "request", "account", "segment", "channel", "days", "by_rene"]
FILTERS_ORDER: tuple[Filter, ...] = get_args(Filter)

DEFAULT_LIMIT = 8
MAX_LIMIT = 10

RESOLUTIONS: tuple[str, ...] = get_args(Resolution)
STATUSES: dict[ItemType, tuple[str, ...]] = {
    "feedback": RESOLUTIONS,
    "need": RESOLUTIONS,
    "request": get_args(RequestStatus),
    "story": get_args(Status),
    "backlog": get_args(StateGroup),
    "account": get_args(Health),
    "module": MODULE_STATUSES,
}
KINDS_OF: dict[ItemType, tuple[str, ...]] = {
    "feedback": get_args(FeedbackKind),
    "need": get_args(NeedKind),
    "request": get_args(RequestKind),
}
FILTERS: dict[ItemType, tuple[Filter, ...]] = {
    "feedback": ("status", "kind", "theme", "account", "segment", "channel", "days"),
    "need": ("status", "kind", "request"),
    "request": ("status", "kind", "theme"),
    "theme": (),
    "story": ("status", "request"),
    "backlog": ("status", "by_rene"),
    "account": ("status", "segment", "days"),
    "module": ("status",),
}
SORTS: dict[ItemType, tuple[Sort, ...]] = {
    "feedback": ("recent",),
    "need": (),
    "request": ("rank", "severity", "size"),
    "theme": ("size", "trend"),
    "story": ("recent",),
    "backlog": ("size",),
    "account": ("size", "recent"),
    "module": (),
}
# A count's split, by type: the group → the fact of the rows it reads. Feedback split as Flux counts them.
GROUPS: dict[ItemType, dict[GroupBy, str]] = {
    "feedback": {"channel": "canal", "kind": "type", "segment": "segment"},
    "need": {"kind": "kind", "status": "resolution"},
    "request": {"kind": "kind", "status": "status"},
    "theme": {},
    "story": {"status": "status"},
    "backlog": {"status": "state_group"},
    "account": {"segment": "segment", "status": "sante"},
    "module": {"status": "statut"},
}
ACCOUNT_SORTS: dict[Sort, AccountSort] = {"size": "retours", "recent": "recents"}
NO_GROUP = "aucun"

NOT_RANKED = "{n} demande(s) de ces filtres ne sont pas classées par RICE : sort=size les liste toutes"
BUGS_ASIDE = (
    "les bugs ne sont pas classés par RICE : ils ont leur voie, dans la réserve de l'horizon ; kind=bug les "
    "trie par sévérité"
)
NOTHING_RANKED = "aucune priorisation calculée : la PO lance « Calculer » sur l'écran Priorisation"
NEEDS_BY_REQUEST = (
    "les besoins se listent par demande (request=REQ-<n>) ; ceux d'un retour se lisent avec get_items, dans "
    "l'objet du retour"
)
BAD_CURSOR = "curseur invalide : reprends le next_cursor rendu par le même appel"
SWITCHED = "tri {asked} : ne s'applique pas ici, tri {ran}"


# ── Arguments ───────────────────────────────────────────────────────────────────────────────────────


class ItemFilters(CompactArgs):
    type: ItemType = Field(description="le type des objets")
    status: ItemStatus | None = Field(
        None,
        description="demande, story, backlog : son état ; retour ou besoin : le verdict de la doc ; compte : "
        "sa santé ; module : sa disponibilité",
    )
    kind: ItemKind | None = Field(None, description="retour : son type ; demande ou besoin : feature ou bug")
    theme: ThemeKey | None = Field(None, description="clé TH-<n> : ses retours ou ses demandes")
    request: RequestKey | None = Field(None, description="clé REQ-<n> : ses besoins, ses stories")
    account: str | None = Field(
        None, min_length=2, max_length=80, description="retours d'un compte : nom ou ACC-<n>"
    )
    segment: Segment | None = None
    channel: Channel | None = None
    days: int | None = Field(
        None,
        ge=1,
        le=MAX_DAYS,
        description="les N derniers jours, seulement si la question nomme une période ; sinon rien : tout "
        "l'historique",
    )
    by_rene: bool | None = Field(
        None, description="backlog : true, seulement les éléments que René a créés (stories validées)"
    )

    def filters(self) -> dict[str, Any]:
        """The filters given, as a result shows them (keys for a theme and a request)."""
        shown: dict[str, Any] = {name: getattr(self, name) for name in FILTERS_ORDER}
        if self.theme is not None:
            shown["theme"] = str(ObjectRef("theme", self.theme))
        if self.request is not None:
            shown["request"] = str(ObjectRef("request", self.request))
        if self.account is not None:
            shown["account"] = model_text(self.account, 80)
        return {k: v for k, v in shown.items() if v is not None}

    def named(self) -> Refs:
        """The objects the filters name: citable, like `count_feedback`'s theme."""
        return merge_refs(
            {"theme": [] if self.theme is None else [self.theme]},
            {"request": [] if self.request is None else [self.request]},
        )


class ListItemsArgs(ItemFilters):
    sort: Sort | None = Field(
        None, description="rank (classement RICE), severity (bugs), size, trend (thèmes), recent"
    )
    lens: str | None = Field(
        None, description="avec sort=rank : lentille croissance_enterprise ou retention_smb"
    )
    limit: int = Field(DEFAULT_LIMIT, description="10 au plus")
    cursor: str | None = Field(None, description="le next_cursor d'un appel précédent")

    @field_validator("limit")
    @classmethod
    def _cap(cls, value: int) -> int:
        return max(1, min(value, MAX_LIMIT))


class CountItemsArgs(ItemFilters):
    sujet: str | None = Field(
        None,
        min_length=2,
        max_length=SUBJECT_CHARS,
        description="feedback : seulement ceux dont le texte contient ce mot, toutes formes comprises",
    )
    group_by: GroupBy | None = Field(None, description="répartir par canal, type, segment ou état")


# ── What the filters keep (pure) ────────────────────────────────────────────────────────────────────


def check(args: ItemFilters) -> None:
    """Refuses a filter the type lacks, a value outside its vocabulary, a need list with no request."""
    allowed = FILTERS[args.type]
    for name in FILTERS_ORDER:
        if getattr(args, name) is not None and name not in allowed:
            raise ToolError(
                f"le filtre {name} ne s'applique pas au type {args.type} ; ses filtres : "
                f"{', '.join(allowed) or 'aucun'}"
            )
    if args.status is not None and args.status not in STATUSES[args.type]:
        raise ToolError(f"status {args.status} : pour {args.type}, {', '.join(STATUSES[args.type])}")
    if args.kind is not None and args.kind not in KINDS_OF[args.type]:
        raise ToolError(f"kind {args.kind} : pour {args.type}, {', '.join(KINDS_OF[args.type])}")
    if args.type == "need" and args.request is None:
        raise ToolError(NEEDS_BY_REQUEST)


def request_sort(kind: str | None, asked: Sort | None) -> Sort:
    """Features are ranked, bugs triaged: the sort a request list runs."""
    if asked == "size":
        return "size"
    if kind == "bug":
        return "severity"
    if kind == "feature":
        return "rank"
    return asked if asked in ("rank", "severity") else "rank"


def theme_trend_order(rows: Sequence[ThemeView]) -> list[ThemeView]:
    """Themes by trend: those in a spike first, then the largest rise over the window, then the largest."""
    return sorted(rows, key=lambda t: (not t.trend.spike, t.trend.previous - t.trend.recent, -t.size, t.id))


def link_key(ref: ObjectRef) -> str:
    """A chip link's key (`backlog:17`), as the tools' `links` hold them."""
    return f"{KINDS[ref.type].scheme}:{ref.id}"


# ── Rows ────────────────────────────────────────────────────────────────────────────────────────────


def request_row(r: RequestRow) -> dict[str, Any]:
    """A request of the Demandes page as a list row: its counts, its theme and its backlog match as keys."""
    return {
        **keyed("request", r.id, model_text(r.title, 120)),
        "kind": r.kind,
        "status": r.status,
        "evidence_count": r.evidence_count,
        "accounts": r.accounts,
        "theme_ref": None if r.theme_id is None else str(ObjectRef("theme", r.theme_id)),
        "matched_ref": None if r.backlog_match is None else r.backlog_match.get("ref"),
    }


def need_item(need: NeedView) -> dict[str, Any]:
    """A need as a list shows it: keyed by its feedback, its number there (`numero`: what a proposal names
    it by, `writes/which_need.py`), with its verdict and the wiki sections it cites."""
    row = need_rows([need])[0]
    key, label = row.pop("feedback_ref"), row.pop("besoin", None)
    return row_item({"ref": key, "type": "need", "label": label, "numero": need.position + 1, **row})


def feedback_item(row: FeedRow) -> dict[str, Any]:
    """A Flux row as an item: keyed by the feedback, labelled by its account, its text defused (rule 11)."""
    account = row.account
    return row_item(
        {
            **keyed("feedback", row.id, None if account is None else model_text(account.name, 120)),
            "canal": row.channel,
            "date": day(row.received_at),
            "segment": None if account is None else account.segment,
            "kind": row.kind,
            "urgence": row.urgency,
            "relaye_par_equipe": row.internal_author,
            "verdicts": [n.resolution for n in row.need_facts],
            **customer_text(row.key_quote, row.suspicious),
        }
    )


# ── The lists, by type ──────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Pool:
    """Every object of a type the filters keep, in the list's order, as items."""

    rows: list[dict[str, Any]]
    sort: Sort | None  # the order that ran; None: the type's only one
    notes: tuple[str, ...] = ()
    head: Mapping[str, Any] = field(default_factory=dict)  # what the list states besides its rows
    links: Mapping[str, str] = field(default_factory=dict)  # the chips' pages, by `link_key`
    # The keys the rows' texts write, checked by code (a module's limits): citable when shown.
    refs: Refs = field(default_factory=dict)


async def _requests(args: ItemFilters, env: ToolEnv, asked: Sort | None, lens: str | None) -> Pool:
    """The requests the filters keep: ranked (with the lens), triaged or by evidence (`request_sort`)."""
    rows = [
        r
        for r in await env.data.requests()
        if args.status in (None, r.status)
        and args.kind in (None, r.kind)
        and args.theme in (None, r.theme_id)
    ]
    kept = {r.id for r in rows}
    sort = request_sort(args.kind, asked)
    if lens is not None and sort != "rank":
        raise ToolError("lens ne s'applique qu'au classement des demandes : sort=rank")
    if sort == "size":
        ordered = sorted(rows, key=lambda r: (-r.evidence_count, r.id))
        return Pool([row_item(request_row(r)) for r in ordered], sort)
    if sort == "severity":
        views = [v for v in await env.data.triage() if v.request_id in kept]
        return Pool([row_item(triage_row(v)) for v in views], sort)
    plan = await plan_or_refusal(env, lens)
    ranked = [i for i in plan.features if i.request_id in kept]
    notes = [NOTHING_RANKED] if plan.run is None else []
    if unranked := sum(r.kind == "feature" for r in rows) - len(ranked):
        notes.append(NOT_RANKED.format(n=unranked))
    if args.kind is None and any(r.kind == "bug" for r in rows):
        notes.append(BUGS_ASIDE)
    head = plan_head(plan)
    return Pool([row_item(plan_row(i)) for i in ranked], sort, tuple(notes), head, refs=cut_line_refs(plan))


async def _themes(args: ItemFilters, env: ToolEnv, asked: Sort | None, lens: str | None) -> Pool:
    """Every theme, the largest first or by trend."""
    themes = await env.data.themes()  # the largest first (`build_themes`)
    sort: Sort = "trend" if asked == "trend" else "size"
    ordered = theme_trend_order(themes) if sort == "trend" else themes
    return Pool([row_item(theme_row(t)) for t in ordered], sort)


async def _needs(args: ItemFilters, env: ToolEnv, asked: Sort | None, lens: str | None) -> Pool:
    """A request's needs the filters keep, by feedback then position."""
    assert args.request is not None  # `check` refuses a need list with no request
    needs = [
        n
        for n in await env.data.need_rows(request_ids=[args.request])
        if args.status in (None, n.resolution) and args.kind in (None, n.kind)
    ]
    return Pool([need_item(n) for n in needs], None, (NEEDS_NOTE,))


async def _stories(args: ItemFilters, env: ToolEnv, asked: Sort | None, lens: str | None) -> Pool:
    """The stories the filters keep, newest first, a pushed one with its Plane key."""
    status = cast(Status | None, args.status)
    stories = [s for s in await env.data.stories(status) if args.request in (None, s.request_id)]
    pushed = {s.plane_issue_id for s in stories if s.plane_issue_id}
    plane = await env.data.work_item_refs(pushed) if pushed else {}
    rows = [
        {
            **keyed("story", s.id, model_text(s.title, 120)),
            "status": s.status,
            "points": s.points,
            "invest_passed": s.invest_passed,
            "in_plane": s.plane_issue_id is not None,
            "request_ref": str(ObjectRef("request", s.request_id)),
            "plane_ref": None if s.plane_issue_id is None else plane.get(s.plane_issue_id),
        }
        for s in stories
    ]
    return Pool([row_item(r) for r in rows], "recent")


async def _backlog(args: ItemFilters, env: ToolEnv, asked: Sort | None, lens: str | None) -> Pool:
    """The backlog snapshot's items the filters keep, as `search_backlog` lists them, with their links."""
    found = await find_backlog(env, "", cast(StateGroup | None, args.status), args.by_rene)
    links = found.links(env, 0, len(found.items))
    return Pool([row_item(r) for r in found.rows], "size", links=links)


async def _accounts(args: ItemFilters, env: ToolEnv, asked: Sort | None, lens: str | None) -> Pool:
    """The accounts the filters keep, as `list_accounts` lists them, all of them."""
    sort: Sort = "recent" if asked == "recent" else "size"
    query = ListAccountsArgs(
        segment=args.segment,
        plan=None,
        health=cast(Health | None, args.status),
        query=None,
        days=args.days or RECENT_DAYS,
        sort=ACCOUNT_SORTS[sort],
        limit=MAX_ACCOUNTS,  # unused: `find_accounts` reads them all
    )
    found = await find_accounts(env, query)
    head = {"periode_recente": f"les {query.days} derniers jours", "depuis": day(found.since)}
    return Pool([row_item(r) for r in found.rows], sort, (ACCOUNTS_NOTE,), head)


async def _modules(args: ItemFilters, env: ToolEnv, asked: Sort | None, lens: str | None) -> Pool:
    """The canon's modules the filters keep, in catalogue order."""
    modules = [m for m in env.data.modules() if args.status in (None, m.status)]
    rows, refs = await module_rows(modules, env)  # their limits' seed keys mapped, as the v1 list maps them
    return Pool([row_item(r) for r in rows], None, (MODULES_NOTE,), refs=refs)


PoolReader = Callable[[ItemFilters, ToolEnv, Sort | None, str | None], Awaitable[Pool]]
POOLS: dict[ItemType, PoolReader] = {
    "need": _needs,
    "request": _requests,
    "theme": _themes,
    "story": _stories,
    "backlog": _backlog,
    "account": _accounts,
    "module": _modules,
}


# ── list_items ──────────────────────────────────────────────────────────────────────────────────────


def _offset(cursor: str | None) -> int:
    """A list's cursor read as the position of the next page; an unreadable one is refused."""
    if cursor is None:
        return 0
    if not cursor.isdigit():
        raise ToolError(BAD_CURSOR)
    return int(cursor)


async def _feedback(args: ListItemsArgs, env: ToolEnv) -> tuple[Pool, int, str | None]:
    """One page of Flux under these filters, its total (Flux's count) and the next page's cursor."""
    filters, _ = await feed_filters(
        env,
        theme=args.theme,
        channel=args.channel,
        kind=cast(FeedbackKind | None, args.kind),
        resolution=cast(Resolution | None, args.status),
        segment=args.segment,
        account=args.account,
        days=args.days,
    )
    try:
        after = None if args.cursor is None else Cursor.decode(args.cursor)
    except ValueError as e:
        raise ToolError(BAD_CURSOR) from e
    rows = await env.data.feed_page(filters, after, args.limit + 1)  # one more says whether a page follows
    shown = rows[: args.limit]
    last = shown[-1] if shown and len(rows) > args.limit else None
    total = (await env.data.count_feedback(filters, None)).total
    cursor = None if last is None else Cursor(last.received_at, last.id).encode()
    return Pool([feedback_item(r) for r in shown], "recent"), total, cursor


async def list_items(args: ListItemsArgs, env: ToolEnv) -> ToolResult:
    """One page of a type's objects under the filters, with code's total and the next page's cursor."""
    check(args)
    if args.type == "feedback":
        pool, total, next_cursor = await _feedback(args, env)
        items = pool.rows
    else:
        pool = await POOLS[args.type](args, env, args.sort, args.lens)
        start = _offset(args.cursor)
        items = pool.rows[start : start + args.limit]
        total = len(pool.rows)
        next_cursor = str(start + args.limit) if start + args.limit < total else None
    notes = list(pool.notes)
    if args.sort is not None and pool.sort is not None and args.sort != pool.sort:
        notes.insert(0, SWITCHED.format(asked=args.sort, ran=pool.sort))
    data: dict[str, Any] = {
        "type": args.type,
        "filtres": args.filters(),
        "tri": pool.sort,
        **pool.head,
        "total": total,
        "count": len(items),
        "items": items,
        "next_cursor": next_cursor,
    }
    if notes:
        data["notes"] = notes
    shown = {link_key(r) for r in filter(None, (as_ref(str(i["ref"])) for i in items))}
    links = {k: v for k, v in pool.links.items() if k in shown}
    return ToolResult(
        data=data,
        # what the rows show, and the keys the list's head or its rows write (the cut line's neighbours)
        refs=merge_refs(items_refs(items), args.named(), rendered_refs(pool.refs, [pool.head, *items])),
        count=len(items),
        links=links,
        filters=args.filters(),
    )


# ── count_items ─────────────────────────────────────────────────────────────────────────────────────

FEED_GROUPS: dict[GroupBy, Literal["canal", "type", "segment"]] = {
    "channel": "canal",
    "kind": "type",
    "segment": "segment",
}
COUNT_SORTS: dict[ItemType, Sort] = {"request": "size"}  # every request, not only the ranked ones


async def _count_feedback(args: CountItemsArgs, env: ToolEnv) -> ToolResult:
    """`count_feedback` itself: Flux's count, the distinct accounts, the split; as a count of items."""
    counted = await count_feedback(
        CountFeedbackArgs(
            theme=args.theme,
            channel=args.channel,
            kind=cast(FeedbackKind | None, args.kind),
            resolution=cast(Resolution | None, args.status),
            segment=args.segment,
            account=args.account,
            days=args.days,
            sujet=args.sujet,
            group_by="aucun" if args.group_by is None else FEED_GROUPS[args.group_by],
        ),
        env,
    )
    shown = counted.data
    data: dict[str, Any] = {
        "type": "feedback",
        "filtres": shown["filtres"],
        "periode": shown["periode"],
        "total": shown["total"],
        "accounts": shown["comptes"],
    }
    if "repartition" in shown:
        data["groups"] = [
            {"key": next(v for k, v in g.items() if k != "retours"), "count": g["retours"]}
            for g in shown["repartition"]
        ]
    for name in ("mention", "pistes", "note_sujet"):  # a count by subject
        if name in shown:
            data[name] = shown[name]
    data["note"] = shown["note"]
    return ToolResult(data=data, refs=counted.refs, count=counted.count, filters=counted.filters)


def groups(rows: Sequence[Mapping[str, Any]], fact: str) -> list[dict[str, Any]]:
    """The rows split by one of their facts, the largest group first (ties by key), counted by code."""
    counts = Counter(str(row["facts"].get(fact) or NO_GROUP) for row in rows)
    return [{"key": k, "count": n} for k, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]


async def count_items(args: CountItemsArgs, env: ToolEnv) -> ToolResult:
    """How many objects of a type the filters keep, and their split by one fact, counted by code."""
    check(args)
    allowed = GROUPS[args.type]
    if args.group_by is not None and args.group_by not in allowed:
        raise ToolError(
            f"group_by {args.group_by} ne s'applique pas au type {args.type} ; ses répartitions : "
            f"{', '.join(allowed) or 'aucune'}"
        )
    if args.type == "feedback":
        return await _count_feedback(args, env)
    if args.sujet is not None:
        raise ToolError(f"sujet ne s'applique qu'aux retours (type feedback), pas au type {args.type}")
    pool = await POOLS[args.type](args, env, COUNT_SORTS.get(args.type), None)
    data: dict[str, Any] = {"type": args.type, "filtres": args.filters(), "total": len(pool.rows)}
    if args.group_by is not None:
        data["groups"] = groups(pool.rows, allowed[args.group_by])
    shown = {**args.filters(), **({"group_by": args.group_by} if args.group_by else {})}
    return ToolResult(data=data, refs=args.named(), count=len(pool.rows), filters=shown)
