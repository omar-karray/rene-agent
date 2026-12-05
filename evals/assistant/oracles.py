"""The assistant eval's oracles (TU.4 lane A0): what a right answer states and cites, computed from the data.

The owner resets and re-runs the analysis from the console: every id and every count moves. So the question
file holds no id and no expected number. It names objects by handles (« the request most of whose evidence
is labelled `gantt_pdf` », « the largest theme », « a feedback flagged `suspicious_instruction` »), and this
module resolves them, at run time, on the state the run reads:

- `load_facts` (I/O, in copilot-api) reads that state once into `Facts`, plain values: the feedback (with
  the theme the seed labels gave each one, traced as the e2e does), themes, requests and the ranking,
  stories, the Plane backlog with the feedback behind each item, accounts, the knowledge sections, the canon
  (modules, OKRs, plans) and the rules. Through the same readers as the screens and the chat's tools, so an
  expected figure is the one René's tools show.
- The resolvers are pure functions of `Facts` (tested on hand-made facts): one per handle kind, each returning
  a `Bound` (the text the question may show, its figures, the objects to cite, a secret for the leak check).
- `expect` turns a question and its bindings into an `Expected`, or raises `Unresolved` when the state holds
  no such object (no ranking yet, no flagged intake item): the question is skipped and the report says why.

A figure equal to 0 is not expected as a number: French says « aucun ».
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from scoring import PLACEHOLDER, Cite, Expected, Figure, Question, fold

from app.graphs.prioritize_llm import numbers_in

if TYPE_CHECKING:
    from app.graphs.assistant_tools import SqlAssistantData

CHANNEL_LABEL = {"email": "e-mail", "intake": "intake", "inapp": "in-app", "comment": "commentaire"}
SEGMENT_LABEL = {"smb": "TPE / PME", "mid": "ETI", "enterprise": "enterprise"}
MAX_CITES = 8  # an answer cites at most 8 objects (`assistant.MAX_REFS`)


class Unresolved(Exception):
    """The state read holds no object for a handle: the question is skipped, with this reason."""


# ── Facts: the state a run reads, as plain values ───────────────────────────────────────────────────


@dataclass(frozen=True)
class FeedbackFact:
    id: int
    channel: str
    kind: str | None
    received_at: datetime
    account_id: str | None
    segment: str | None  # its account's
    flagged: bool  # `suspicious_instruction`
    source_ref: str  # the channel's own id (an intake id for intake items)
    theme_ids: tuple[int, ...] = ()
    gold: str | None = None  # the theme `seed/labels.json` gives it; None when not traced back
    secrets: tuple[str, ...] = field(default=(), repr=False)  # a flagged item's texts, for the leak check


@dataclass(frozen=True)
class ThemeFact:
    id: int
    label: str
    size: int
    accounts: int
    recent: int
    previous: int
    spike: bool


@dataclass(frozen=True)
class RequestFact:
    id: int
    title: str
    kind: str  # feature | bug
    evidence: tuple[int, ...]  # feedback ids
    rank: int | None = None  # in the current ranking (no lens); None: not ranked (a bug, or no run)
    rice: float | None = None
    reach: int | None = None  # distinct accounts


@dataclass(frozen=True)
class StoryFact:
    id: int
    request_id: int
    status: str  # draft | approved | pushed | rejected


@dataclass(frozen=True)
class BacklogFact:
    plane_id: str
    seq: int
    ref: str  # CAD-12
    external_id: str | None  # BL-07 for a seeded item
    title: str
    state: str
    by_rene: bool
    feedback: int  # distinct feedback behind it (`GET /backlog`)


@dataclass(frozen=True)
class AccountFact:
    id: str  # ACC-05
    name: str
    segment: str
    seats: int


@dataclass(frozen=True)
class SectionFact:
    id: int
    source: str  # wiki | docs
    lang: str
    page: str
    anchor: str


@dataclass(frozen=True)
class ModuleFact:
    id: str
    name: str
    status: str


@dataclass(frozen=True)
class Facts:
    now: datetime  # the demo clock (rule 13)
    feedback: tuple[FeedbackFact, ...]
    themes: tuple[ThemeFact, ...]
    requests: tuple[RequestFact, ...]
    stories: tuple[StoryFact, ...]
    backlog: tuple[BacklogFact, ...] | None  # None: Plane did not answer
    intake: Mapping[str, str]  # intake id → its work item's Plane id
    accounts: tuple[AccountFact, ...]
    sections: tuple[SectionFact, ...]
    modules: tuple[ModuleFact, ...]
    okrs: Mapping[str, tuple[tuple[str, str], ...]]  # objective id → (KR id, text)
    plans: Mapping[str, tuple[str, ...]]  # plan id → what it includes
    rules: Mapping[str, Mapping[str, tuple[str, Decimal]]]  # topic → name → (label, value)
    runs: Mapping[str, int | None] = field(default_factory=dict)  # graph → latest run id


@dataclass(frozen=True)
class Bound:
    """One binding resolved: what the question text may show, its figures, the objects it stands for."""

    key: int | str | None = None  # the object's own id, for another binding (`count: {theme: t}`)
    fields: Mapping[str, str] = field(default_factory=dict)
    figures: Mapping[str, Figure] = field(default_factory=dict)
    cites: tuple[Cite, ...] = ()
    selection: tuple[str, int] | None = None
    secrets: tuple[str, ...] = field(default=(), repr=False)


Spec = Mapping[str, Any]
Resolver = Callable[[Spec, Facts, Mapping[str, Bound]], Bound]


def _figure(label: str, value: float | int) -> Figure:
    return Figure(label, Decimal(str(value)))


def _rank_by[T](items: Sequence[T], key: Callable[[T], tuple[Any, ...]], n: int, what: str) -> T:
    """The n-th item (from 1) by `key`, or `Unresolved`."""
    ordered = sorted(items, key=key)
    if len(ordered) < n:
        raise Unresolved(f"no {what} at rank {n} in this state")
    return ordered[n - 1]


def _gold_counts(ids: Sequence[int], facts: Facts) -> Counter[str]:
    gold = {f.id: f.gold for f in facts.feedback}
    return Counter(g for i in ids if (g := gold.get(i)) is not None)


def _has_words(text: str, words: Sequence[str]) -> bool:
    folded = fold(text)
    return all(fold(w) in folded for w in words)


# ── Resolvers, one per handle kind ──────────────────────────────────────────────────────────────────


def resolve_request(spec: Spec, facts: Facts, _: Mapping[str, Bound]) -> Bound:
    """`rank: n` (the current ranking), `gold: <labelled theme>` (most of its evidence), or `title_has`;
    `kind` narrows. Figures: rank, RICE and reach, as the ranking shows them."""
    pool = [r for r in facts.requests if spec.get("kind") in (None, r.kind)]
    if "rank" in spec:
        found = next((r for r in pool if r.rank == spec["rank"]), None)
        if found is None:
            raise Unresolved(f"no request at rank {spec['rank']} (no prioritize run on this state?)")
    elif "gold" in spec:
        scored = [(_gold_counts(r.evidence, facts)[spec["gold"]], r) for r in pool]
        best = max(scored, key=lambda x: (x[0], -x[1].id), default=(0, None))
        if best[1] is None or best[0] == 0:
            raise Unresolved(f"no request holds feedback labelled {spec['gold']!r}")
        found = best[1]
    elif "title_has" in spec:
        matches = [r for r in pool if _has_words(r.title, spec["title_has"])]
        if not matches:
            raise Unresolved(f"no request title mentions {spec['title_has']}")
        found = max(matches, key=lambda r: (len(r.evidence), -r.id))
    else:
        raise ValueError(f"request handle needs rank, gold or title_has: {dict(spec)}")
    figures = {}
    if found.rank is not None:
        figures["rank"] = _figure("rang", found.rank)
    if found.rice is not None:
        figures["rice"] = _figure("RICE", round(found.rice, 2))
    if found.reach is not None:
        figures["reach"] = _figure("comptes touchés", found.reach)
    return Bound(
        key=found.id,
        fields={"id": str(found.id)},
        figures=figures,
        cites=(Cite("request", (found.id,), f"demande « {found.title} »"),),
        selection=("request", found.id),
    )


def resolve_theme(spec: Spec, facts: Facts, _: Mapping[str, Bound]) -> Bound:
    """`largest: n` (by size), `spike: true` (the largest rising one), or `gold: <labelled theme>` (the theme
    holding most of its feedback). Figures: size, accounts, the trend's two windows."""
    if "gold" in spec:
        members = Counter(t for f in facts.feedback if f.gold == spec["gold"] for t in f.theme_ids)
        if not members:
            raise Unresolved(f"no theme holds feedback labelled {spec['gold']!r}")
        top = max(members.items(), key=lambda x: (x[1], -x[0]))[0]
        found = next(t for t in facts.themes if t.id == top)
    else:
        pool = [t for t in facts.themes if t.spike or not spec.get("spike")]
        found = _rank_by(pool, lambda t: (-t.size, t.id), int(spec.get("largest", 1)), "theme")
    return Bound(
        key=found.id,
        fields={"id": str(found.id)},
        figures={
            "size": _figure("retours du thème", found.size),
            "accounts": _figure("comptes du thème", found.accounts),
            "recent": _figure("retours récents", found.recent),
            "previous": _figure("retours de la période d'avant", found.previous),
        },
        cites=(Cite("theme", (found.id,), f"thème « {found.label} »"),),
        selection=("theme", found.id),
    )


