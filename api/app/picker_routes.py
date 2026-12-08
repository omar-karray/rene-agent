"""René's `@` picker (owner's ask, 2026-12-07): the objects the PO can name in a message, found by code as
she types.

- `GET /assistant/refs?q=&types=&limit=` → up to `limit` (1 to 20, default 12) rows `{ref, type, label,
  hint}`: the object's typed key (ADR-060, `keyed`), its type, its label as the screens show it, and a few
  facts read by code for the row's second line (`RefHint`). `types` is a comma-separated subset of request,
  theme, feedback, story, account (all by default); another word is a 422.

What `q` is read as (`read_query`), and what comes back (`pick`), in this order:
- a key (`domain.keys.parse_key`: « REQ-12 », « req12 ») or a bare number (« 12 », « #12 ») → the object of
  that id first (every type that has one, for a bare number), then the ids that begin with those digits
  (« REQ-1 » offers REQ-1, then REQ-10, REQ-11…): the PO is still typing. A feedback is found by its exact
  number only (its ids are not all read). A key of a type the picker does not offer (« CAD-17 ») finds
  nothing.
- a key's prefix alone (« REQ », « th- ») → that type's objects, in its own order.
- words → requests (title, then description), themes (label, then summary), stories (title), accounts (name)
  by `word_score` (the backlog search's: accents and case folded, stems shared, a word in the title counts
  twice), best first; feedback by Flux's own text filter (`ILIKE`, `FEEDBACK_HITS` at most), scored the same
  way.
- nothing (or only stopwords) → the first `FIRST_FEW` of each type in its own order: the requests backed by
  the most accounts (the Demandes page's default order), the themes with the most requests, the newest
  feedback (Flux's order), the newest stories, the accounts by name. The PO who types `@` alone sees what she
  most likely means to talk about; the default limit (12) then leaves out the accounts, the type named least.
Ties: the type order request, theme, feedback, story, account, then the type's own order. Deterministic.

Matching is code (hard rule 1): no model, no embeddings. Picking a row writes its key in the message; the
graph reads keys in the text (`find_keys`) and its `prefetch` makes the object the turn's subject, so the
picker needs nothing else from René. A feedback's label is the extraction's key quote, or the start of its
text: customer words, displayed to the PO only, never sent to a model from here. No author field is read.
"""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Annotated, Literal, Protocol, get_args

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.assistant.tools.readers.backlog import word_score, words
from app.assistant.tools.readers.counts import account_number
from app.assistant.tools.rows import keyed
from app.catalog_routes import CatalogReader, RequestKind, RequestRow, SqlCatalogReader, ThemeRow, excerpt
from app.db.session import get_sessionmaker
from app.domain.keys import KeyType, parse_key, prefix
from app.domain.vocabulary import Channel, Segment
from app.feed_routes import AccountRow, FeedFilters, FeedRow, SqlFeedReader
from app.graphs.stories_store import Status, StoryRow
from app.request_routes import StoryRows, get_story_rows

router = APIRouter(prefix="/assistant", tags=["assistant"])

PickType = Literal["request", "theme", "feedback", "story", "account"]
PICK_TYPES: tuple[PickType, ...] = get_args(PickType)  # also the order of ties
DEFAULT_LIMIT = 12
MAX_LIMIT = 20
MAX_QUERY_CHARS = 80
FIRST_FEW = 3  # per type, when the PO has typed nothing yet
FEEDBACK_HITS = 6  # feedback found by their text, at most
LABEL_CHARS = 90  # a feedback's excerpt


# ── What the PO typed ───────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Asked:
    """The text after `@`, read by code."""

    text: str
    type: KeyType | None = None  # a key's type, or its prefix alone (« REQ »)
    number: int | None = None  # a key's number or a bare number: whole, or its first digits


_PREFIX_ONLY = re.compile(rf"({'|'.join(prefix(t) for t in PICK_TYPES)})-?", re.IGNORECASE)
_BARE = re.compile(r"#?(\d{1,9})")
_BY_PREFIX: dict[str, PickType] = {prefix(t): t for t in PICK_TYPES}


def read_query(q: str) -> Asked:
    """« REQ-12 » → request 12; « 12 » → number 12, any type; « req » → the requests; anything else: words."""
    text = q.strip()
    if (key := parse_key(text)) is not None:
        return Asked(text, key.type, key.id)
    if (only := _PREFIX_ONLY.fullmatch(text)) is not None:
        return Asked(text, _BY_PREFIX[only.group(1).upper()])
    if (bare := _BARE.fullmatch(text)) is not None:
        return Asked(text, number=int(bare.group(1)))
    return Asked(text)


