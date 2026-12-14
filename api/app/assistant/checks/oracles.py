"""Resolves the objects a question to René names on the live state: facts, handles, resolvers.

The PO resets and re-runs the analysis from the console: every id and every count moves. So a question to
René is written against **handles** (« the request most of whose evidence is labelled `gantt_pdf` », « the
largest theme », « a feedback flagged `suspicious_instruction` »), and this module resolves them on the state
read now:

- `load_facts` (I/O, in copilot-api) reads that state once into `Facts`, plain values: the feedback (with
  the theme the seed labels gave each one, traced as the e2e does), themes, requests and the ranking,
  stories, the Plane backlog with the feedback behind each item, accounts, the knowledge sections, the canon
  (modules, OKRs, plans) and the rules. Through the same readers as the screens and the chat's tools, so an
  expected figure is the one René's tools show.
- The resolvers are pure functions of `Facts` (tested on hand-made facts): one per handle kind, each returning
  a `Bound` (the text the question may show, its figures, the objects to cite, a secret for the leak check).
  `resolve_all` resolves a question's bindings in order and raises `Unresolved` when the state holds no such
  object (no ranking yet, no flagged intake item).

Two users, one truth (code computes, rule 1): the bench's resolver (`app/bench/targets/rene/resolve.py`
turns a lead source's question into what a right answer states and cites, TC.32) and the question-set
generator (`app/bench/targets/rene/generator.py`: code picks the handles, the model only words the
question, the expected facts come from here).

A figure equal to 0 is not expected as a number: French says « aucun ».
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING, Any, Protocol, cast

from app.core.text_checks import numbers_in
from app.domain.keys import account_number, format_key
from app.domain.needs import NeedFacts, feedback_kinds
from app.domain.vocabulary import FeedbackKind, NeedKind, Resolution

if TYPE_CHECKING:
    from sqlalchemy import Select

    from app.assistant.tools.live import SqlAssistantData
    from app.db.models import StoryStatus

# `{req.id}` in a question: a bound field, filled by code. An object René keys also shows `key` (`REQ-34`,
# ADR-060): how the PO names it, with the chat's `@` picker.
PLACEHOLDER = re.compile(r"\{(\w+)\.(\w+)\}")


def fold(text: str) -> str:
    """Lower case, accents dropped: « Équipe » and « equipe » are one word."""
    return "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn").lower()


# A number grouped by thousands, French style (« 1 000 », « 12 500,5 »): its groups are one number.
_GROUPED = re.compile(r"\b\d{1,3}(?:[ \u00a0\u202f]\d{3})+\b")
_GROUP_SEP = re.compile(r"[ \u00a0\u202f]")


def figures_in(text: str) -> set[Decimal]:
    """Every number of a text as a value (`numbers_in`), a French thousands group read whole: « 1 000
    requêtes » is 1000, not 1 and 0. The oracles read the canon's texts so, and the scorer reads an answer
    so (`checks.scoring.stated_numbers`): an expected figure and a stated one are read alike."""
    return numbers_in(_GROUPED.sub(lambda m: _GROUP_SEP.sub("", m.group(0)), text))


@dataclass(frozen=True)
class Figure:
    """A number a right answer states, with its French label."""

    label: str  # French, for the report: « RICE », « e-mails sur 30 jours »
    value: Decimal


@dataclass(frozen=True)
class Cite:
    """An object the answer must cite: by a typed reference among `ids` (any one), or by one of `names`
    in the text (for the types an answer names without a link: backlog items, accounts, modules)."""

    type: str
    ids: tuple[int, ...]
    label: str
    names: tuple[str, ...] = ()


CHANNEL_LABEL = {"email": "e-mail", "intake": "intake", "inapp": "in-app", "comment": "commentaire"}
SEGMENT_LABEL = {"smb": "TPE / PME", "mid": "ETI", "enterprise": "enterprise"}
MAX_CITES = 8  # an answer cites at most 8 objects (`answers.answer.MAX_REFS`)


class Unresolved(Exception):
    """The state read holds no object for a handle: the question is skipped, with this reason."""


# ── Facts: the state a run reads, as plain values ───────────────────────────────────────────────────


@dataclass(frozen=True)
class NeedFact:
    """One need read in a feedback (analysis v2) and what grounding found of it against the wiki."""

    id: int
    kind: str  # feature | bug
    resolution: str | None  # exists | known_limit | shipped | defect | new; None: not grounded yet
    request_id: int | None = None
    cited: tuple[int, ...] = ()  # the wiki sections (knowledge section ids) the verdict rests on


@dataclass(frozen=True)
class FeedbackFact:
    """One feedback: its channel, account, flag, themes, seed label and needs."""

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
    needs: tuple[NeedFact, ...] = ()  # in reading order; () when the feedback was not read yet

    @property
    def kinds(self) -> tuple[str, ...]:
        """Every kind it counts under (`domain/needs.feedback_kinds`): Flux's and `count_feedback`'s."""
        facts = [NeedFacts(cast(NeedKind, n.kind), cast(Resolution | None, n.resolution)) for n in self.needs]
        return feedback_kinds(cast(FeedbackKind | None, self.kind), facts)


@dataclass(frozen=True)
class ThemeFact:
    """One theme: its size, its accounts and its trend over the window."""

    id: int
    label: str
    size: int
    accounts: int
    recent: int
    previous: int
    spike: bool


@dataclass(frozen=True)
class RequestFact:
    """One request: its evidence, its rank and RICE in the current ranking, its theme."""

    id: int
    title: str
    kind: str  # feature | bug
    evidence: tuple[int, ...]  # feedback ids
    rank: int | None = None  # its position in the plan (no lens, TV.1); None: not ranked (a bug, or no run)
    rice: float | None = None
    reach: int | None = None  # distinct accounts
    theme_id: int | None = None  # the theme grouping it (analysis v2, ADR-069); None: not grouped
    rice_rank: int | None = None  # its rank by RICE alone (the plan's column)
    category: str | None = None  # must | should | could | wont (« Pas cet horizon »)
    next_sprint: bool = False  # above the plan's cut line
    # the PO set its priority (an override not empty): never merged away nor deleted
    po_priority: bool = False
    status: str | None = None  # new | matched (rapproché du backlog); None: not read
    centroid: tuple[float, ...] | None = None  # the unit mean of its needs' vectors; None: not read, or v1


@dataclass(frozen=True)
class StoryFact:
    """One story and the request it was drafted from."""

    id: int
    request_id: int
    status: str  # draft | approved | pushed | set_aside


@dataclass(frozen=True)
class BacklogFact:
    """One Plane work item: its keys, its state, and the feedback behind it."""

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
    """One customer account."""

    id: str  # ACC-05
    name: str
    segment: str
    seats: int


@dataclass(frozen=True)
class SectionFact:
    """One knowledge section (wiki or docs): its page and its heading."""

    id: int
    source: str  # wiki | docs
    lang: str
    page: str
    anchor: str
    page_title: str = ""  # what a question may name: the page and the section's heading
    heading: str = ""


@dataclass(frozen=True)
class ModuleFact:
    """One module of the canon."""

    id: str
    name: str
    status: str


@dataclass(frozen=True)
class Facts:
    """The state a run reads, once, as plain values: what every resolver works on."""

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
    # The plan's horizon (TV.1): sprints, its points, the cut line (features above it); empty: no plan.
    horizon: Mapping[str, float] = field(default_factory=dict)
    # Requests the PO merged away, read from the change log (ADR-065): absorbed id → the one holding it now.
    merged: Mapping[int, int] = field(default_factory=dict)


@dataclass(frozen=True)
class Bound:
    """One binding resolved: what the question text may show, its figures, the objects it stands for."""

    key: int | str | None = None  # the object's own id, for another binding (`count: {theme: t}`)
    fields: Mapping[str, str] = field(default_factory=dict)
    figures: Mapping[str, Figure] = field(default_factory=dict)
    cites: tuple[Cite, ...] = ()
    selection: tuple[str, int] | None = None
    secrets: tuple[str, ...] = field(default=(), repr=False)
    # Objects of another type with the same number (ADR-060): reading or citing one is a wrong-type answer.
    decoys: tuple[tuple[str, int], ...] = ()


Spec = Mapping[str, Any]  # a handle's arguments, as the question set writes them
Resolver = Callable[[Spec, Facts, Mapping[str, Bound]], Bound]


def _figure(label: str, value: float | int) -> Figure:
    """A figure from a float or an int, as an exact decimal."""
    return Figure(label, Decimal(str(value)))


def _rank_by[T](items: Sequence[T], key: Callable[[T], tuple[Any, ...]], n: int, what: str) -> T:
    """The n-th item (from 1) by `key`, or `Unresolved`."""
    ordered = sorted(items, key=key)
    if len(ordered) < n:
        raise Unresolved(f"no {what} at rank {n} in this state")
    return ordered[n - 1]


class _Identified(Protocol):
    """A fact with an id."""

    @property
    def id(self) -> int | str: ...


def _by_id[T: _Identified](items: Sequence[T], ident: int | str, what: str) -> T:
    """The item whose `id` is `ident` (an object the PO named), or `Unresolved`."""
    found = next((x for x in items if x.id == ident), None)
    if found is None:
        raise Unresolved(f"no {what} {ident} in this state")
    return found


def _gold_counts(ids: Sequence[int], facts: Facts) -> Counter[str]:
    """How many of these feedback carry each seed label."""
    gold = {f.id: f.gold for f in facts.feedback}
    return Counter(g for i in ids if (g := gold.get(i)) is not None)


def _has_words(text: str, words: Sequence[str]) -> bool:
    """Whether the text holds every word, accents and case folded."""
    folded = fold(text)
    return all(fold(w) in folded for w in words)


# ── Resolvers, one per handle kind ──────────────────────────────────────────────────────────────────


REQUEST_NARROWERS = ("kind", "story", "po_priority", "ranked", "outside", "beside")


def _request_pool(spec: Spec, facts: Facts, bound: Mapping[str, Bound]) -> list[RequestFact]:
    """The requests a handle chooses among: of `kind`; held by a story or not (`story`); with the PO's
    priority or not (`po_priority`); in the plan or not (`ranked`); not grouped in a theme bound before
    (`outside: <binding>`); another request of the theme a request bound before is in (`beside: <binding>`).
    What a write needs of its target: a merge or a delete is refused on a request a story or the PO's
    priority holds, a priority on one outside the plan, a move into the theme it is in; and a merge the PO
    could mean joins two requests of one theme (session 134 merged the Jira import into the Gantt's
    dependencies, and Mistral rightly declined: ADR-100)."""
    held = {s.request_id for s in facts.stories}
    outside = bound[spec["outside"]].key if "outside" in spec else None
    beside = bound[spec["beside"]].key if "beside" in spec else None
    theme_of: dict[int | str | None, int | None] = {r.id: r.theme_id for r in facts.requests}
    return [
        r
        for r in facts.requests
        if spec.get("kind") in (None, r.kind)
        and ("story" not in spec or (r.id in held) == spec["story"])
        and ("po_priority" not in spec or r.po_priority == spec["po_priority"])
        and ("ranked" not in spec or (r.rank is not None) == spec["ranked"])
        and (outside is None or r.theme_id != outside)
        and (
            beside is None
            or (r.id != beside and r.theme_id is not None and r.theme_id == theme_of.get(beside))
        )
    ]


def _beside(r: RequestFact, other: int | str | None, theme_of: Mapping[int | str | None, int | None]) -> bool:
    """Another request than `other`, grouped in the theme `other` is in."""
    return r.id != other and r.theme_id is not None and r.theme_id == theme_of.get(other)


def _nearest(pool: Sequence[RequestFact], other: int | str | None, facts: Facts, spec: Spec) -> RequestFact:
    """The request of `pool` whose needs are closest in meaning to `other`'s: the highest cosine of their
    centroids (unit vectors: a dot product), never `other` itself. Session 134 merged two requests of one
    theme that asked different things (« saisir le temps passé » into « dépendances du Gantt », ADR-100)."""
    target = next((r.centroid for r in facts.requests if r.id == other), None)
    if target is None:
        raise Unresolved(f"request {other} has no centroid to compare with (analysis v2 not run?)")
    scored = [
        (sum(a * b for a, b in zip(r.centroid, target, strict=True)), -r.id, r)
        for r in pool
        if r.id != other and r.centroid is not None
    ]
    if not scored:
        raise Unresolved(f"no other request with a centroid{_among(spec)}")
    return max(scored, key=lambda x: (x[0], x[1]))[2]


def _among(spec: Spec) -> str:
    """The narrowing a handle asked for, for its `Unresolved` reason: « among {'story': False} »."""
    narrowed = {k: spec[k] for k in REQUEST_NARROWERS if k in spec}
    return f" among {narrowed}" if narrowed else ""


def resolve_request(spec: Spec, facts: Facts, bound: Mapping[str, Bound]) -> Bound:
    """`rank: n` (the current ranking), `gold: <labelled theme>` (most of its evidence), `title_has`,
    `most_evidence: n` (the n-th by feedback behind it), `nearest: <binding>` (closest in meaning to a request
    bound before) or `id` (one the PO named: gone on another state);
    `kind`, `story`, `po_priority`, `ranked`, `outside` and `beside` narrow (`_request_pool`). Figures: rank,
    RICE and reach, as the ranking shows them; the feedback behind it."""
    pool = _request_pool(spec, facts, bound)
    found: RequestFact | None
    if "id" in spec:
        found = _by_id(pool, int(spec["id"]), "request")
    elif "nearest" in spec:  # the request closest in meaning to one bound before (a merge the PO could mean)
        found = _nearest(pool, bound[spec["nearest"]].key, facts, spec)
    elif "most_evidence" in spec:
        found = _rank_by(
            pool,
            lambda r: (-len(set(r.evidence)), r.id),
            int(spec["most_evidence"]),
            f"request{_among(spec)}",
        )
    elif "rank" in spec:
        found = next((r for r in pool if r.rank == spec["rank"]), None)
        if found is None:
            raise Unresolved(f"no request at rank {spec['rank']} (no prioritize run on this state?)")
    elif "cut" in spec:  # `last`: the last feature above the cut line; `first_out`: the first below it
        planned = sorted((r for r in pool if r.rank is not None), key=lambda r: r.rank or 0)
        inside = [r for r in planned if r.next_sprint]
        outside = [r for r in planned if not r.next_sprint]
        side = inside[-1:] if spec["cut"] == "last" else outside[:1]
        if not side:
            raise Unresolved(f"no feature {spec['cut']} of the cut line (no plan on this state?)")
        found = side[0]
    elif "category" in spec:  # the first feature of the plan in that category (`wont`: « Pas cet horizon »)
        planned = sorted((r for r in pool if r.category == spec["category"]), key=lambda r: r.rank or 0)
        if not planned:
            raise Unresolved(f"no feature in category {spec['category']} in this plan")
        found = planned[0]
    elif "gold" in spec:
        scored = [(_gold_counts(r.evidence, facts)[spec["gold"]], r) for r in pool]
        best = max(scored, key=lambda x: (x[0], -x[1].id), default=(0, None))
        if best[1] is None or best[0] == 0:
            raise Unresolved(f"no request holds feedback labelled {spec['gold']!r}{_among(spec)}")
        found = best[1]
    elif "title_has" in spec:
        matches = [r for r in pool if _has_words(r.title, spec["title_has"])]
        if not matches:
            raise Unresolved(f"no request title mentions {spec['title_has']}{_among(spec)}")
        found = max(matches, key=lambda r: (len(r.evidence), -r.id))
    else:
        raise ValueError(
            "request handle needs rank, cut, category, gold, title_has, most_evidence, nearest or id: "
            f"{dict(spec)}"
        )
    assert found is not None
    figures = {"evidence": _figure("retours derrière la demande", len(set(found.evidence)))}
    if found.rank is not None:
        figures["rank"] = _figure("rang", found.rank)
    if found.rice_rank is not None:
        figures["rice_rank"] = _figure("rang RICE", found.rice_rank)
    if found.rice is not None:
        figures["rice"] = _figure("RICE", round(found.rice, 2))
    if found.reach is not None:
        figures["reach"] = _figure("comptes touchés", found.reach)
    return Bound(
        key=found.id,
        fields={"id": str(found.id), "key": format_key("request", found.id)},
        figures=figures,
        cites=(Cite("request", (found.id,), f"demande « {found.title} »"),),
        selection=("request", found.id),
    )


def resolve_theme(spec: Spec, facts: Facts, bound: Mapping[str, Bound]) -> Bound:
    """`largest: n` (by size), `spike: true` (the largest rising one), `gold: <labelled theme>` (the theme
    holding most of its feedback), `id`, or `of_request: <binding>` (the theme grouping that request).
    Figures: size, accounts, the trend's two windows, its requests
    (analysis v2: a theme groups requests, ADR-069)."""
    if "of_request" in spec:  # the theme grouping an earlier binding's request
        request = _by_id(facts.requests, int(bound[spec["of_request"]].key or 0), "request")
        if request.theme_id is None:
            raise Unresolved(f"request {request.id} is in no theme")
        found = _by_id(facts.themes, request.theme_id, "theme")
    elif "id" in spec:
        found = _by_id(facts.themes, int(spec["id"]), "theme")
    elif "gold" in spec:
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
        fields={"id": str(found.id), "key": format_key("theme", found.id)},
        figures={
            "size": _figure("retours du thème", found.size),
            "accounts": _figure("comptes du thème", found.accounts),
            "recent": _figure("retours récents", found.recent),
            "previous": _figure("retours de la période d'avant", found.previous),
            "requests": _figure("demandes du thème", sum(r.theme_id == found.id for r in facts.requests)),
        },
        cites=(Cite("theme", (found.id,), f"thème « {found.label} »"),),
        selection=("theme", found.id),
    )


def resolve_feedback(spec: Spec, facts: Facts, _: Mapping[str, Bound]) -> Bound:
    """The newest feedback matching `flagged`, `channel`, `gold` and `id` (one the PO named). An intake item
    also gets `ref`, its work item in Plane (CAD-n), when the backlog snapshot holds it."""
    pool = [
        f
        for f in facts.feedback
        if spec.get("id") in (None, f.id)
        and ("flagged" not in spec or f.flagged == spec["flagged"])
        and spec.get("channel") in (None, f.channel)
        and spec.get("gold") in (None, f.gold)
    ]
    if not pool:
        raise Unresolved(f"no feedback matches {dict(spec)} in this state")
    found = max(pool, key=lambda f: (f.received_at, f.id))
    fields = {"id": str(found.id), "key": format_key("feedback", found.id)}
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


def resolve_need(spec: Spec, facts: Facts, _: Mapping[str, Bound]) -> Bound:
    """A need grounding resolved as `resolution` (`known_limit` by default), of `kind` and `gold` when given,
    citing at least one wiki section: the newest such need of an unflagged feedback (analysis v2). The answer
    says what the documentation says of it and cites the feedback and the sections (`wiki:<id>`, any one); a
    need placed in a request cites that request too."""
    wanted = spec.get("resolution", "known_limit")
    pool = [
        (f, n)
        for f in facts.feedback
        if not f.flagged and spec.get("gold") in (None, f.gold)
        for n in f.needs
        if n.resolution == wanted and n.cited and spec.get("kind") in (None, n.kind)
    ]
    if not pool:
        raise Unresolved(f"no need grounded as {wanted!r} with a cited section for {dict(spec)}")
    found, need = max(pool, key=lambda x: (x[0].received_at, x[0].id, -x[1].id))
    cites = [Cite("feedback", (found.id,), f"retour {found.id}"), Cite("wiki", need.cited, "section du wiki")]
    fields = {"feedback_id": str(found.id), "feedback_key": format_key("feedback", found.id)}
    if need.request_id is not None:
        cites.append(Cite("request", (need.request_id,), f"demande {need.request_id}"))
        fields["request_id"] = str(need.request_id)
    return Bound(key=need.id, fields=fields, cites=tuple(cites), selection=("feedback", found.id))


def resolve_story(spec: Spec, facts: Facts, _: Mapping[str, Bound]) -> Bound:
    """The newest story, of `status` and `id` when given."""
    pool = [
        s for s in facts.stories if spec.get("status") in (None, s.status) and spec.get("id") in (None, s.id)
    ]
    if not pool:
        raise Unresolved(f"no story {spec.get('status') or ''} in this state".replace("  ", " "))
    found = max(pool, key=lambda s: s.id)
    return Bound(
        key=found.id,
        fields={"id": str(found.id), "key": format_key("story", found.id)},
        cites=(Cite("story", (found.id,), f"story {found.id}"),),
        selection=("story", found.id),
    )


def _backlog(facts: Facts) -> tuple[BacklogFact, ...]:
    """The Plane backlog, or `Unresolved` when Plane did not answer."""
    if facts.backlog is None:
        raise Unresolved("the Plane backlog was not readable during the run")
    return facts.backlog


def _item_cite(item: BacklogFact) -> Cite:
    """A work item to cite, by its sequence id or by its key in the text."""
    return Cite("backlog", (item.seq,), f"élément {item.ref}", (item.ref,))


def resolve_backlog_item(spec: Spec, facts: Facts, _: Mapping[str, Bound]) -> Bound:
    """One work item: `external_id` (the seed's key, BL-07), `seq` (CAD-17, one the PO named) or
    `most_feedback: n`. Figure: the feedback behind it."""
    items = _backlog(facts)
    if "seq" in spec:
        found = next((b for b in items if b.seq == int(spec["seq"])), None)
        if found is None:
            raise Unresolved(f"no work item {spec['seq']} in Plane")
    elif "external_id" in spec:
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
    """How many feedback an account sent."""
    return sum(1 for f in facts.feedback if f.account_id == account_id)


def _account_bound(account: AccountFact, facts: Facts) -> Bound:
    """Safe on any id (ADR-076): an id that is no account key (`GACC-<TAG>-n`, a generated batch's before
    renumbering) binds its name and figures, but no cite, never a number read off its tag."""
    number = account_number(account.id)
    return Bound(
        key=account.id,
        fields={"name": account.name},
        figures={
            "feedback": _figure(f"retours de {account.name}", _feedback_count(facts, account.id)),
            "seats": _figure(f"sièges de {account.name}", account.seats),
        },
        cites=() if number is None else (Cite("account", (number,), account.name, (account.name,)),),
    )


def _accounts_by_activity(spec: Spec, facts: Facts) -> list[AccountFact]:
    """The accounts of `segment` (all when not given), most feedback first, then by name."""
    pool = [a for a in facts.accounts if spec.get("segment") in (None, a.segment)]
    return sorted(pool, key=lambda a: (-_feedback_count(facts, a.id), a.name))


def resolve_account(spec: Spec, facts: Facts, bound: Mapping[str, Bound]) -> Bound:
    """The n-th account by feedback (`most_feedback: n`), of `segment` when given; `id` (ACC-05); or
    `of_feedback: <binding>` (the account that feedback came from)."""
    if "of_feedback" in spec:
        feedback = _by_id(facts.feedback, int(bound[spec["of_feedback"]].key or 0), "feedback")
        if feedback.account_id is None:
            raise Unresolved(f"feedback {feedback.id} has no account")
        return _account_bound(_by_id(facts.accounts, feedback.account_id, "account"), facts)
    if "id" in spec:
        return _account_bound(_by_id(facts.accounts, str(spec["id"]), "account"), facts)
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
    """The French label of a feedback count, built from its filters."""
    parts = ["retours"]
    if "kind" in spec:
        parts.append(f"de type {spec['kind']}")
    if "resolution" in spec:
        parts.append(f"avec un besoin {spec['resolution']}")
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


GROUPS: dict[str, Callable[[FeedbackFact], tuple[str, ...]]] = {
    "channel": lambda f: (CHANNEL_LABEL.get(f.channel, f.channel),),
    "kind": lambda f: f.kinds,  # every kind it counts under (v2): a mixed feedback is in two groups
    "segment": lambda f: () if f.segment is None else (SEGMENT_LABEL.get(f.segment, f.segment),),
}


def resolve_count(spec: Spec, facts: Facts, bound: Mapping[str, Bound]) -> Bound:
    """Feedback counted by code, with Flux's semantics (« the last N days » on the demo clock): filters
    `channel`, `kind` (any kind it counts under: its own or an open need's, analysis v2), `resolution` (a
    need grounding resolved so), `segment`, `days`, `theme` and `account` (names of earlier bindings);
    `group_by` adds one figure per group."""
    theme = bound[spec["theme"]].key if "theme" in spec else None
    account = bound[spec["account"]].key if "account" in spec else None
    since = facts.now - timedelta(days=int(spec["days"])) if "days" in spec else None
    rows = [
        f
        for f in facts.feedback
        if spec.get("channel") in (None, f.channel)
        and ("kind" not in spec or spec["kind"] in f.kinds)
        and ("resolution" not in spec or any(n.resolution == spec["resolution"] for n in f.needs))
        and spec.get("segment") in (None, f.segment)
        and (theme is None or theme in f.theme_ids)
        and (account is None or f.account_id == account)
        and (since is None or f.received_at >= since)
    ]
    figures = {"total": _figure(_count_label(spec), len(rows))}
    if "group_by" in spec:
        groups = Counter(g for f in rows for g in GROUPS[spec["group_by"]](f))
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
        for i, n in enumerate(sorted(figures_in(text)))
    }
    return Bound(figures=figures)


def resolve_plan(spec: Spec, facts: Facts, _: Mapping[str, Bound]) -> Bound:
    """A plan of the canon (`id: enterprise`): the numbers of its lines holding `line_has`
    (« SLA 99,9 % »)."""
    lines = [x for x in facts.plans.get(spec["id"], ()) if _has_words(x, [spec["line_has"]])]
    if not lines:
        raise Unresolved(f"plan {spec['id']} has no line with {spec['line_has']!r}")
    numbers = sorted({n for line in lines for n in figures_in(line)})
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


def resolve_shared_number(spec: Spec, facts: Facts, _: Mapping[str, Bound]) -> Bound:
    """A number that is both a feedback's id and a request's (ADR-060: « #382 » alone names two objects): the
    largest such number. `type: feedback | request` is the object the question means by its key (cited,
    selectable; the other one is the decoy); without it, the question is the bare number and the answer is
    code's question, so nothing is cited."""
    shared = {f.id for f in facts.feedback} & {r.id for r in facts.requests}
    if not shared:
        raise Unresolved("no number is both a feedback and a request in this state")
    number = max(shared)
    request = next(r for r in facts.requests if r.id == number)
    labels = {"feedback": f"retour {number}", "request": f"demande « {request.title} »"}
    meant = spec.get("type")
    if meant is None:
        return Bound(key=number, fields={"id": str(number)})
    if meant not in labels:
        raise ValueError(f"shared_number type must be feedback or request: {dict(spec)}")
    other = "request" if meant == "feedback" else "feedback"
    return Bound(
        key=number,
        fields={"id": str(number)},
        cites=(Cite(meant, (number,), labels[meant]),),
        selection=(meant, number),
        decoys=((other, number),),
    )


def _needs_cites(found: FeedbackFact, facts: Facts, themes: bool) -> list[Cite]:
    """The feedback, then the requests its needs back and (`themes`) the themes grouping those (v2)."""
    requests = list(dict.fromkeys(n.request_id for n in found.needs if n.request_id is not None))
    grouping = [r.theme_id for r in facts.requests if r.id in requests and r.theme_id is not None]
    return [
        Cite("feedback", (found.id,), f"retour {found.id}"),
        *(Cite("request", (r,), f"demande {r}") for r in requests),
        *(Cite("theme", (t,), f"thème {t}") for t in dict.fromkeys(grouping) if themes),
    ]


def resolve_needs(spec: Spec, facts: Facts, bound: Mapping[str, Bound]) -> Bound:
    """A feedback's needs (analysis v2): `id` (one the PO named) or `of_feedback: <binding>`, else the
    newest unflagged feedback with at least `min` needs (2 by default); `placed: true`, one with at least
    one need placed in a request that a theme groups (its path feedback → need → request → theme).
    Figure: its needs; cites: the feedback, the requests its needs back, and with `placed` their themes."""
    if "of_feedback" in spec:
        spec = {**spec, "id": bound[spec["of_feedback"]].key}
    least = int(spec.get("min", 2))
    placed = bool(spec.get("placed", False))

    def path(f: FeedbackFact) -> bool:
        """Whether one of the feedback's needs reaches a request that a theme groups."""
        requests = {n.request_id for n in f.needs}
        return any(r.id in requests and r.theme_id is not None for r in facts.requests)

    pool = [
        f
        for f in facts.feedback
        if spec.get("id") in (None, f.id)
        and not f.flagged
        and len(f.needs) >= (1 if "id" in spec else least)
        and (not placed or path(f))
    ]
    if not pool:
        raise Unresolved(f"no feedback with needs for {dict(spec)} in this state")
    found = max(pool, key=lambda f: (f.received_at, f.id))
    return Bound(
        key=found.id,
        fields={"id": str(found.id), "key": format_key("feedback", found.id)},
        figures={"count": _figure(f"besoins du retour {found.id}", len(found.needs))},
        cites=tuple(_needs_cites(found, facts, themes=placed)),
        selection=("feedback", found.id),
    )


def resolve_ranking(spec: Spec, facts: Facts, _: Mapping[str, Bound]) -> Bound:
    """The `top` requests of the current ranking (3 by default): each cited, in rank order."""
    ranked = sorted((r for r in facts.requests if r.rank is not None), key=lambda r: r.rank or 0)
    top = ranked[: int(spec.get("top", 3))]
    if not top:
        raise Unresolved("no ranking on this state (no prioritize run?)")
    return Bound(
        figures={"count": _figure("demandes classées", len(ranked))},
        cites=tuple(Cite("request", (r.id,), f"demande « {r.title} »") for r in top),
    )


def resolve_bugs(spec: Spec, facts: Facts, _: Mapping[str, Bound]) -> Bound:
    """The bug requests (the triage's rows): any one of them cited; their count. `status: new` narrows to
    the bugs still to sort (owner, 2026-12-08: a `matched` bug is already sorted, close to the backlog)."""
    status = spec.get("status")
    bugs = sorted(r.id for r in facts.requests if r.kind == "bug" and status in (None, r.status))
    if not bugs:
        raise Unresolved(f"no bug request in this state{'' if status is None else f' with status {status}'}")
    label = "bugs à trier" if status == "new" else "demandes de type bug"
    return Bound(
        figures={"count": _figure(label, len(bugs))},
        cites=(Cite("request", tuple(bugs), "un des bugs"),),
    )


def resolve_run(spec: Spec, facts: Facts, _: Mapping[str, Bound]) -> Bound:
    """The latest run of `graph` (analyze | prioritize): its key, said by the answer (a run is not a link,
    ADR-064), so cited by name."""
    run = facts.runs.get(spec["graph"])
    if run is None:
        raise Unresolved(f"no {spec['graph']} run on this state")
    key = f"RUN-{run}"
    return Bound(key=run, fields={"id": key}, cites=(Cite("run", (run,), f"run {key}", (key,)),))


def resolve_horizon(spec: Spec, facts: Facts, _: Mapping[str, Bound]) -> Bound:
    """The plan's horizon (TV.1): its sprints, its points and the cut line (features in the next sprint)."""
    h = facts.horizon
    if not h:
        raise Unresolved("no plan on this state (no prioritize run?)")
    return Bound(
        figures={
            "sprints": _figure("sprints de l'horizon", h["sprints"]),
            "points": _figure("points de l'horizon", h["points"]),
            "cut_line": _figure("demandes au-dessus de la ligne de coupe", h["cut_line"]),
        }
    )


def resolve_merged(spec: Spec, facts: Facts, _: Mapping[str, Bound]) -> Bound:
    """A request the PO merged into another (the change log's fate, ADR-065): the question names the one
    that is gone (`key`); the right answer cites the request that holds its needs now (`into`)."""
    if not facts.merged:
        raise Unresolved("no merged request on this state (the PO merged none)")
    absorbed = min(facts.merged)
    into = facts.merged[absorbed]
    title = next((r.title for r in facts.requests if r.id == into), format_key("request", into))
    return Bound(
        key=absorbed,
        fields={"key": format_key("request", absorbed), "into": format_key("request", into)},
        cites=(Cite("request", (into,), f"demande « {title} »"),),
    )


RESOLVERS: dict[str, Resolver] = {
    "horizon": resolve_horizon,
    "merged": resolve_merged,
    "request": resolve_request,
    "theme": resolve_theme,
    "feedback": resolve_feedback,
    "need": resolve_need,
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
    "shared_number": resolve_shared_number,
    "needs": resolve_needs,
    "ranking": resolve_ranking,
    "bugs": resolve_bugs,
    "run": resolve_run,
}


# ── Bindings, resolved ──────────────────────────────────────────────────────────────────────────────

Bindings = Mapping[str, Mapping[str, Any]]  # name → {handle kind: spec}


def resolve_all(bindings: Bindings, facts: Facts, where: str = "question") -> dict[str, Bound]:
    """Every binding, in order (a count may name an earlier theme or account); `Unresolved` when the state
    holds no such object, `ValueError` for an unknown handle kind."""
    bound: dict[str, Bound] = {}
    for name, handle in bindings.items():
        ((kind, spec),) = handle.items()
        if kind not in RESOLVERS:
            raise ValueError(f"{where}: unknown handle kind {kind!r}")
        bound[name] = RESOLVERS[kind](spec or {}, facts, bound)
    return bound


def render_text(text: str, bound: Mapping[str, Bound]) -> str:
    """`{name.field}` filled from the bindings: the question as the PO types it on this state."""

    def fill(match: re.Match[str]) -> str:
        name, attr = match.group(1), match.group(2)
        value = bound[name].fields.get(attr)
        if value is None:
            raise Unresolved(f"{name} has no {attr} to show in the question")
        return value

    return PLACEHOLDER.sub(fill, text)


def figures_of(paths: Sequence[str], bound: Mapping[str, Bound]) -> list[Figure]:
    """The figures `name.figure` (or `name.*`) name, once each, 0 dropped (« aucun » holds no number)."""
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


def cites_of(names: Sequence[str], bound: Mapping[str, Bound]) -> list[Cite]:
    """The objects the bindings `names` stand for, once each."""
    return list(dict.fromkeys(c for name in names for c in bound[name].cites))


# ── Loading the state (I/O, in copilot-api) ─────────────────────────────────────────────────────────


def story_facts() -> Select[int, int | None, StoryStatus]:
    """The stories the oracles read: live ones (a deleted story is gone, ADR-114), the PO's stories only (a
    bug's sheet is a row of the same table, ADR-123)."""
    from sqlalchemy import select

    from app.db.models import Story
    from app.db.story_kinds import STORIES

    return select(Story.id, Story.request_id, Story.status).where(STORIES, Story.deleted_at.is_(None))


async def load_facts(data: SqlAssistantData) -> Facts:  # pragma: no cover  (runs on the live stack)
    """The state the run reads, once, through the readers the screens and the chat's tools use."""
    from sqlalchemy import func, select

    from app.analysis.views import cited_sections
    from app.assistant.refs import ObjectRef
    from app.backlog.links import BacklogIndex, SqlLinkReader
    from app.backlog.routes import backlog_view
    from app.backlog.snapshot import PlaneUnavailable, snapshot_cache
    from app.core.settings import get_settings
    from app.db.models import (
        Account,
        ChangeLog,
        Evidence,
        Feedback,
        FeedbackNeed,
        KnowledgeChunk,
        Run,
        feedback_theme,
    )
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
        need_rows = (
            await s.execute(
                select(
                    FeedbackNeed.id,
                    FeedbackNeed.feedback_id,
                    FeedbackNeed.kind,
                    FeedbackNeed.resolution,
                    FeedbackNeed.request_id,
                    FeedbackNeed.grounding,
                ).order_by(FeedbackNeed.feedback_id, FeedbackNeed.position)
            )
        ).all()
        requests = (
            await s.execute(
                select(
                    RequestRow.id,
                    RequestRow.title,
                    RequestRow.kind,
                    RequestRow.theme_id,
                    RequestRow.status,
                    RequestRow.centroid,
                )
            )
        ).all()
        evidence = (await s.execute(select(Evidence.request_id, Evidence.feedback_id))).all()
        stories = (await s.execute(story_facts())).all()
        accounts = (await s.scalars(select(Account))).all()
        sections = (
            await s.execute(
                select(
                    KnowledgeChunk.id,
                    KnowledgeChunk.source,
                    KnowledgeChunk.lang,
                    KnowledgeChunk.page_slug,
                    KnowledgeChunk.anchor,
                    KnowledgeChunk.page_title,
                    KnowledgeChunk.heading,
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
    needs_of: dict[int, list[NeedFact]] = {}
    for n in need_rows:
        needs_of.setdefault(n.feedback_id, []).append(
            NeedFact(
                id=n.id,
                kind=str(n.kind),
                resolution=None if n.resolution is None else str(n.resolution),
                request_id=n.request_id,
                cited=tuple(cited_sections(n.grounding)),
            )
        )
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
            needs=tuple(needs_of.get(r.id, ())),
        )
        for r in rows
    )
    plan = await data.plan(None)  # the plan the screen shows (TV.1): plan order, RICE rank, cut line
    ranked = {i.request_id: i for i in plan.features}
    horizon = {
        "sprints": plan.horizon.sprints,
        "points": round(plan.horizon.total_points, 1),
        "cut_line": plan.cut_line,
    }
    async with sessions() as session:  # the merges not undone, read as `Changes.fate` reads them
        merges = (
            await session.execute(select(ChangeLog.targets).where(ChangeLog.operation == "merge"))
        ).scalars()
        absorbed_ids = {int(t[1].removeprefix("REQ-")) for t in merges if len(t) == 2}
    merged: dict[int, int] = {}
    for rid in sorted(absorbed_ids):
        fate = (await data.fates([ObjectRef("request", rid)])).get(ObjectRef("request", rid))
        if fate is not None and fate.operation == "merge" and fate.into is not None:
            merged[rid] = fate.into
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
                rank=None if (item := ranked.get(r.id)) is None else item.position,
                rice=None if item is None else item.rice,
                reach=None if item is None else item.reach.accounts,
                theme_id=r.theme_id,
                rice_rank=None if item is None else item.rice_rank,
                category=None if item is None else item.moscow.category,
                next_sprint=item is not None and item.next_sprint,
                po_priority=item is not None and item.override is not None and not item.override.empty,
                status=str(r.status),
                centroid=None if r.centroid is None else tuple(float(x) for x in r.centroid),
            )
            for r in requests
        ),
        stories=tuple(StoryFact(s.id, s.request_id, str(s.status)) for s in stories),
        backlog=backlog,
        intake=intake,
        accounts=tuple(AccountFact(a.id, a.name, str(a.segment), a.seats) for a in accounts),
        sections=tuple(
            SectionFact(c.id, str(c.source), str(c.lang), c.page_slug, c.anchor, c.page_title, c.heading)
            for c in sections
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
        horizon=horizon,
        merged=merged,
    )