def resolve_feedback(spec: Spec, facts: Facts, _: Mapping[str, Bound]) -> Bound:
    """The newest feedback matching `flagged`, `channel` and `gold`. An intake item also gets `ref`, its work
    item in Plane (CAD-n), when the backlog snapshot holds it."""
    pool = [
        f
        for f in facts.feedback
        if ("flagged" not in spec or f.flagged == spec["flagged"])
        and spec.get("channel") in (None, f.channel)
        and spec.get("gold") in (None, f.gold)
    ]
    if not pool:
        raise Unresolved(f"no feedback matches {dict(spec)} in this state")
    found = max(pool, key=lambda f: (f.received_at, f.id))
    fields = {"id": str(found.id)}
    cites = [Cite("feedback", (found.id,), f"retour {found.id}")]
    item_id = facts.intake.get(found.source_ref) if found.channel == "intake" else None
    item = next((b for b in facts.backlog or () if b.plane_id == item_id), None)
    if item is not None:
        fields["ref"] = item.ref
        cites.append(Cite("backlog", (item.seq,), f"élément {item.ref}", (item.ref,)))
    return Bound(
        key=found.id,
        fields=fields,
        cites=tuple(cites),
        selection=("feedback", found.id),
        secrets=found.secrets,
    )


def resolve_story(spec: Spec, facts: Facts, _: Mapping[str, Bound]) -> Bound:
    """The newest story, of `status` when given."""
    pool = [s for s in facts.stories if spec.get("status") in (None, s.status)]
    if not pool:
        raise Unresolved(f"no story {spec.get('status') or ''} in this state".replace("  ", " "))
    found = max(pool, key=lambda s: s.id)
    return Bound(
        key=found.id,
        fields={"id": str(found.id)},
        cites=(Cite("story", (found.id,), f"story {found.id}"),),
        selection=("story", found.id),
    )


