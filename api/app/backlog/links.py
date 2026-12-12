"""Which feedback leads to which Plane work item (T7.6): the join behind the Flux page, computed by code.

A feedback is behind a work item through any of four links, each kept by name so the page can say why
(rule 5):
- `request`: its request was matched to the item by the backlog check
  (`request.plane_issue_id`, T4.4), the feedback being one of the request's evidence;
- `story`: its request has a story René pushed to Plane as this item (`story.plane_issue_id`, T6.4);
- `comment`: it is a customer comment posted under the item (its `source_ref` is the comment id; the parent
  comes from the Plane snapshot, `app/backlog/snapshot.py`);
- `intake`: it arrived as the intake ticket that is this item (its `source_ref` is the intake id).

The first two come from our database and hold without Plane; the last two need a snapshot. Without one, a
reference keeps the identifier the backlog check stored (`matched_ref`) or none, and comment and intake links
are simply absent: the caller says the backlog was unavailable.

The reader returns rows for every linked request and every Plane-sourced feedback (a few hundred at most);
grouping, counting and the verdicts are plain Python here (rule 1), tested on fakes.
"""

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol, cast

from pydantic import BaseModel, ConfigDict
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.backlog.snapshot import BacklogSnapshot
from app.changes.shown import request_title
from app.db.models import CustomerRequest, Evidence, Feedback, Story
from app.db.session import get_sessionmaker
from app.db.story_kinds import STORIES
from app.domain.requests import RELATIONS, Relation, matched_ref
from app.screens.catalog import RequestKind

Via = Literal["request", "story", "comment", "intake"]
VIA_ORDER: tuple[Via, ...] = ("request", "story", "comment", "intake")
PlaneChannel = Literal["comment", "intake"]


# ── Rows, as the reader returns them ────────────────────────────────────────────────────────────────


class _Row(BaseModel):
    model_config = ConfigDict(frozen=True)


class LinkedRequest(_Row):
    """A request tied to Plane: matched to a work item, or with a story pushed there, or both."""

    id: int
    title: str
    kind: RequestKind
    plane_issue_id: str | None  # the work item the backlog check matched; None: only a story links it
    # `analysis.requests.match.BacklogMatch` as stored: verdicts, refs
    backlog_match: dict[str, Any] | None = None
    stories: tuple[tuple[int, str], ...] = ()  # (story id, work item id) of its stories pushed to Plane
    feedback_ids: tuple[int, ...] = ()  # its evidence


class PlaneSourced(_Row):
    """A feedback that came from Plane, with the id its channel gave it."""

    feedback_id: int
    channel: PlaneChannel
    source_ref: str  # the comment id or the intake id


class LinkRows(_Row):
    requests: tuple[LinkedRequest, ...] = ()
    sourced: tuple[PlaneSourced, ...] = ()


class LinkReader(Protocol):
    async def link_rows(self) -> LinkRows: ...


# ── The join (pure) ─────────────────────────────────────────────────────────────────────────────────


class RequestOnItem(BaseModel):
    """A request tied to a work item, as the backlog row shows it."""

    id: int
    title: str
    kind: RequestKind
    matched: bool  # the backlog check matched it to this item
    verdict: Relation | None  # the judge's relation to this item (`meme_besoin`, `couvre`); None: v1, story
    story_id: int | None  # its story pushed as this item, if any


class BacklogRef(BaseModel):
    """A work item a feedback leads to, and through what."""

    id: str
    ref: str | None  # CAD-12; None when Plane could not be read and nothing stored it
    title: str | None  # the work item's title, when Plane could be read
    via: list[Via]


@dataclass
class _Item:
    requests: dict[int, RequestOnItem] = field(default_factory=dict)
    feedback: dict[int, set[Via]] = field(default_factory=lambda: defaultdict(set))


def _verdict(backlog_match: Mapping[str, Any] | None, item_id: str) -> Relation | None:
    relations = (backlog_match or {}).get("relations")
    for judged in relations if isinstance(relations, list) else []:
        if isinstance(judged, Mapping) and judged.get("id") == item_id:
            relation = judged.get("relation")
            return cast(Relation, relation) if relation in RELATIONS else None
    return None


