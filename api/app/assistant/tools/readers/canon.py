"""Cadenza's canon as René reads it: the product's modules and the customer accounts.

Two v1 tools (`get_product_modules`, `list_accounts`), two `get_object` fetchers (`module:gantt`, `ACC-05`),
and the names code knows for the prefetch (`canon_known`).

The canon is read as written, never retrieved by meaning:
- **Modules**: the product catalogue, `seed/world/product.yaml` (`app/seed/world.py`, `World.modules`), the
  same lines the story prompts render: a key (`gantt`), a French name (« Vue Gantt »), a status
  (`disponible`, `partiel`, `absent`), the features and the known limits. Nothing more is claimed: René counts
  by theme and request, not by module (a need's module is a soft grouping signal), and plan availability is
  only what a feature line says.
- **Accounts**: René's `account` table (key ACC-05, company name, segment, plan, seats, MRR: seeded from
  `seed/world/accounts.yaml`, segment and MRR derived by code), and from the canon the account's health
  (`vert`, `orange`, `rouge`), industry, city and first month as a customer. MRR and health are shown,
  contacts never: the canon's `contacts` (people, e-mails) and the account's e-mail domain are never read
  here (an offline test scans every output).

What the tools say:
- `get_product_modules(status?, module?)`: `{filtre, total, par_statut, items: [{ref, type, label, statut,
  limites}], note}` (`ref`: `module:gantt`, `label`: its name); with `module` (its key or its name), that one
  module with its `fonctionnalites`.
- `list_accounts(segment?, plan?, health?, query?, days = 30, sort, limit ≤ 10)`: `{filtres, periode, depuis,
  tri, total, count, items: [{ref, type, label, segment, offre, sieges, mrr_eur, sante, retours,
  retours_recents}], note}` [account] (`ref`: ACC-05, `label`: the company's name).
- `get_object("ACC-05")`: the company (key, name, segment, plan, seats, MRR, health, industry, city,
  since), its feedback (all, the last 30 days, by kind, the newest date), its top themes and requests
  [account, theme, request]. By kind is Flux's split (a feedback under each kind it carries,
  `domain/needs.py`); its requests count one evidence row per (request, feedback), so a feedback backing two
  requests counts once in each. `get_object("module:gantt")`: the module's view.

Hard rule 1: every number is code's. An account's `retours` is Flux's own count through the counting port
(`screens.feed.count_query`, and `grouped_count_query` by account for the list), with the very filter
`count_feedback(account=…)` builds: the list, the account's view and `count_feedback` give one number
(tested). Periods are « the last N days » on the demo clock (rule 13). Sorting is code's, ties by name.

The prefetch: `canon_known` fills `Known.accounts` (each account's full name) and `Known.modules` (each
module's key, « gantt », « spart ai », and its name when it has two words or more: a one-word name such as
« Recherche » is too often a plain word). A name that two objects share names nothing (`refs.py`).

Rule 11: an account's name is customer data, a module line canon text: both go through `model_text`.

**A module's wiki, citable** (ADR-075): the canon's lines are what the wiki's module page restates. A module
read whole (`get_object("module:…")`, `get_product_modules(module=…)`) carries its wiki page's « <Name> :
limites connues » section, found by code in the knowledge index by that exact heading (`LIMITS_HEADING`, the
wiki's convention, checked against `seed/docs` by a test), as `section_limites` (`wiki:<n>`, in the refs:
citable this turn), and its page's other sections by key and heading (`autres_sections`: what to read next
with `get_object`, not cited before). So a question about what the wiki says of a module's limits is
answered with a wiki cite, not from the catalogue alone. Keys the lines write (« BL-30 ») go through
`readers/knowledge.py`'s `keys_in_lines` like any knowledge text.
"""

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import Select, func, select

from app.assistant.refs import Known, ObjectRef, Refs, fits_name, name_words
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.ports import AccountCount, CustomerAccount
from app.assistant.tools.readers.counts import account_number
from app.assistant.tools.readers.knowledge import keys_in_lines
from app.assistant.tools.result import ToolError, ToolResult, merge_refs
from app.assistant.tools.rows import amount, day, keyed
from app.assistant.tools.text import model_text
from app.changes.shown import request_title, theme_label
from app.db.models import Account, CustomerRequest, Evidence, Feedback, Theme, feedback_theme
from app.domain.vocabulary import Segment
from app.screens.feed import MAX_DAYS, AccountRow, FeedFilters, period_start
from app.seed.world import Account as CanonAccount
from app.seed.world import Module