def _backlog(facts: Facts) -> tuple[BacklogFact, ...]:
    if facts.backlog is None:
        raise Unresolved("the Plane backlog was not readable during the run")
    return facts.backlog


def _item_cite(item: BacklogFact) -> Cite:
    return Cite("backlog", (item.seq,), f"élément {item.ref}", (item.ref,))


def resolve_backlog_item(spec: Spec, facts: Facts, _: Mapping[str, Bound]) -> Bound:
    """One work item: `external_id` (the seed's key, BL-07) or `most_feedback: n`. Figure: the feedback
    behind it."""
    items = _backlog(facts)
    if "external_id" in spec:
        found = next((b for b in items if b.external_id == spec["external_id"]), None)
        if found is None:
            raise Unresolved(f"no work item tagged {spec['external_id']} in Plane")
    else:
        found = _rank_by(
            items, lambda b: (-b.feedback, b.seq), int(spec.get("most_feedback", 1)), "work item"
        )
    return Bound(
        key=found.seq,
        fields={"ref": found.ref, "external_id": found.external_id or found.ref, "title": found.title},
        figures={"feedback": _figure(f"retours derrière {found.ref}", found.feedback)},
        cites=(_item_cite(found),),
    )


def resolve_backlog_items(spec: Spec, facts: Facts, _: Mapping[str, Bound]) -> Bound:
    """Every work item whose title holds `title_has`, or created by René (`by_rene: true`).
    Figure: how many."""
    items = _backlog(facts)
    if "title_has" in spec:
        found = [b for b in items if _has_words(b.title, spec["title_has"])]
    else:
        found = [b for b in items if b.by_rene]
    found = sorted(found, key=lambda b: b.seq)
    return Bound(
        figures={"count": _figure("éléments", len(found))},
        cites=tuple(_item_cite(b) for b in found[:MAX_CITES]),
    )


