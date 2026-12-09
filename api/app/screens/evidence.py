"""A request's evidence, row by row (TU.3): `GET /requests/{id}/evidence?offset=&limit=`.

The evidence of a request is the feedback that justifies it (rule 5), each row keeping the verbatim quote
chosen when the feedback became evidence (`evidence.quote`: the extraction's key quote, T4.4). Until now the
screens showed only the few ids a rationale cites; this is the whole list, for the shared evidence panel.

- Per row: the feedback id, the stored quote, the channel, when the customer wrote it, its kind as extraction
  read it, the account (the company: id, name, segment; no author column is ever selected, so no person's
  name or e-mail can be returned), whether Cadenza staff relayed it (TT.3) and the `suspicious_instruction`
  flag.
- A flagged feedback (signal #7) keeps its row, its id and its flag, with `quote` null: its words were
  addressed to an AI, and the PO reads them in the feedback sheet (`GET /feedback/{id}`), never here.
- Order: newest first (`received_at` descending, then the feedback id descending), stable since an id is
  unique. Pages by `offset` and `limit` (20 by default, 100 at most) with the `total`: an offset rather than
  Flux's keyset, because a request's evidence changes only when an analysis runs, never while the PO pages,
  and a page can say « 21-40 sur 53 ».
- An unknown request is a 404; a request with no evidence an empty page (`total` 0).

The quote is customer text, returned as data (rule 11): the page shows it as plain text. No model is called.
"""

from collections.abc import Sequence
from datetime import datetime
from typing import Annotated, Any, Protocol

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import Account, CustomerRequest, Evidence, Feedback
from app.db.session import get_sessionmaker
from app.domain.vocabulary import Channel, FeedbackKind
from app.screens.feed import FeedAccount

router = APIRouter(tags=["requests"])

DEFAULT_LIMIT = 20
MAX_LIMIT = 100
MAX_OFFSET = 10_000  # the largest request has a few dozen rows: a bound, not a limit in practice


# ── Rows, as the reader returns them ────────────────────────────────────────────────────────────────


class EvidenceRow(BaseModel):
    """One evidence row joined to its feedback and account: never the feedback's author or its text."""

    model_config = ConfigDict(frozen=True)

    feedback_id: int
    quote: str  # `evidence.quote`, verbatim
    channel: Channel
    received_at: datetime
    kind: FeedbackKind | None
    account: FeedAccount | None  # None: a sender of no known account (ADR-027)
    internal_author: bool
    suspicious: bool


class EvidenceReader(Protocol):
    async def total(self, request_id: int) -> int | None:
        """The request's evidence count; None when the request does not exist."""
        ...

    async def page(self, request_id: int, offset: int, limit: int) -> list[EvidenceRow]:
        """One page of the request's evidence, newest first (`received_at`, then id, descending)."""
        ...


# ── Views ───────────────────────────────────────────────────────────────────────────────────────────


class EvidenceItem(BaseModel):
    feedback_id: int
    quote: str | None  # the verbatim quote stored with the evidence; None when flagged: open the feedback
    channel: Channel
    received_at: datetime
    kind: FeedbackKind | None
    account: FeedAccount | None
    internal_author: bool  # written by Cadenza staff relaying the account (TT.3)
    suspicious_instruction: bool  # addressed to an AI (signal #7): its words are never returned here


class EvidencePage(BaseModel):
    request_id: int
    items: list[EvidenceItem]
    total: int  # every evidence row of the request, all pages
    offset: int
    limit: int


# ── Assembly (pure) ─────────────────────────────────────────────────────────────────────────────────


def evidence_item(row: EvidenceRow) -> EvidenceItem:
    """A row as the panel shows it; a flagged one without its quote (rule 11)."""
    return EvidenceItem(
        feedback_id=row.feedback_id,
        quote=None if row.suspicious else row.quote,
        channel=row.channel,
        received_at=row.received_at,
        kind=row.kind,
        account=row.account,
        internal_author=row.internal_author,
        suspicious_instruction=row.suspicious,
    )


# ── SQL ─────────────────────────────────────────────────────────────────────────────────────────────


def evidence_query(request_id: int, offset: int, limit: int) -> Select[*tuple[Any, ...]]:
    """Every column a row needs and no author column (`Feedback.author` and `raw_text` are never selected)."""
    return (
        select(
            Evidence.feedback_id,
            Evidence.quote,
            Feedback.channel,
            Feedback.received_at,
            Feedback.kind,
            Account.id,
            Account.name,
            Account.segment,
            Feedback.internal_author,
            Feedback.suspicious_instruction,
        )
        .join(Feedback, Feedback.id == Evidence.feedback_id)
        .outerjoin(Account, Account.id == Feedback.account_id)
        .where(Evidence.request_id == request_id)
        .order_by(Feedback.received_at.desc(), Feedback.id.desc())
        .offset(offset)
        .limit(limit)
    )


class SqlEvidenceReader:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def total(self, request_id: int) -> int | None:
        query = (
            select(func.count(Evidence.feedback_id))
            .select_from(CustomerRequest)
            .outerjoin(Evidence, Evidence.request_id == CustomerRequest.id)
            .where(CustomerRequest.id == request_id)
            .group_by(CustomerRequest.id)
        )
        async with self._sessions() as session:
            count: int | None = (await session.execute(query)).scalar_one_or_none()
            return count

    async def page(self, request_id: int, offset: int, limit: int) -> list[EvidenceRow]:
        async with self._sessions() as session:
            query = evidence_query(request_id, offset, limit)
            rows: Sequence[Any] = (await session.execute(query)).all()
            return [
                EvidenceRow.model_validate(  # channel, kind and segment validated against the vocabulary
                    {
                        "feedback_id": i,
                        "quote": quote,
                        "channel": channel,
                        "received_at": at,
                        "kind": kind,
                        "account": None
                        if account is None
                        else {"id": account, "name": name, "segment": segment},
                        "internal_author": bool(internal),
                        "suspicious": bool(flag),
                    }
                )
                for i, quote, channel, at, kind, account, name, segment, internal, flag in rows
            ]


def get_evidence_reader() -> EvidenceReader:
    return SqlEvidenceReader(get_sessionmaker())


Reader = Annotated[EvidenceReader, Depends(get_evidence_reader)]


@router.get("/requests/{request_id}/evidence")
async def request_evidence(
    request_id: int,
    reader: Reader,
    offset: Annotated[int, Query(ge=0, le=MAX_OFFSET)] = 0,
    limit: Annotated[int, Query(ge=1, le=MAX_LIMIT)] = DEFAULT_LIMIT,
) -> EvidencePage:
    """A request's evidence, newest first, a page at a time, each row with its stored quote."""
    total = await reader.total(request_id)
    if total is None:
        raise HTTPException(status_code=404, detail=f"request {request_id} does not exist")
    rows = await reader.page(request_id, offset, limit) if offset < total else []
    return EvidencePage(
        request_id=request_id,
        items=[evidence_item(row) for row in rows],
        total=total,
        offset=offset,
        limit=limit,
    )
