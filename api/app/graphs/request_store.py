"""What the request nodes of `analyze` read and write in Postgres (T4.4), behind a protocol: graph
tests use a fake.

Reads: the themes with their members, the analysed items in no theme that may name a need, and the saved
requests with their kind and evidence, each as a `domain.requests.Voice` (extracted needs, verbatim
quote, vector, flag, its author's account for TU.8's bug split, and for a Plane comment its id, which backlog
matching looks up under the work items: TR.2's parent hint). Writes, in one transaction: the new requests with
their evidence rows, the evidence added to saved requests, and the backlog checks of saved requests that had
none.

Idempotency comes from the data, as for themes (ADR-022): `(theme_id, kind)` is unique on `request`, an
item already evidence is never gathered again, and evidence rows are inserted with ON CONFLICT DO NOTHING.
"""

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol, cast

from sqlalchemy import exists, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import (
    Channel,
    CustomerRequest,
    Evidence,
    Feedback,
    RequestKind,
    RequestStatus,
    Theme,
    feedback_theme,
)
from app.domain.requests import REQUEST_KINDS, KnownRequest, ThemeGroup, Voice
from app.domain.requests import RequestKind as DomainKind
from app.domain.vocabulary import FeedbackKind
from app.graphs.request_match import BacklogMatch


@dataclass(frozen=True)
class RequestSources:
    themes: list[ThemeGroup]
    known: list[KnownRequest]
    residual: list[Voice]  # analysed items in no theme, of the kinds that may name a need


@dataclass(frozen=True)
class NewRequest:
    title: str
    description: str
    kind: DomainKind
    theme_id: int | None
    evidence: tuple[Voice, ...]
    match: BacklogMatch | None  # None: the backlog could not be read, the next run checks it


class RequestStore(Protocol):
    async def request_sources(self) -> RequestSources: ...

    async def save_requests(
        self,
        new: Sequence[NewRequest],
        additions: Mapping[int, Sequence[Voice]],
        checked: Mapping[int, BacklogMatch],
        run_id: int,
    ) -> list[int]:
        """New requests with their evidence, evidence added to saved ones, backlog checks of saved ones; one
        transaction. Returns the new request ids, in order."""
        ...


def status_of(match: BacklogMatch | None) -> RequestStatus:
    return RequestStatus.MATCHED if match is not None and match.work_item_id else RequestStatus.NEW


def _evidence_rows(request_id: int, voices: Sequence[Voice]) -> list[dict[str, object]]:
    return [{"request_id": request_id, "feedback_id": int(v.feedback_id), "quote": v.quote} for v in voices]


class SqlRequestStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def request_sources(self) -> RequestSources:
        in_theme = exists().where(feedback_theme.c.feedback_id == Feedback.id)
        is_evidence = exists().where(Evidence.feedback_id == Feedback.id)
        voices_query = (
            select(
                Feedback.id,
                Feedback.kind,
                Feedback.feature_requests,
                Feedback.key_quote,
                Feedback.raw_text,
                Feedback.embedding,
                Feedback.suspicious_instruction,
                Feedback.channel,
                Feedback.source_ref,
                Feedback.account_id,
            )
            .where(
                Feedback.processed_at.is_not(None),
                Feedback.embedding.is_not(None),
                Feedback.kind.is_not(None),
                or_(in_theme, is_evidence, Feedback.kind.in_(sorted(REQUEST_KINDS))),
            )
            .order_by(Feedback.id)
        )
        async with self._sessions() as session:
            voices: dict[str, Voice] = {}
            for fid, kind, needs, quote, text, vector, suspicious, channel, source_ref, account in (
                await session.execute(voices_query)
            ).tuples():
                assert vector is not None and kind is not None  # the query keeps rows with both only
                voices[str(fid)] = Voice(
                    feedback_id=str(fid),
                    kind=cast(FeedbackKind, str(kind)),  # the column's CHECK holds the vocabulary
                    needs=tuple(needs or ()),
                    quote=quote or text[:300],
                    vector=tuple(float(x) for x in vector),
                    suspicious=bool(suspicious),
                    comment_ref=source_ref if channel == Channel.COMMENT else None,
                    account_id=account,
                )
            members: dict[int, list[Voice]] = defaultdict(list)
            for fid, theme_id in (await session.execute(select(feedback_theme))).tuples():
                if str(fid) in voices:
                    members[theme_id].append(voices[str(fid)])
            themes = [
                ThemeGroup(i, label, summary, problem, tuple(members[i]))
                for i, label, summary, problem in (
                    await session.execute(
                        select(Theme.id, Theme.label, Theme.summary, Theme.user_problem).order_by(Theme.id)
                    )
                ).tuples()
                if members[i]
            ]
            evidence: dict[int, list[Voice]] = defaultdict(list)
            for request_id, fid in (
                await session.execute(select(Evidence.request_id, Evidence.feedback_id))
            ).tuples():
                if str(fid) in voices:
                    evidence[request_id].append(voices[str(fid)])
            requests = (await session.execute(select(CustomerRequest).order_by(CustomerRequest.id))).scalars()
            known = [
                KnownRequest(
                    id=r.id,
                    theme_id=r.theme_id,
                    title=r.title,
                    description=r.description,
                    evidence=tuple(evidence[r.id]),
                    plane_issue_id=r.plane_issue_id,
                    checked=r.backlog_match is not None,
                    kind=cast(DomainKind, str(r.kind)),  # the column's CHECK holds the vocabulary
                )
                for r in requests
            ]
        themed = {v.feedback_id for group in themes for v in group.members}
        residual = [v for i, v in voices.items() if i not in themed and v.kind in REQUEST_KINDS]
        return RequestSources(themes=themes, known=known, residual=residual)

    async def save_requests(
        self,
        new: Sequence[NewRequest],
        additions: Mapping[int, Sequence[Voice]],
        checked: Mapping[int, BacklogMatch],
        run_id: int,
    ) -> list[int]:
        ids: list[int] = []
        async with self._sessions() as session, session.begin():
            for request in new:
                row = CustomerRequest(
                    title=request.title,
                    description=request.description,
                    theme_id=request.theme_id,
                    kind=RequestKind(request.kind),
                    plane_issue_id=request.match.work_item_id if request.match else None,
                    status=status_of(request.match),
                    backlog_match=request.match.model_dump(mode="json") if request.match else None,
                    first_run_id=run_id,
                )
                session.add(row)
                await session.flush()
                ids.append(row.id)
                await self._add_evidence(session, row.id, request.evidence)
            for request_id, voices in additions.items():
                await self._add_evidence(session, request_id, voices)
            for request_id, match in checked.items():
                await session.execute(
                    update(CustomerRequest)
                    .where(CustomerRequest.id == request_id, CustomerRequest.backlog_match.is_(None))
                    .values(
                        plane_issue_id=match.work_item_id,
                        status=status_of(match),
                        backlog_match=match.model_dump(mode="json"),
                    )
                )
        return ids

    @staticmethod
    async def _add_evidence(session: AsyncSession, request_id: int, voices: Sequence[Voice]) -> None:
        if voices:
            await session.execute(
                insert(Evidence).values(_evidence_rows(request_id, voices)).on_conflict_do_nothing()
            )