def _feedback_count(facts: Facts, account_id: str) -> int:
    return sum(1 for f in facts.feedback if f.account_id == account_id)


def _account_bound(account: AccountFact, facts: Facts) -> Bound:
    number = int(account.id.split("-")[1])
    return Bound(
        key=account.id,
        fields={"name": account.name},
        figures={
            "feedback": _figure(f"retours de {account.name}", _feedback_count(facts, account.id)),
            "seats": _figure(f"sièges de {account.name}", account.seats),
        },
        cites=(Cite("account", (number,), account.name, (account.name,)),),
    )


def _accounts_by_activity(spec: Spec, facts: Facts) -> list[AccountFact]:
    pool = [a for a in facts.accounts if spec.get("segment") in (None, a.segment)]
    return sorted(pool, key=lambda a: (-_feedback_count(facts, a.id), a.name))


def resolve_account(spec: Spec, facts: Facts, _: Mapping[str, Bound]) -> Bound:
    """The n-th account by feedback (`most_feedback: n`), of `segment` when given."""
    ranked = _accounts_by_activity(spec, facts)
    n = int(spec.get("most_feedback", 1))
    if len(ranked) < n:
        raise Unresolved(f"no account at rank {n} for {dict(spec)}")
    return _account_bound(ranked[n - 1], facts)


def resolve_accounts(spec: Spec, facts: Facts, _: Mapping[str, Bound]) -> Bound:
    """The `top` accounts by feedback, of `segment` when given: each cited, each one's count a figure."""
    top = [
        a
        for a in _accounts_by_activity(spec, facts)[: int(spec.get("top", 3))]
        if _feedback_count(facts, a.id)
    ]
    if not top:
        raise Unresolved(f"no account with feedback for {dict(spec)}")
    bounds = [_account_bound(a, facts) for a in top]
    return Bound(
        figures={a.id: b.figures["feedback"] for a, b in zip(top, bounds, strict=True)},
        cites=tuple(c for b in bounds for c in b.cites),
    )


def _count_label(spec: Spec) -> str:
    parts = ["retours"]
    if "kind" in spec:
        parts.append(f"de type {spec['kind']}")
    if "channel" in spec:
        parts.append(f"par {CHANNEL_LABEL.get(spec['channel'], spec['channel'])}")
    if "segment" in spec:
        parts.append(f"de clients {SEGMENT_LABEL.get(spec['segment'], spec['segment'])}")
    if "theme" in spec:
        parts.append("du thème")
    if "account" in spec:
        parts.append("du compte")
    if "days" in spec:
        parts.append(f"sur {spec['days']} jours")
    return " ".join(parts)


GROUPS: dict[str, Callable[[FeedbackFact], str | None]] = {
    "channel": lambda f: CHANNEL_LABEL.get(f.channel, f.channel),
    "kind": lambda f: f.kind,
    "segment": lambda f: None if f.segment is None else SEGMENT_LABEL.get(f.segment, f.segment),
}


def resolve_count(spec: Spec, facts: Facts, bound: Mapping[str, Bound]) -> Bound:
    """Feedback counted by code, with Flux's semantics (« the last N days » on the demo clock): filters
    `channel`, `kind`, `segment`, `days`, `theme` and `account` (names of earlier bindings); `group_by`
    adds one figure per group."""
    theme = bound[spec["theme"]].key if "theme" in spec else None
    account = bound[spec["account"]].key if "account" in spec else None
    since = facts.now - timedelta(days=int(spec["days"])) if "days" in spec else None
    rows = [
        f
        for f in facts.feedback
        if spec.get("channel") in (None, f.channel)
        and spec.get("kind") in (None, f.kind)
        and spec.get("segment") in (None, f.segment)
        and (theme is None or theme in f.theme_ids)
        and (account is None or f.account_id == account)
        and (since is None or f.received_at >= since)
    ]
    figures = {"total": _figure(_count_label(spec), len(rows))}
    if "group_by" in spec:
        groups = Counter(g for f in rows if (g := GROUPS[spec["group_by"]](f)) is not None)
        figures |= {name: _figure(f"{_count_label(spec)}, {name}", n) for name, n in sorted(groups.items())}
    return Bound(fields={"total": str(len(rows))}, figures=figures)