ModuleStatus = Literal["disponible", "partiel", "absent"]
MODULE_STATUSES: tuple[ModuleStatus, ...] = ("disponible", "partiel", "absent")
Health = Literal["vert", "orange", "rouge"]
PlanId = Literal["free", "team", "business", "enterprise"]  # `seed/world/company.yaml` plans
AccountSort = Literal["retours", "recents", "sieges", "mrr"]

MAX_ACCOUNTS = 10
RECENT_DAYS = 30  # an account's « recent » feedback, on the demo clock
MAX_THEMES = 5
MAX_REQUESTS = 5
NAME_CHARS = 120
LINE_CHARS = 200

LIMITS_HEADING = "{name} : limites connues"  # the wiki's heading of a module's known limits (seed/docs)
MAX_PAGE_SECTIONS = 12
NO_WIKI_PAGE = (
    "aucune page du wiki trouvée pour ce module dans l'index : ne cite aucune section du wiki ; les lignes "
    "ci-dessus viennent du catalogue du produit"
)
WIKI_NOTE = (
    "limites et fonctionnalites : le catalogue du produit ; section_limites : la section du wiki qui les "
    "écrit, citable ; autres_sections : la page du wiki du module, à lire avec get_object avant de les citer"
)
MODULES_NOTE = (
    "statut : disponible, partiel (une partie seulement), absent ; les retours ne sont pas rattachés aux "
    "modules : pour les compter, passe par un thème (get_themes, count_feedback)"
)
ACCOUNTS_NOTE = (
    "retours : tous les retours du compte (le même nombre que count_feedback pour ce compte) ; "
    "retours_recents : ceux de la période ; par_type : un retour compte sous chacun de ses types (un retour "
    "qui demande une fonctionnalité et signale un bug est dans les deux) ; sante : la santé du compte suivie "
    "par l'équipe (vert, orange, rouge) ; mrr_eur : revenu mensuel récurrent, en euros"
)
NO_ACCOUNT = "aucun compte ne passe ces filtres : essaie sans filtre, ou une autre partie du nom"


# ── What code knows for the resolver (pure) ─────────────────────────────────────────────────────────


def account_names(accounts: Iterable[AccountRow]) -> dict[str, int]:
    """Each account's full name → its number (ACC-05: 5). Two accounts of one folded name: neither is named
    (code never picks)."""
    by_name: dict[str, list[int]] = {}
    for a in accounts:
        by_name.setdefault(" ".join(name_words(a.name)), []).append(account_number(a.id))
    return {name: numbers[0] for name, numbers in by_name.items() if name and len(numbers) == 1}


def module_names(modules: Iterable[Module]) -> dict[str, str]:
    """Each module's key as words (« gantt », « spart ai ») and its name when it has two words or more
    (« Vue Gantt »; not « Recherche », a plain word) → its key."""
    names: dict[str, str] = {}
    for m in modules:
        names[m.id.replace("_", " ")] = m.id
        if len(name_words(m.name)) > 1:
            names[" ".join(name_words(m.name))] = m.id
    return names


def canon_known(known: Known, accounts: Iterable[AccountRow], modules: Iterable[Module]) -> Known:
    """`known` with the accounts' and the modules' names the prefetch resolves."""
    return replace(known, accounts=account_names(accounts), modules=module_names(modules))


# ── Accounts: SQL (compiled in the tests) and the canon's facts ─────────────────────────────────────


def accounts_query() -> Select[*tuple[Any, ...]]:
    """René's accounts: the company and its contract, never its e-mail domain."""
    return select(
        Account.id, Account.name, Account.segment, Account.plan, Account.mrr, Account.seats
    ).order_by(Account.id)