def parse_types(csv: str | None) -> tuple[PickType, ...]:
    """`types=request,theme` → those types, in the tie order; none: every type. `ValueError` on another."""
    asked = {t.strip() for t in (csv or "").split(",") if t.strip()}
    unknown = sorted(asked - set(PICK_TYPES))
    if unknown:
        raise ValueError(f"unknown types {unknown}: expected some of {list(PICK_TYPES)}")
    return tuple(t for t in PICK_TYPES if t in asked) if asked else PICK_TYPES


# ── Rows ────────────────────────────────────────────────────────────────────────────────────────────


class RefHint(BaseModel):
    """The row's second line, read by code; each type fills its own fields, the others stay null."""

    kind: RequestKind | None = None  # a request's: feature or bug
    feedback: int | None = None  # a request's evidence (distinct feedback)
    requests: int | None = None  # a theme's requests
    channel: Channel | None = None  # a feedback's channel
    status: Status | None = None  # a story's status
    segment: Segment | None = None  # an account's segment


class RefRow(BaseModel):
    ref: str  # its typed key, what picking it writes in the message
    type: PickType
    label: str | None
    hint: RefHint


@dataclass(frozen=True)
class Candidate:
    """An object the picker may offer: who it is, what it is shown as, and what words find it."""

    type: PickType
    id: int
    label: str
    text: str = ""  # more words to match, counted once (a request's description, a theme's summary)
    hint: RefHint = field(default_factory=RefHint)

    def row(self) -> RefRow:
        return RefRow(**keyed(self.type, self.id, self.label), hint=self.hint)


def request_candidates(rows: Sequence[RequestRow]) -> list[Candidate]:
    """The Demandes page's default order: the most accounts, then the most feedback."""
    ordered = sorted(rows, key=lambda r: (-r.accounts, -r.evidence_count, r.id))
    return [
        Candidate("request", r.id, r.title, r.description, RefHint(kind=r.kind, feedback=r.evidence_count))
        for r in ordered
    ]


def theme_candidates(themes: Sequence[ThemeRow], requests: Sequence[RequestRow]) -> list[Candidate]:
    """The themes with the most requests first (counted here, rule 1)."""
    counts = {t.id: sum(r.theme_id == t.id for r in requests) for t in themes}
    ordered = sorted(themes, key=lambda t: (-counts[t.id], t.id))
    return [Candidate("theme", t.id, t.label, t.summary, RefHint(requests=counts[t.id])) for t in ordered]


def feedback_candidates(rows: Sequence[FeedRow]) -> list[Candidate]:
    """In Flux's order (newest first); the label is customer words, for the PO's eyes only."""
    return [
        Candidate(
            "feedback", f.id, f.key_quote or excerpt(f.text, LABEL_CHARS), f.text, RefHint(channel=f.channel)
        )
        for f in rows
    ]


def story_candidates(rows: Sequence[StoryRow]) -> list[Candidate]:
    """The stories' own order (newest first)."""
    return [Candidate("story", s.id, s.title, hint=RefHint(status=s.status)) for s in rows]


def account_candidates(rows: Sequence[AccountRow]) -> list[Candidate]:
    """By name: no relevance a picker could read cheaply, so the order the PO scans."""
    ordered = sorted(rows, key=lambda a: (a.name.casefold(), a.id))
    return [
        Candidate("account", account_number(a.id), a.name, hint=RefHint(segment=a.segment)) for a in ordered
    ]


# ── Matching (pure) ─────────────────────────────────────────────────────────────────────────────────

Pools = Mapping[PickType, Sequence[Candidate]]  # each type's candidates, in its own order


def _by_number(asked: Asked, ranked: Sequence[tuple[Candidate, int]]) -> list[Candidate]:
    """The object of that number first, then the ids that begin with its digits, by type then id."""
    digits = str(asked.number)
    found = [c for c, _ in ranked if asked.type in (None, c.type) and str(c.id).startswith(digits)]
    return sorted(found, key=lambda c: (c.id != asked.number, PICK_TYPES.index(c.type), c.id))