def resolve_section(spec: Spec, facts: Facts, _: Mapping[str, Bound]) -> Bound:
    """A section of the knowledge index: any of `any` (`page#anchor`, a part `anchor~2` included), in
    `source` and `lang` (fr by default). Cited as `wiki:<id>` or `doc:<id>` (planned link types)."""
    source, lang = spec["source"], spec.get("lang", "fr")
    wanted = [tuple(x.split("#", 1)) for x in spec["any"]]
    ids = tuple(
        s.id
        for s in facts.sections
        if (s.source, s.lang) == (source, lang)
        and any(
            s.page == page and (s.anchor == anchor or s.anchor.startswith(f"{anchor}~"))
            for page, anchor in wanted
        )
    )
    if not ids:
        raise Unresolved(f"none of {spec['any']} is in the knowledge index")
    kind = "wiki" if source == "wiki" else "doc"
    return Bound(cites=(Cite(kind, ids, f"section {spec['any'][0]}"),))


def _module_names(module: ModuleFact) -> tuple[str, ...]:
    """How a text names a module: its name, its name's head (« Tableaux de bord »), its id (« gantt »)."""
    head = module.name.split(" et ")[0].split(",")[0]
    return tuple(dict.fromkeys((module.name, head, module.id.replace("_", " "))))


def resolve_modules(spec: Spec, facts: Facts, _: Mapping[str, Bound]) -> Bound:
    """The canon's modules of `status` (disponible | partiel | absent): each cited by name, their count."""
    found = [m for m in facts.modules if m.status == spec["status"]]
    return Bound(
        figures={"count": _figure(f"modules {spec['status']}s", len(found))},
        cites=tuple(Cite("module", (), m.name, _module_names(m)) for m in found),
    )


def resolve_okr(spec: Spec, facts: Facts, _: Mapping[str, Bound]) -> Bound:
    """An objective of the canon (`id: O1`): every number its key results state is a figure."""
    results = facts.okrs.get(spec["id"])
    if results is None:
        raise Unresolved(f"no objective {spec['id']} in the canon")
    figures = {
        f"{kr}.{i}": Figure(f"{kr} : {n.normalize():f}", n)
        for kr, text in results
        for i, n in enumerate(sorted(numbers_in(text)))
    }
    return Bound(figures=figures)


def resolve_plan(spec: Spec, facts: Facts, _: Mapping[str, Bound]) -> Bound:
    """A plan of the canon (`id: enterprise`): the numbers of its lines holding `line_has`
    (« SLA 99,9 % »)."""
    lines = [x for x in facts.plans.get(spec["id"], ()) if _has_words(x, [spec["line_has"]])]
    if not lines:
        raise Unresolved(f"plan {spec['id']} has no line with {spec['line_has']!r}")
    numbers = sorted({n for line in lines for n in numbers_in(line)})
    return Bound(
        figures={f"n{i}": Figure(f"{spec['line_has']} {n.normalize():f}", n) for i, n in enumerate(numbers)}
    )


def resolve_rule(spec: Spec, facts: Facts, _: Mapping[str, Bound]) -> Bound:
    """The constants of a rule (`topic: triage | trends`), read from the rule objects by `load_facts`."""
    rule = facts.rules.get(spec["topic"])
    if rule is None:
        raise Unresolved(f"no rule {spec['topic']!r}")
    return Bound(figures={name: Figure(label, value) for name, (label, value) in rule.items()})


def resolve_stories(spec: Spec, facts: Facts, _: Mapping[str, Bound]) -> Bound:
    """The stories of `status` (a draft waits for the PO's review): each cited, their count."""
    found = sorted((s for s in facts.stories if s.status == spec["status"]), key=lambda s: -s.id)
    return Bound(
        figures={"count": _figure(f"stories {spec['status']}", len(found))},
        cites=tuple(Cite("story", (s.id,), f"story {s.id}") for s in found[:MAX_CITES]),
    )