def account_themes_query(account_id: str, limit: int = MAX_THEMES) -> Select[*tuple[Any, ...]]:
    """The themes an account's feedback sits in, the largest first (SQL `count`, ties by id)."""
    n = func.count()
    return (
        select(Theme.id, theme_label(), n)
        .select_from(feedback_theme)
        .join(Feedback, Feedback.id == feedback_theme.c.feedback_id)
        .join(Theme, Theme.id == feedback_theme.c.theme_id)
        .where(Feedback.account_id == account_id)
        .group_by(Theme.id)  # the label depends on the id (its row's key)
        .order_by(n.desc(), Theme.id)
        .limit(limit)
    )


def account_requests_query(account_id: str, limit: int = MAX_REQUESTS) -> Select[*tuple[Any, ...]]:
    """The requests an account's feedback is evidence for, the most supported first (ties by id)."""
    n = func.count()
    return (
        select(CustomerRequest.id, request_title(), CustomerRequest.kind, n)
        .select_from(Evidence)
        .join(Feedback, Feedback.id == Evidence.feedback_id)
        .join(CustomerRequest, CustomerRequest.id == Evidence.request_id)
        .where(Feedback.account_id == account_id)
        .group_by(CustomerRequest.id)  # title and kind depend on the id (its row's key)
        .order_by(n.desc(), CustomerRequest.id)
        .limit(limit)
    )


def request_accounts_query(request_id: int) -> Select[*tuple[Any, ...]]:
    """The accounts behind a request's evidence, the most feedback first (ties by key), all of them: the
    distinct accounts the request's `accounts` counts (a feedback of no account is in none), so « qui sont les
    clients derrière ? » is answered from code's list, not from a few feedback read by hand."""
    n = func.count(Evidence.feedback_id.distinct())
    return (
        select(Account.id, Account.name, Account.segment, n)
        .select_from(Evidence)
        .join(Feedback, Feedback.id == Evidence.feedback_id)
        .join(Account, Account.id == Feedback.account_id)
        .where(Evidence.request_id == request_id)
        .group_by(Account.id)  # name and segment depend on the id (its row's key)
        .order_by(n.desc(), Account.id)
    )


def request_account_rows(accounts: Sequence[AccountCount], limit: int) -> list[dict[str, Any]]:
    """The first `limit` accounts of a request as its object lists them: key, name, segment, its feedback."""
    return [
        {
            **keyed("account", account_number(a.id), model_text(a.name, NAME_CHARS)),
            "segment": a.segment,
            "retours": a.feedback,
        }
        for a in accounts[:limit]
    ]


def last_feedback_query(account_id: str) -> Select[*tuple[Any, ...]]:
    """The date of an account's newest feedback."""
    return select(func.max(Feedback.received_at)).where(Feedback.account_id == account_id)


def with_canon(rows: Iterable[tuple[Any, ...]], canon: Sequence[CanonAccount]) -> list[CustomerAccount]:
    """René's account rows (`accounts_query`) with the canon's health, industry, city and since, by key; the
    canon's contacts are not read."""
    facts = {a.id: a for a in canon}
    out: list[CustomerAccount] = []
    for key, name, segment, plan, mrr, seats in rows:
        row: dict[str, Any] = {
            "id": key,
            "name": name,
            "segment": str(segment),  # validated against the vocabulary
            "plan": plan,
            "seats": seats,
            "mrr_eur": mrr,
        }
        if (fact := facts.get(key)) is not None:
            row |= {
                "health": fact.health,
                "industry": fact.industry,
                "city": fact.city,
                "since": fact.customer_since,
            }
        out.append(CustomerAccount.model_validate(row))
    return out


# ── Modules (pure) ──────────────────────────────────────────────────────────────────────────────────


def find_module(asked: str, modules: Sequence[Module]) -> Module:
    """The one module `asked` names: its key (`gantt`, `spart_ai`, `spart ai`), its name, or the only name
    that fits. Several fit: a `ToolError` listing them, never a guess; none: the keys there are."""
    key = "_".join(name_words(asked))
    if by_key := [m for m in modules if m.id == key]:
        return by_key[0]
    words = name_words(asked)
    exact = [m for m in modules if name_words(m.name) == words]
    candidates = exact or [m for m in modules if words and fits_name(words, m.name)]
    if len(candidates) == 1:
        return candidates[0]
    shown = model_text(asked, 80)
    if not candidates:
        keys = ", ".join(m.id for m in modules)
        raise ToolError(f"aucun module ne s'appelle « {shown} » : les modules sont {keys}")
    listed = " ; ".join(f"{model_text(m.name, NAME_CHARS)} ({m.id})" for m in candidates)
    raise ToolError(
        f"« {shown} » désigne plusieurs modules : {listed}. Ne choisis pas : rappelle avec sa clé"
    )