def _by_words(asked: Asked, ranked: Sequence[tuple[Candidate, int]]) -> list[Candidate]:
    scores = [(word_score(asked.text, c.label, c.text), c, rank) for c, rank in ranked]
    found = sorted(
        ((s, c, rank) for s, c, rank in scores if s > 0),
        key=lambda h: (-h[0], PICK_TYPES.index(h[1].type), h[2]),
    )
    return [c for _, c, _ in found]


def pick(asked: Asked, pools: Pools, limit: int) -> list[Candidate]:
    """What the picker offers for `asked`, best first, at most `limit` (the order: the module's docstring)."""
    ranked = [(c, rank) for t in PICK_TYPES for rank, c in enumerate(pools.get(t, ()))]
    if asked.number is not None:
        found = _by_number(asked, ranked)
    elif asked.type is not None:
        found = [c for c, _ in ranked if c.type == asked.type]
    elif words(asked.text):
        found = _by_words(asked, ranked)
    else:
        found = [c for c, rank in ranked if rank < FIRST_FEW]
    return found[:limit]


# ── Reading ─────────────────────────────────────────────────────────────────────────────────────────


class PickerSource(Protocol):
    """The screens' own readers, as the picker reads them; faked in the tests."""

    async def requests(self) -> list[RequestRow]: ...

    async def themes(self) -> list[ThemeRow]: ...

    async def stories(self) -> list[StoryRow]: ...

    async def accounts(self) -> list[AccountRow]: ...

    async def feedback(self, filters: FeedFilters, limit: int) -> list[FeedRow]:
        """Flux's page under these filters, newest first."""
        ...


@dataclass(frozen=True)
class SqlPickerSource:
    catalog: CatalogReader  # the Demandes page's and the themes' reader
    story_rows: StoryRows  # the Stories page's
    feed: SqlFeedReader  # Flux's: its page, its text filter, its accounts

    async def requests(self) -> list[RequestRow]:
        return await self.catalog.requests()

    async def themes(self) -> list[ThemeRow]:
        return await self.catalog.themes()

    async def stories(self) -> list[StoryRow]:
        return await self.story_rows.list_stories()

    async def accounts(self) -> list[AccountRow]:
        return await self.feed.accounts()

    async def feedback(self, filters: FeedFilters, limit: int) -> list[FeedRow]:
        return await self.feed.page(filters, None, limit)


async def _feedback(source: PickerSource, asked: Asked) -> list[FeedRow]:
    """By its exact number, by its text (Flux's `ILIKE`), else the newest few."""
    if asked.number is not None:
        return await source.feedback(FeedFilters(ids=frozenset({asked.number})), 1)
    if asked.type is None and words(asked.text):
        return await source.feedback(FeedFilters(q=asked.text), FEEDBACK_HITS)
    return await source.feedback(FeedFilters(), FIRST_FEW if asked.type is None else MAX_LIMIT)


async def read_pools(
    source: PickerSource, asked: Asked, types: Sequence[PickType]
) -> dict[PickType, list[Candidate]]:
    """Each wanted type's candidates; a type the query's key excludes is not read."""
    wanted = [t for t in types if asked.type in (None, t)]
    requests = await source.requests() if {"request", "theme"} & set(wanted) else []
    pools: dict[PickType, list[Candidate]] = {}
    if "request" in wanted:
        pools["request"] = request_candidates(requests)
    if "theme" in wanted:
        pools["theme"] = theme_candidates(await source.themes(), requests)
    if "feedback" in wanted:
        pools["feedback"] = feedback_candidates(await _feedback(source, asked))
    if "story" in wanted:
        pools["story"] = story_candidates(await source.stories())
    if "account" in wanted:
        pools["account"] = account_candidates(await source.accounts())
    return pools


def get_picker_source() -> PickerSource:
    sessions = get_sessionmaker()
    return SqlPickerSource(SqlCatalogReader(sessions), get_story_rows(), SqlFeedReader(sessions))


Source = Annotated[PickerSource, Depends(get_picker_source)]


@router.get("/refs")
async def refs(
    source: Source,
    q: Annotated[str, Query(max_length=MAX_QUERY_CHARS)] = "",
    types: str | None = None,
    limit: Annotated[int, Query(ge=1, le=MAX_LIMIT)] = DEFAULT_LIMIT,
) -> list[RefRow]:
    """The objects `q` names, best first: an exact key, then by words, then the type order request, theme,
    feedback, story, account."""
    try:
        wanted = parse_types(types)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    asked = read_query(q)
    return [c.row() for c in pick(asked, await read_pools(source, asked, wanted), limit)]
