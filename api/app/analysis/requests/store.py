"""What the requests stage reads and writes, behind a protocol; `SqlRequestStore` is the Postgres one.

`tests/analysis/support/fakes.py` holds the in-memory fake with the same semantics, for graph tests.

Reads: the **open** needs (a vector, no request, not set aside by the PO, neither « Sans suite » (ADR-065) nor
« Plus tard » (layer 4a), their feedback not « hors analyse », and a grounding resolution that asks for
something to build or fix: `vocabulary.REQUESTABLE`; a need not grounded yet waits), each with what its
feedback adds (flag, account, Plane comment id), all of them or only some, by id or by feedback (`place.py`,
the guided analysis); and the saved requests with their needs' vectors.
Writes, in one transaction:
the new requests (centroid, kind, backlog check), each need's `request_id`, the backlog checks of saved
requests that had none, the centroids of the requests that grew, and the `evidence` rows of every request
touched, derived from its needs (`evidence.derived_evidence`). The last two are module functions the PO's
changes reuse (`recenter_request`, `rewrite_evidence`).

Idempotency comes from the data, as for themes (ADR-022): a need is placed once (`request_id IS NULL` is both
what is read and what the update requires), so a re-run with nothing new groups, writes and matches nothing.

A run is steady against the PO deciding while it works (owner, 2026-12-12; run 4403 failed on a need set
aside « Plus tard » mid-run): the save locks the needs it was given and keeps only those still open
(`STILL_OPEN`); a need the PO placed or set aside since stays theirs, a new request left with none is not
written, and one that lost some is centred on those it keeps.
"""

from collections import defaultdict
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

from sqlalchemy import delete, func, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.analysis.requests.evidence import PlacedNeed, derived_evidence
from app.analysis.requests.match import BacklogMatch
from app.analysis.requests.model import NeedInPlace, OpenNeed, WrittenRequest, unit_mean
from app.changes.keep import need_in_analysis
from app.changes.shown import request_title
from app.core.embeddings import Vector
from app.db.models import (
    Channel,
    CustomerRequest,
    Embedding,
    Evidence,
    Feedback,
    FeedbackNeed,
    RequestKind,
    RequestStatus,
)
from app.domain.vocabulary import DOCUMENTED, NEED_KINDS, REQUESTABLE, RESOLUTIONS, NeedKind, Resolution

SAVED_PREFIX = "request-"
STATEMENTS_KEPT = 3  # a saved request's needs' statements read with it (`SavedRequest.statements`)

# A need still free to place: in no request, set aside neither « Sans suite » nor « Plus tard », its feedback
# not « hors analyse ». What a run reads and, again, what its save requires (the PO may decide in between).
STILL_OPEN = (  # « plus tard » last: `include_later` drops it
    FeedbackNeed.request_id.is_(None),
    FeedbackNeed.excluded_at.is_(None),
    need_in_analysis(),
    FeedbackNeed.later_at.is_(None),
)


def saved_key(request_id: int) -> str:
    """The matching key of a saved request (a new one's is its group key): `request-<id>`."""
    return f"{SAVED_PREFIX}{request_id}"


def parse_saved_key(key: str) -> int | None:
    """The saved request a matching key names; None for a new request's key."""
    rest = key.removeprefix(SAVED_PREFIX)
    return int(rest) if rest != key and rest.isdigit() else None


@dataclass(frozen=True)
class SavedRequest:
    """A request already saved, as grouping and matching read it."""

    id: int
    kind: str  # `feature` | `bug`
    title: str
    description: str
    need_vectors: tuple[Vector, ...]  # its needs' vectors: its members for `clustering.assign`
    checked: bool  # False: the backlog could not be read when it was saved, the next run matches it
    comment_refs: tuple[str | None, ...] = ()  # one per unflagged feedback behind it: the parent hint
    # The first distinct statements of its unflagged needs (the PO's words when theirs), at most
    # `STATEMENTS_KEPT`, in feedback order: what René's reason for a route reads of it (`guided/explain.py`)
    statements: tuple[str, ...] = ()

    @property
    def voices(self) -> int:
        """The unflagged feedback behind it: one `comment_refs` entry each."""
        return len(self.comment_refs)