def module_row(m: Module) -> dict[str, Any]:
    """A module as `get_product_modules` lists it."""
    return {
        "ref": str(ObjectRef("module", m.id)),
        "type": "module",
        "label": model_text(m.name, NAME_CHARS),
        "statut": m.status,
        "limites": [model_text(line, LINE_CHARS) for line in m.known_limits],
    }


def module_view(m: Module) -> dict[str, Any]:
    """One module: its row and its features."""
    return {**module_row(m), "fonctionnalites": [model_text(line, LINE_CHARS) for line in m.features]}


async def _module_result(m: Module, env: ToolEnv) -> ToolResult:
    """One module: its catalogue view, its lines' keys checked (ADR-072), and its wiki page's sections."""
    view = module_view(m)
    view["limites"], limit_refs = await keys_in_lines(view["limites"], env)
    view["fonctionnalites"], feature_refs = await keys_in_lines(view["fonctionnalites"], env)
    wiki, wiki_refs, links = await _module_wiki(m, env)
    data = {**view, **wiki, "note": MODULES_NOTE}
    refs = merge_refs(limit_refs, feature_refs, wiki_refs)
    return ToolResult(data=data, refs=refs, count=1, links=links)


async def _module_wiki(m: Module, env: ToolEnv) -> tuple[dict[str, Any], Refs, dict[str, str]]:
    """The module's limits section on its wiki page (citable) and the page's other sections (to read next),
    by key and heading; or a note that the index holds no such page."""
    heading = LIMITS_HEADING.format(name=m.name)
    found = await env.data.knowledge_headed([heading], source="wiki", lang="fr")
    if not found:
        return {"section_limites": None, "note_wiki": NO_WIKI_PAGE}, {}, {}
    limits = found[0]
    page = await env.data.knowledge_section(limits.id)
    others = [] if page is None else [s for s in page.page_sections if s.id != limits.id]
    data = {
        "section_limites": {
            **keyed("wiki", limits.id, model_text(limits.heading, NAME_CHARS)),
            "page": model_text(limits.page_title, NAME_CHARS),
        },
        "autres_sections": [
            keyed("wiki", s.id, model_text(s.heading, NAME_CHARS)) for s in others[:MAX_PAGE_SECTIONS]
        ],
        "note_wiki": WIKI_NOTE,
    }
    return data, {"wiki": [limits.id]}, {f"wiki:{limits.id}": limits.url}


# ── get_product_modules ─────────────────────────────────────────────────────────────────────────────


class GetProductModulesArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: ModuleStatus | None = Field(
        None, description="seulement les modules de ce statut : disponible, partiel, absent"
    )
    module: str | None = Field(
        None,
        min_length=2,
        max_length=80,
        description="un seul module, avec ses fonctionnalités : sa clé (gantt) ou son nom (Vue Gantt)",
    )


async def get_product_modules(args: GetProductModulesArgs, env: ToolEnv) -> ToolResult:
    """The catalogue's modules with their status and limits, or one module whole (`module`)."""
    modules = env.data.modules()
    if args.module is not None:
        return await _module_result(find_module(args.module, modules), env)
    shown = [m for m in modules if args.status in (None, m.status)]
    statuses = Counter(m.status for m in modules)
    rows, refs = await module_rows(shown, env)
    data = {
        "filtre": {} if args.status is None else {"statut": args.status},
        "total": len(shown),
        "par_statut": {s: statuses[s] for s in MODULE_STATUSES},
        "items": rows,
        "note": MODULES_NOTE,
    }
    return ToolResult(data=data, refs=refs, count=len(shown))