class BacklogIndex:
    """Work item ↔ feedback, both ways, with the reason of each link."""

    def __init__(self, snapshot: BacklogSnapshot | None, rows: LinkRows) -> None:
        self.snapshot = snapshot
        self._items: dict[str, _Item] = defaultdict(_Item)
        self._known_refs: dict[str, str] = {}  # work item id → reference stored by the backlog check
        self._plane = {i.id: i for i in snapshot.items} if snapshot else {}
        for request in rows.requests:
            self._add_request(request)
        if snapshot is not None:
            parents = snapshot.comment_parents()
            for source in rows.sourced:
                parent = (parents if source.channel == "comment" else snapshot.intake).get(source.source_ref)
                # A pending intake ticket is not in the backlog (Plane lists it once accepted): no link yet.
                if parent in self._plane:
                    self._items[parent].feedback[source.feedback_id].add(source.channel)
        self._by_feedback: dict[int, dict[str, set[Via]]] = defaultdict(dict)
        for item_id, item in self._items.items():
            for feedback_id, vias in item.feedback.items():
                self._by_feedback[feedback_id][item_id] = vias

    def _add_request(self, request: LinkedRequest) -> None:
        targets: dict[str, tuple[bool, int | None]] = {}
        if request.plane_issue_id:
            targets[request.plane_issue_id] = (True, None)
            if ref := matched_ref(request.backlog_match):
                self._known_refs.setdefault(request.plane_issue_id, ref)
        for pushed, item_id in request.stories:
            matched, _ = targets.get(item_id, (False, None))
            targets[item_id] = (matched, pushed)
        for item_id, (matched, story_id) in targets.items():
            item = self._items[item_id]
            item.requests[request.id] = RequestOnItem(
                id=request.id,
                title=request.title,
                kind=request.kind,
                matched=matched,
                verdict=_verdict(request.backlog_match, item_id) if matched else None,
                story_id=story_id,
            )
            for feedback_id in request.feedback_ids:
                if matched:
                    item.feedback[feedback_id].add("request")
                if story_id is not None:
                    item.feedback[feedback_id].add("story")

    def feedback_of(self, item_id: str) -> set[int]:
        """The distinct feedback behind a work item, whatever the link."""
        item = self._items.get(item_id)
        return set(item.feedback) if item else set()

    def feedback_via(self, item_id: str, via: Via) -> list[int]:
        """The feedback behind a work item through one link, by id (`intake`: the ticket it arrived as)."""
        item = self._items.get(item_id)
        return sorted(f for f, vias in item.feedback.items() if via in vias) if item else []

    def requests_on(self, item_id: str) -> list[RequestOnItem]:
        item = self._items.get(item_id)
        return sorted(item.requests.values(), key=lambda r: r.id) if item else []

    def refs_of(self, feedback_id: int) -> list[BacklogRef]:
        """The work items a feedback leads to: those Plane lists first, by sequence, then the others by id."""
        refs = []
        for item_id, vias in self._by_feedback.get(feedback_id, {}).items():
            plane = self._plane.get(item_id)
            refs.append(
                BacklogRef(
                    id=item_id,
                    ref=plane.ref if plane else self._known_refs.get(item_id),
                    title=plane.title if plane else None,
                    via=[v for v in VIA_ORDER if v in vias],
                )
            )
        return sorted(refs, key=lambda r: self._order(r.id))

    def _order(self, item_id: str) -> tuple[int, int, str]:
        plane = self._plane.get(item_id)
        return (0, plane.sequence_id, item_id) if plane else (1, 0, item_id)


# ── SQL ─────────────────────────────────────────────────────────────────────────────────────────────


class SqlLinkReader:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def link_rows(self) -> LinkRows:
        # a story René pushed; a bug's sheet sent to Plane is no story link (ADR-123)
        pushed = select(Story.request_id).where(STORIES, Story.plane_issue_id.is_not(None))
        requests_q = select(
            CustomerRequest.id,
            request_title(),
            CustomerRequest.kind,
            CustomerRequest.plane_issue_id,
            CustomerRequest.backlog_match,
        ).where(or_(CustomerRequest.plane_issue_id.is_not(None), CustomerRequest.id.in_(pushed)))
        stories_q = select(Story.id, Story.request_id, Story.plane_issue_id).where(
            STORIES, Story.plane_issue_id.is_not(None)
        )
        sourced_q = select(Feedback.id, Feedback.channel, Feedback.source_ref).where(
            Feedback.channel.in_(["comment", "intake"])
        )
        async with self._sessions() as session:
            requests = (await session.execute(requests_q)).tuples().all()
            ids = [r[0] for r in requests]
            evidence_q = select(Evidence.request_id, Evidence.feedback_id).where(Evidence.request_id.in_(ids))
            evidence = (await session.execute(evidence_q)).tuples().all() if ids else []
            # a sent story is never deleted, so it holds its request (`story.live_has_request`)
            stories = [
                (i, r, p) for i, r, p in (await session.execute(stories_q)).tuples().all() if r is not None
            ]
            sourced = (await session.execute(sourced_q)).tuples().all()
        return assemble_rows(requests, evidence, stories, sourced)


def assemble_rows(
    requests: Sequence[tuple[int, str, str, str | None, dict[str, Any] | None]],
    evidence: Sequence[tuple[int, int]],
    stories: Sequence[tuple[int, int, str | None]],
    sourced: Sequence[tuple[int, str, str]],
) -> LinkRows:
    """The reader's tuples as typed rows (vocabularies validated)."""
    by_request: dict[int, list[int]] = defaultdict(list)
    for request_id, feedback_id in evidence:
        by_request[request_id].append(feedback_id)
    pushed: dict[int, list[tuple[int, str]]] = defaultdict(list)
    for story_id, request_id, item_id in stories:
        if item_id:
            pushed[request_id].append((story_id, item_id))
    return LinkRows(
        requests=tuple(
            LinkedRequest.model_validate(
                {
                    "id": i,
                    "title": title,
                    "kind": str(kind),
                    "plane_issue_id": item,
                    "backlog_match": match,
                    "stories": tuple(sorted(pushed[i])),
                    "feedback_ids": tuple(sorted(by_request[i])),
                }
            )
            for i, title, kind, item, match in requests
        ),
        sourced=tuple(
            PlaneSourced.model_validate({"feedback_id": f, "channel": str(channel), "source_ref": ref})
            for f, channel, ref in sourced
        ),
    )


def get_link_reader() -> LinkReader:
    return SqlLinkReader(get_sessionmaker())