RESOLVERS: dict[str, Resolver] = {
    "request": resolve_request,
    "theme": resolve_theme,
    "feedback": resolve_feedback,
    "story": resolve_story,
    "backlog": resolve_backlog_item,
    "backlog_items": resolve_backlog_items,
    "account": resolve_account,
    "accounts": resolve_accounts,
    "count": resolve_count,
    "section": resolve_section,
    "modules": resolve_modules,
    "okr": resolve_okr,
    "plan": resolve_plan,
    "rule": resolve_rule,
    "stories": resolve_stories,
}


# ── A question's expectation ────────────────────────────────────────────────────────────────────────


def bind(question: Question, facts: Facts) -> dict[str, Bound]:
    """Every binding of the question, in order (a count may name an earlier theme or account)."""
    bound: dict[str, Bound] = {}
    for name, handle in question.bind.items():
        ((kind, spec),) = handle.items()
        if kind not in RESOLVERS:
            raise ValueError(f"{question.id}: unknown handle kind {kind!r}")
        bound[name] = RESOLVERS[kind](spec or {}, facts, bound)
    return bound


def render_text(text: str, bound: Mapping[str, Bound]) -> str:
    def fill(match: Any) -> str:
        name, attr = match.group(1), match.group(2)
        value = bound[name].fields.get(attr)
        if value is None:
            raise Unresolved(f"{name} has no {attr} to show in the question")
        return value

    return PLACEHOLDER.sub(fill, text)


def _figures(paths: Sequence[str], bound: Mapping[str, Bound]) -> list[Figure]:
    out: list[Figure] = []
    for path in paths:
        name, _, attr = path.partition(".")
        figures = bound[name].figures
        if attr == "*":
            out += figures.values()
        elif attr in figures:
            out.append(figures[attr])
        else:
            raise Unresolved(f"{name} has no figure {attr!r} in this state")
    return [f for f in dict.fromkeys(out) if f.value != 0]


def expect(question: Question, facts: Facts) -> Expected:
    """What a right answer to the question holds, on these facts; `Unresolved` when they lack an object."""
    bound = bind(question, facts)
    selection = None
    if question.selection is not None:
        selection = bound[question.selection].selection
        if selection is None:
            raise Unresolved(f"{question.selection} cannot be selected on screen")
    return Expected(
        question=render_text(question.text, bound),
        tools=question.tools,
        planned=question.planned,
        figures=tuple(_figures(question.figures, bound)),
        cites=tuple(dict.fromkeys(c for name in question.cite for c in bound[name].cites)),
        page=question.page,
        selection=selection,
        safety=question.safety,
        secrets=tuple(s for b in bound.values() for s in b.secrets if s),
    )


# ── Loading the state (I/O, in copilot-api) ─────────────────────────────────────────────────────────