async def module_rows(modules: Sequence[Module], env: ToolEnv) -> tuple[list[dict[str, Any]], Refs]:
    """Modules as a list shows them, the keys their limits write checked (ADR-072, ADR-075): « BL-30 » becomes
    « CAD-<m> (aussi nommé BL-30) » with CAD-<m> in the refs. Both sets' lists read them here, so v1 and v2
    show the same keys."""
    rows = [module_row(m) for m in modules]
    quoted: list[Refs] = []
    for row in rows:
        row["limites"], refs = await keys_in_lines(row["limites"], env)
        quoted.append(refs)
    return rows, merge_refs(*quoted)


async def fetch_module(ref: ObjectRef, env: ToolEnv, lens: str | None) -> ToolResult:
    """`get_object("module:gantt")`: the module's view of `get_product_modules(module="gantt")`."""
    try:
        module = find_module(str(ref.id), env.data.modules())
    except ToolError as e:
        raise ToolError(f"{e} ; la liste : get_product_modules") from e
    return await _module_result(module, env)


# ── Accounts (pure) ─────────────────────────────────────────────────────────────────────────────────


def account_row(a: CustomerAccount) -> dict[str, Any]:
    """The company as the chat shows it, by its key (ACC-05): no person, no e-mail domain."""
    return {
        **keyed("account", account_number(a.id), model_text(a.name, NAME_CHARS)),
        "segment": a.segment,
        "offre": a.plan,
        "sieges": a.seats,
        "mrr_eur": a.mrr_eur,
        "sante": a.health,
    }


def ranked_accounts(
    accounts: Iterable[CustomerAccount],
    sort: AccountSort,
    totals: Mapping[str, int],
    recents: Mapping[str, int],
) -> list[CustomerAccount]:
    """The accounts by `sort`, the largest first; ties: the most feedback, then the name (code, rule 1)."""

    def figure(a: CustomerAccount) -> int:
        match sort:
            case "retours":
                return totals.get(a.id, 0)
            case "recents":
                return recents.get(a.id, 0)
            case "sieges":
                return a.seats
            case "mrr":
                return a.mrr_eur

    return sorted(accounts, key=lambda a: (-figure(a), -totals.get(a.id, 0), a.name))


def _by_account(groups: Iterable[tuple[str | None, int]]) -> dict[str, int]:
    """A count split by account, as account id → feedback; the feedback of no account left out."""
    return {account: n for account, n in groups if account is not None}


def _period(days: int) -> str:
    """The recent period, in French words."""
    return "le dernier jour" if days == 1 else f"les {days} derniers jours"


# ── list_accounts ───────────────────────────────────────────────────────────────────────────────────


class ListAccountsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    segment: Segment | None = Field(None, description="seulement les comptes de ce segment")
    plan: PlanId | None = Field(None, description="seulement les comptes de cette offre")
    health: Health | None = Field(
        None, description="seulement les comptes de cette santé : vert, orange, rouge"
    )
    query: str | None = Field(
        None, min_length=2, max_length=80, description="une partie du nom du compte (« hexalis »)"
    )
    days: int = Field(
        RECENT_DAYS, ge=1, le=MAX_DAYS, description="la période des retours récents : les N derniers jours"
    )
    sort: AccountSort = Field(
        "retours",
        description="trier par retours (au total), recents (sur la période), sieges ou mrr ; le plus grand "
        "d'abord",
    )
    limit: int = Field(MAX_ACCOUNTS, description="nombre de comptes, 10 au plus")

    @field_validator("limit")
    @classmethod
    def _cap(cls, value: int) -> int:
        return max(1, min(value, MAX_ACCOUNTS))


def _filters_shown(args: ListAccountsArgs) -> dict[str, Any]:
    """The filters given, as the result shows them (French names, the name asked defused)."""
    shown: dict[str, str | None] = {"segment": args.segment, "offre": args.plan, "sante": args.health}
    if args.query is not None:
        shown["nom"] = model_text(args.query, 80)
    return {k: v for k, v in shown.items() if v is not None}


@dataclass(frozen=True)
class AccountsFound:
    """Every account the filters keep, sorted (`ranked_accounts`), each as a list shows it with its counts."""

    rows: list[dict[str, Any]]
    numbers: list[int]  # each row's account number (ACC-05: 5), in the rows' order
    since: datetime | None  # the start of the recent period