class RequestStore(Protocol):
    async def open_needs(
        self,
        ids: Collection[int] = (),
        *,
        feedback_ids: Collection[int] = (),
        include_later: bool = False,
        include_answered: bool = False,
    ) -> list[OpenNeed]:
        """Needs with a vector, no request, not set aside by the PO, and a requestable resolution, by id
        (flagged ones included: code places them). `ids`, `feedback_ids`: only these needs, only the needs of
        these feedback (the guided analysis places one feedback at a time, ADR-065); empty: no such filter.
        `include_later`: the needs kept « plus tard » too (the routes card of a partial feedback, ADR-127).
        `include_answered`: the needs the documentation answers too (`exists`, `shipped`: the routes card
        shows them « déjà possible », ADR-127), each with its `resolution`."""
        ...

    async def needs_in_place(self, feedback_id: int) -> list[NeedInPlace]:
        """Every need of one feedback wherever it is now, in reading order (the panel's routes card)."""
        ...

    async def saved_requests(self) -> list[SavedRequest]:
        """Every saved request, by id."""
        ...

    async def save_requests(
        self,
        new: Sequence[WrittenRequest],
        joins: Mapping[int, Sequence[int]],
        matches: Mapping[str, BacklogMatch],
        run_id: int,
    ) -> list[int | None]:
        """New requests (with their centroid and backlog check, `matches` by their key), each need's
        `request_id` (new and joined), the checks of saved requests (`matches` by `saved_key`) that had none,
        the centroid of each joined request, then `evidence` of every touched request rewritten from its needs
        (`evidence.derived_evidence`): one transaction. Only the needs still open at the save are placed (the
        PO may have decided some since the read). Returns the new request ids in `new`'s order, None for one
        not written because none of its needs was still open."""
        ...


def status_of(match: BacklogMatch | None) -> RequestStatus:
    return RequestStatus.MATCHED if match is not None and match.work_item_id else RequestStatus.NEW


def given_needs(new: Sequence[WrittenRequest], joins: Mapping[int, Sequence[int]]) -> set[int]:
    """Every need id a save was given: those of the new requests and those joining saved ones."""
    return {n for r in new for n in r.need_ids} | {n for ids in joins.values() for n in ids}


def placed_needs(
    new: Sequence[WrittenRequest],
    ids: Sequence[int | None],
    joins: Mapping[int, Sequence[int]],
    still_open: Collection[int],
) -> dict[int, list[int]]:
    """Request id → the need ids it takes in this save (new requests by their new ids, then the joins), only
    those `still_open`; a new request not written (None) takes none."""
    placed: dict[int, list[int]] = defaultdict(list)
    for request, request_id in zip(new, ids, strict=True):
        if request_id is not None:
            placed[request_id] += [n for n in request.need_ids if n in still_open]
    for request_id, need_ids in joins.items():
        placed[request_id] += [n for n in need_ids if n in still_open]
    return {r: sorted(set(n)) for r, n in placed.items() if n}


def kept_statement(kept: list[str], statement: str | None) -> None:
    """Adds an unflagged need's statement to a request's `statements`: once, up to `STATEMENTS_KEPT`."""
    if statement and statement not in kept and len(kept) < STATEMENTS_KEPT:
        kept.append(statement)


def _need_kind(value: str) -> NeedKind:
    if value not in NEED_KINDS:
        raise ValueError(f"unknown need kind {value!r}")
    return value  # narrowed by the membership test


def _resolution(value: str) -> Resolution:
    if value not in RESOLUTIONS:
        raise ValueError(f"unknown resolution {value!r}")
    return value  # narrowed by the membership test


def _vector(value: Embedding) -> Vector:
    return [float(x) for x in value]


class SqlRequestStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def open_needs(
        self,
        ids: Collection[int] = (),
        *,
        feedback_ids: Collection[int] = (),
        include_later: bool = False,
        include_answered: bool = False,
    ) -> list[OpenNeed]:
        still_open = STILL_OPEN[:-1] if include_later else STILL_OPEN
        resolutions = REQUESTABLE | DOCUMENTED if include_answered else REQUESTABLE
        query = (
            select(
                FeedbackNeed.id,
                FeedbackNeed.feedback_id,
                FeedbackNeed.position,
                FeedbackNeed.kind,
                func.coalesce(FeedbackNeed.po_statement, FeedbackNeed.statement),  # the PO's words, if theirs
                FeedbackNeed.quotes,
                FeedbackNeed.module,
                FeedbackNeed.embedding,
                Feedback.suspicious_instruction,
                Feedback.account_id,
                Feedback.channel,
                Feedback.source_ref,
                FeedbackNeed.resolution,
            )
            .join(Feedback, Feedback.id == FeedbackNeed.feedback_id)
            .where(
                *still_open,
                FeedbackNeed.embedding.is_not(None),
                FeedbackNeed.resolution.in_(sorted(resolutions)),
            )
            .order_by(FeedbackNeed.id)
        )
        if ids:
            query = query.where(FeedbackNeed.id.in_(sorted(ids)))
        if feedback_ids:
            query = query.where(FeedbackNeed.feedback_id.in_(sorted(feedback_ids)))
        async with self._sessions() as session:
            rows = (await session.execute(query)).tuples().all()
        return [
            OpenNeed(
                id=i,
                feedback_id=f,
                position=p,
                kind=_need_kind(str(kind)),
                statement=statement,
                quotes=tuple(quotes),
                module=module,
                vector=_vector(vector),
                suspicious=bool(suspicious),
                account_id=account,
                comment_ref=ref if channel == Channel.COMMENT else None,
                resolution=None if resolution is None else _resolution(str(resolution)),
            )
            for (
                i,
                f,
                p,
                kind,
                statement,
                quotes,
                module,
                vector,
                suspicious,
                account,
                channel,
                ref,
                resolution,
            ) in rows
            if vector is not None  # the query keeps rows with one
        ]

    async def needs_in_place(self, feedback_id: int) -> list[NeedInPlace]:
        held = (
            select(FeedbackNeed.request_id, func.count().label("needs"))
            .where(FeedbackNeed.request_id.is_not(None))
            .group_by(FeedbackNeed.request_id)
            .subquery()
        )
        query = (
            select(
                FeedbackNeed.id,
                FeedbackNeed.position,
                FeedbackNeed.kind,
                func.coalesce(FeedbackNeed.po_statement, FeedbackNeed.statement),
                FeedbackNeed.embedding,
                Feedback.suspicious_instruction,
                FeedbackNeed.request_id,
                FeedbackNeed.resolution,
                FeedbackNeed.later_at.is_not(None),
                FeedbackNeed.excluded_at.is_not(None),
                held.c.needs,
            )
            .join(Feedback, Feedback.id == FeedbackNeed.feedback_id)
            .outerjoin(held, held.c.request_id == FeedbackNeed.request_id)
            .where(FeedbackNeed.feedback_id == feedback_id)
            .order_by(FeedbackNeed.position, FeedbackNeed.id)
        )
        async with self._sessions() as session:
            rows = (await session.execute(query)).tuples().all()
        return [
            NeedInPlace(
                id=i,
                feedback_id=feedback_id,
                position=p,
                kind=_need_kind(str(kind)),
                statement=statement,
                vector=None if vector is None else _vector(vector),
                suspicious=bool(suspicious),
                request_id=request,
                resolution=None if resolution is None else _resolution(str(resolution)),
                aside="excluded" if excluded else "later" if later else None,
                alone=request is not None and held_count == 1,
            )
            for (
                i,
                p,
                kind,
                statement,
                vector,
                suspicious,
                request,
                resolution,
                later,
                excluded,
                held_count,
            ) in rows
        ]

    async def saved_requests(self) -> list[SavedRequest]:
        requests = select(
            CustomerRequest.id,
            CustomerRequest.kind,
            request_title(),  # the shown title (the PO's when set): « title already taken » and the matching
            CustomerRequest.description,
            CustomerRequest.backlog_match.is_not(None),
        ).order_by(CustomerRequest.id)
        needs = (
            select(
                FeedbackNeed.request_id,
                FeedbackNeed.embedding,
                FeedbackNeed.feedback_id,
                Feedback.suspicious_instruction,
                Feedback.channel,
                Feedback.source_ref,
                func.coalesce(FeedbackNeed.po_statement, FeedbackNeed.statement),  # the PO's words, if theirs
            )
            .join(Feedback, Feedback.id == FeedbackNeed.feedback_id)
            .where(FeedbackNeed.request_id.is_not(None), FeedbackNeed.embedding.is_not(None))
            .order_by(FeedbackNeed.feedback_id, FeedbackNeed.position)
        )
        vectors: dict[int, list[Vector]] = defaultdict(list)
        voices: dict[int, dict[int, str | None]] = defaultdict(dict)
        said: dict[int, list[str]] = defaultdict(list)
        async with self._sessions() as session:
            for request_id, vector, feedback_id, suspicious, channel, ref, statement in (
                await session.execute(needs)
            ).tuples():
                if request_id is None or vector is None:
                    continue
                vectors[request_id].append(_vector(vector))
                if not suspicious:
                    voices[request_id].setdefault(feedback_id, ref if channel == Channel.COMMENT else None)
                    kept_statement(said[request_id], statement)
            rows = (await session.execute(requests)).tuples().all()
        return [
            SavedRequest(
                id=i,
                kind=str(kind),
                title=title,
                description=description,
                need_vectors=tuple(vectors[i]),
                checked=bool(checked),
                comment_refs=tuple(voices[i].values()),
                statements=tuple(said[i]),
            )
            for i, kind, title, description, checked in rows
        ]

    async def save_requests(
        self,
        new: Sequence[WrittenRequest],
        joins: Mapping[int, Sequence[int]],
        matches: Mapping[str, BacklogMatch],
        run_id: int,
    ) -> list[int | None]:
        ids: list[int | None] = []
        async with self._sessions() as session, session.begin():
            given = given_needs(new, joins)
            # Locked to the end of the transaction: a decision of the PO's waits for this save,
            # or was made before it.
            still_open = set(
                (
                    await session.execute(
                        select(FeedbackNeed.id)
                        .where(FeedbackNeed.id.in_(sorted(given)), *STILL_OPEN)
                        .with_for_update()
                    )
                ).scalars()
            )
            shrunk: list[int] = []
            for request in new:
                kept = [n for n in request.need_ids if n in still_open]
                if not kept:
                    ids.append(None)
                    continue
                match = matches.get(request.key)
                row = CustomerRequest(
                    title=request.title,
                    description=request.description,
                    kind=RequestKind(request.kind),
                    centroid=list(request.centroid),
                    plane_issue_id=match.work_item_id if match else None,
                    status=status_of(match),
                    backlog_match=match.model_dump(mode="json") if match else None,
                    first_run_id=run_id,
                )
                session.add(row)
                await session.flush()
                ids.append(row.id)
                if len(kept) < len(request.need_ids):
                    shrunk.append(row.id)
            placed = placed_needs(new, ids, joins, still_open)
            for request_id, need_ids in placed.items():
                await session.execute(
                    update(FeedbackNeed)
                    .where(FeedbackNeed.id.in_(need_ids), *STILL_OPEN)
                    .values(request_id=request_id)
                )
            for key, match in matches.items():
                if (saved := parse_saved_key(key)) is not None:
                    await session.execute(
                        update(CustomerRequest)
                        .where(CustomerRequest.id == saved, CustomerRequest.backlog_match.is_(None))
                        .values(
                            plane_issue_id=match.work_item_id,
                            status=status_of(match),
                            backlog_match=match.model_dump(mode="json"),
                        )
                    )
            for request_id in [*joins, *shrunk]:
                await recenter_request(session, request_id)
            await rewrite_evidence(session, sorted(placed))
        return ids