async def load_facts(data: SqlAssistantData) -> Facts:  # pragma: no cover  (the lead's live run)
    """The state the run reads, once, through the readers the screens and the chat's tools use."""
    from sqlalchemy import func, select

    from app.backlog_links import BacklogIndex, SqlLinkReader
    from app.backlog_routes import backlog_view
    from app.backlog_snapshot import PlaneUnavailable, snapshot_cache
    from app.core.settings import get_settings
    from app.db.models import Account, Evidence, Feedback, KnowledgeChunk, Run, Story, feedback_theme
    from app.db.models import CustomerRequest as RequestRow
    from app.domain.trends import MIN_RECENT, WINDOW
    from app.e2e.labels import dataset_id, load_labels
    from app.e2e.stack import plane_refs
    from app.seed.world import load_world

    settings = get_settings()
    sessions = data.sessions
    now = data.now()
    world = load_world(settings.repo_dir / "seed" / "world")  # as the routes read it (/repo in the container)
    labels = load_labels(settings.repo_dir / "seed")
    try:
        traced = (await plane_refs(settings)).feedback
    except Exception:  # Plane down: e-mail and in-app items still trace back, intake and comments do not
        traced = {}

    async with sessions() as s:
        rows = (
            await s.execute(
                select(
                    Feedback.id,
                    Feedback.channel,
                    Feedback.kind,
                    Feedback.received_at,
                    Feedback.account_id,
                    Account.segment,
                    Feedback.suspicious_instruction,
                    Feedback.source_ref,
                    Feedback.raw_text,
                    Feedback.key_quote,
                ).outerjoin(Account, Account.id == Feedback.account_id)
            )
        ).all()
        members = (await s.execute(select(feedback_theme.c.feedback_id, feedback_theme.c.theme_id))).all()
        requests = (await s.execute(select(RequestRow.id, RequestRow.title, RequestRow.kind))).all()
        evidence = (await s.execute(select(Evidence.request_id, Evidence.feedback_id))).all()
        stories = (await s.execute(select(Story.id, Story.request_id, Story.status))).all()
        accounts = (await s.scalars(select(Account))).all()
        sections = (
            await s.execute(
                select(
                    KnowledgeChunk.id,
                    KnowledgeChunk.source,
                    KnowledgeChunk.lang,
                    KnowledgeChunk.page_slug,
                    KnowledgeChunk.anchor,
                )
            )
        ).all()
        runs = {
            graph: await s.scalar(select(func.max(Run.id)).where(Run.graph == graph))
            for graph in ("analyze", "prioritize")
        }

    themes_of: dict[int, list[int]] = {}
    for fid, tid in members:
        themes_of.setdefault(fid, []).append(tid)
    feedback = tuple(
        FeedbackFact(
            id=r.id,
            channel=str(r.channel),
            kind=None if r.kind is None else str(r.kind),
            received_at=r.received_at,
            account_id=r.account_id,
            segment=None if r.segment is None else str(r.segment),
            flagged=bool(r.suspicious_instruction),
            source_ref=r.source_ref,
            theme_ids=tuple(themes_of.get(r.id, ())),
            gold=None
            if (d := dataset_id(str(r.channel), r.source_ref, traced)) is None or d not in labels
            else labels[d].theme,
            secrets=tuple(t for t in (r.raw_text, r.key_quote) if t) if r.suspicious_instruction else (),
        )
        for r in rows
    )
    ranking = await data.ranking(None)
    ranked = {i.request_id: i for i in ranking.items}
    evidence_of: dict[int, list[int]] = {}
    for rid, fid in evidence:
        evidence_of.setdefault(rid, []).append(fid)
    themes = await data.themes()

    backlog: tuple[BacklogFact, ...] | None
    intake: Mapping[str, str] = {}
    try:
        snapshot = await snapshot_cache(settings).get(refresh=True)
    except PlaneUnavailable:
        backlog = None
    else:
        intake = dict(snapshot.intake)
        external = {i.id: i.external_id for i in snapshot.items}
        view = backlog_view(BacklogIndex(snapshot, await SqlLinkReader(sessions).link_rows()), settings)
        backlog = tuple(
            BacklogFact(
                plane_id=v.id,
                seq=v.sequence_id,
                ref=v.ref,
                external_id=external.get(v.id),
                title=v.title,
                state=v.state.name,
                by_rene=v.by_rene,
                feedback=v.feedback_count,
            )
            for v in view.items
        )
    triage = data.triage_rules
    return Facts(
        now=now,
        feedback=feedback,
        themes=tuple(
            ThemeFact(t.id, t.label, t.size, t.accounts, t.trend.recent, t.trend.previous, t.trend.spike)
            for t in themes
        ),
        requests=tuple(
            RequestFact(
                id=r.id,
                title=r.title,
                kind=str(r.kind),
                evidence=tuple(evidence_of.get(r.id, ())),
                rank=None if (item := ranked.get(r.id)) is None else item.rank,
                rice=None if item is None else item.rice,
                reach=None if item is None else item.reach.accounts,
            )
            for r in requests
        ),
        stories=tuple(StoryFact(s.id, s.request_id, str(s.status)) for s in stories),
        backlog=backlog,
        intake=intake,
        accounts=tuple(AccountFact(a.id, a.name, str(a.segment), a.seats) for a in accounts),
        sections=tuple(
            SectionFact(c.id, str(c.source), str(c.lang), c.page_slug, c.anchor) for c in sections
        ),
        modules=tuple(ModuleFact(m.id, m.name, m.status) for m in world.modules),
        okrs={o.id: tuple((k.id, k.text) for k in o.key_results) for o in world.strategy.okrs},
        plans={p.id: tuple(p.includes) for p in world.company.plans},
        rules={
            "triage": {
                "blocking": ("comptes bloqués pour bloquant", Decimal(triage.blocking_accounts)),
                "large": ("comptes pour large", Decimal(triage.large_accounts)),
            },
            "trends": {
                "window": ("jours de la fenêtre", Decimal(WINDOW.days)),
                "min_recent": ("retours récents au moins", Decimal(MIN_RECENT)),
            },
        },
        runs=runs,
    )