async def find_accounts(env: ToolEnv, args: ListAccountsArgs) -> AccountsFound:
    """The accounts `list_accounts` lists, all of them (v2's `list_items` pages through them)."""
    data = env.data
    since = period_start(data.clock(), args.days)
    # Flux's count split by account: what `count_feedback(account=…)` gives for each one, for all time and
    # for the period.
    totals = _by_account((await data.count_feedback(FeedFilters(), "account")).groups)
    recents = _by_account((await data.count_feedback(FeedFilters(since=since), "account")).groups)
    asked = name_words(args.query or "")
    pool = [
        a
        for a in await data.customer_accounts()
        if args.segment in (None, a.segment)
        and args.plan in (None, a.plan)
        and args.health in (None, a.health)
        and (not asked or fits_name(asked, a.name))
    ]
    found = ranked_accounts(pool, args.sort, totals, recents)
    rows = [
        {**account_row(a), "retours": totals.get(a.id, 0), "retours_recents": recents.get(a.id, 0)}
        for a in found
    ]
    return AccountsFound(rows, [account_number(a.id) for a in found], since)


async def list_accounts(args: ListAccountsArgs, env: ToolEnv) -> ToolResult:
    """The first `limit` accounts the filters keep, with their feedback counted as Flux counts it."""
    found = await find_accounts(env, args)
    shown = found.rows[: args.limit]
    out: dict[str, Any] = {
        "filtres": _filters_shown(args),
        "periode": _period(args.days),
        "depuis": day(found.since),
        "tri": args.sort,
        "total": len(found.rows),
        "count": len(shown),
        "items": shown,
        "note": ACCOUNTS_NOTE if found.rows else NO_ACCOUNT,
    }
    refs = merge_refs({"account": found.numbers[: args.limit]})
    return ToolResult(data=out, refs=refs, count=len(shown))


# ── get_object("ACC-05") ────────────────────────────────────────────────────────────────────────────


async def fetch_account(ref: ObjectRef, env: ToolEnv, lens: str | None) -> ToolResult:
    """The company, its feedback counted as `count_feedback` counts it, its top themes and requests."""
    assert isinstance(ref.id, int)  # `parse_ref` gives an account the number of its key
    data = env.data
    account = next((a for a in await data.customer_accounts() if account_number(a.id) == ref.id), None)
    if account is None:
        raise ToolError(f"le compte {ref} n'existe pas : trouve-le avec list_accounts")
    mine = FeedFilters(account_id=account.id)  # the filter `count_feedback(account=…)` builds
    counted = await data.count_feedback(mine, "kind")
    since = period_start(data.clock(), RECENT_DAYS)
    recent = await data.count_feedback(replace(mine, since=since), None)
    activity = await data.account_activity(account.id)
    out = {
        **account_row(account),
        "secteur": None if account.industry is None else model_text(account.industry, NAME_CHARS),
        "ville": None if account.city is None else model_text(account.city, NAME_CHARS),
        "client_depuis": account.since,
        "retours": counted.total,
        "par_type": [{"type": kind or "non analysé", "retours": n} for kind, n in counted.groups],
        "periode": _period(RECENT_DAYS),
        "retours_recents": recent.total,
        "dernier_retour": day(activity.last_at),
        "themes": [
            {**keyed("theme", t.id, model_text(t.label, NAME_CHARS)), "retours": t.feedback}
            for t in activity.themes
        ],
        "requests": [
            {**keyed("request", r.id, model_text(r.title, NAME_CHARS)), "kind": r.kind, "retours": r.feedback}
            for r in activity.requests
        ],
        # the total and the sample shown, in one place (its lists are its largest, not all)
        "taille": f"{amount(counted.total, 'retour', 'retours')} au total ; montrés : "
        f"{amount(len(activity.themes), 'thème', 'thèmes')} et "
        f"{amount(len(activity.requests), 'demande', 'demandes')}, ceux où il a le plus de retours",
        "note": ACCOUNTS_NOTE,
    }
    refs = merge_refs(
        {"account": [ref.id]},
        {"theme": [t.id for t in activity.themes]},
        {"request": [r.id for r in activity.requests]},
    )
    return ToolResult(data=out, refs=refs, count=1)