# ── Derived from the needs: shared with the PO's changes (`app/changes/store.py`) ─────────────────


async def recenter_request(session: AsyncSession, request_id: int) -> None:
    """A request whose needs changed: its centroid over all its needs now (kept when none has a vector)."""
    vectors = (
        await session.scalars(
            select(FeedbackNeed.embedding).where(
                FeedbackNeed.request_id == request_id, FeedbackNeed.embedding.is_not(None)
            )
        )
    ).all()
    if vectors:
        await session.execute(
            update(CustomerRequest)
            .where(CustomerRequest.id == request_id)
            .values(centroid=unit_mean([_vector(v) for v in vectors if v is not None]))
        )


async def rewrite_evidence(session: AsyncSession, request_ids: Sequence[int]) -> None:
    """The evidence of these requests, as their needs make it: one row per (request, feedback)."""
    if not request_ids:
        return
    needs = await session.execute(
        select(
            FeedbackNeed.request_id, FeedbackNeed.feedback_id, FeedbackNeed.position, FeedbackNeed.quotes
        ).where(FeedbackNeed.request_id.in_(request_ids))
    )
    rows = derived_evidence(
        PlacedNeed(request_id, feedback_id, position, quotes[0])
        for request_id, feedback_id, position, quotes in needs.tuples()
        if request_id is not None and quotes
    )
    await session.execute(delete(Evidence).where(Evidence.request_id.in_(request_ids)))
    if rows:
        await session.execute(
            insert(Evidence),
            [{"request_id": r.request_id, "feedback_id": r.feedback_id, "quote": r.quote} for r in rows],
        )
