"""What the ingest graph reads and writes in Postgres (T3.2), behind a protocol so graph tests run on a fake.

Each method is one short transaction. Idempotency is the database's job: `(channel, source_ref)` is unique and
the insert says `ON CONFLICT DO NOTHING`, so two runs at once still store each feedback once. The one update,
`mark_relayed` (TT.3), touches only rows with no account yet: it never overrides an account the sender's
domain or the in-app widget vouched for.

The insert stages `feedback.ingested` in its own transaction (ADR-064), with what it really inserted per
channel: René's digest says « 5 retours ingérés » only for rows the database holds.
"""

from collections import Counter
from collections.abc import Collection, Iterable, Sequence
from typing import Any, Protocol

from pydantic import BaseModel, ConfigDict
from sqlalchemy import select, tuple_, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.sql.dml import ReturningInsert

from app.activity.log import stage
from app.activity.scope import current_run
from app.db import runs
from app.db.models import Account, Channel, Feedback
from app.domain.activity import NewEvent, run_key
from app.ingest.normalize import NewFeedback

FeedbackKey = tuple[str, str]  # (channel, source_ref): the natural key of a feedback


class Unattributed(BaseModel):
    """A stored feedback with no account and not yet marked as written by staff."""

    model_config = ConfigDict(frozen=True)

    key: FeedbackKey
    author: str | None
    text: str


class Relayed(BaseModel):
    """A staff message: marked `internal_author`, linked to the account it names (None: it names none)."""

    model_config = ConfigDict(frozen=True)

    key: FeedbackKey
    account_id: str | None


class IngestStore(Protocol):
    async def account_domains(self) -> dict[str, str]:
        """Account id → e-mail domain."""
        ...

    async def account_names(self) -> dict[str, str]:
        """Account id → the account's full name."""
        ...

    async def unattributed(self) -> list[Unattributed]: ...

    async def mark_relayed(self, marks: Sequence[Relayed]) -> None: ...

    async def known_keys(self) -> set[FeedbackKey]: ...

    async def known_hashes(self, hashes: Collection[str]) -> set[str]:
        """Those of `hashes` already stored."""
        ...

    async def insert(self, rows: Sequence[NewFeedback]) -> set[FeedbackKey]:
        """Inserts what is not there yet; returns the keys actually inserted."""
        ...

    async def ids_of(self, rows: Sequence[NewFeedback]) -> dict[FeedbackKey, int]:
        """By each row's key, the id of the stored feedback that holds it: the row under its own key, else the
        earliest stored with the same words (`content_hash`). A row held by none is left out."""
        ...

    async def start_run(self, graph: str) -> int: ...

    async def finish_run(self, run_id: int, stats: dict[str, Any]) -> None: ...


class SqlIngestStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def account_domains(self) -> dict[str, str]:
        async with self._sessions() as session:
            rows = await session.execute(select(Account.id, Account.domain))
            return {account_id: domain for account_id, domain in rows.tuples()}

    async def account_names(self) -> dict[str, str]:
        async with self._sessions() as session:
            rows = await session.execute(select(Account.id, Account.name))
            return {account_id: name for account_id, name in rows.tuples()}

    async def unattributed(self) -> list[Unattributed]:
        query = select(Feedback.channel, Feedback.source_ref, Feedback.author, Feedback.raw_text).where(
            Feedback.account_id.is_(None), Feedback.internal_author.is_(False)
        )
        async with self._sessions() as session:
            rows = (await session.execute(query)).tuples()
            return [Unattributed(key=(str(c), ref), author=a, text=t) for c, ref, a, t in rows]

    async def mark_relayed(self, marks: Sequence[Relayed]) -> None:
        async with self._sessions() as session, session.begin():
            for mark in marks:
                channel, source_ref = mark.key
                await session.execute(
                    update(Feedback)
                    .where(
                        Feedback.channel == channel,
                        Feedback.source_ref == source_ref,
                        Feedback.account_id.is_(None),  # never overrides an account a source vouched for
                    )
                    .values(internal_author=True, account_id=mark.account_id)
                )

    async def known_keys(self) -> set[FeedbackKey]:
        async with self._sessions() as session:
            rows = await session.execute(select(Feedback.channel, Feedback.source_ref))
            return {(str(channel), ref) for channel, ref in rows.tuples()}

    async def known_hashes(self, hashes: Collection[str]) -> set[str]:
        if not hashes:
            return set()
        async with self._sessions() as session:
            rows = await session.scalars(
                select(Feedback.content_hash).where(Feedback.content_hash.in_(list(hashes)))
            )
            return set(rows)

    async def insert(self, rows: Sequence[NewFeedback]) -> set[FeedbackKey]:
        if not rows:
            return set()
        statement = insert_feedback([row.model_dump() for row in rows])
        async with self._sessions() as session, session.begin():
            inserted = await session.execute(statement)
            keys = {(str(channel), ref) for channel, ref in inserted.tuples()}
            if keys:
                await stage(session, ingested_event(channel for channel, _ in keys))
            return keys

    async def ids_of(self, rows: Sequence[NewFeedback]) -> dict[FeedbackKey, int]:
        if not rows:
            return {}
        keys = [(r.channel, r.source_ref) for r in rows]
        hashes = sorted({r.content_hash for r in rows})
        query = (
            select(Feedback.id, Feedback.channel, Feedback.source_ref, Feedback.content_hash)
            .where(
                tuple_(Feedback.channel, Feedback.source_ref).in_(keys) | Feedback.content_hash.in_(hashes)
            )
            .order_by(Feedback.id)
        )
        async with self._sessions() as session:
            found = (await session.execute(query)).tuples().all()
        by_key = {(str(channel), ref): i for i, channel, ref, _ in found}
        by_hash: dict[str, int] = {}
        for i, _, _, content_hash in found:
            by_hash.setdefault(content_hash, i)  # the earliest: ids ascend
        held = {key: by_key.get(key, by_hash.get(r.content_hash)) for key, r in zip(keys, rows, strict=True)}
        return {key: i for key, i in held.items() if i is not None}

    async def start_run(self, graph: str) -> int:
        return await runs.start_run(self._sessions, graph)

    async def finish_run(self, run_id: int, stats: dict[str, Any]) -> None:
        await runs.finish_run(self._sessions, run_id, stats)


def ingested_event(channels: Iterable[str]) -> NewEvent:
    """`feedback.ingested`: the rows inserted, in total and per channel, tied to the ingest run when there is
    one (`make ingest`, the API's runs, Studio: always)."""
    by_channel = dict(sorted(Counter(channels).items()))
    run_id = current_run()
    refs = (run_key(run_id),) if run_id is not None else ()
    data = {"total": sum(by_channel.values()), "by_channel": by_channel}
    return NewEvent("feedback.ingested", "pipeline", refs=refs, data=data)


def insert_feedback(values: list[dict[str, Any]]) -> ReturningInsert[Channel, str]:
    """`INSERT … ON CONFLICT (channel, source_ref) DO NOTHING RETURNING channel, source_ref`."""
    return (
        insert(Feedback)
        .values(values)
        .on_conflict_do_nothing(index_elements=[Feedback.channel, Feedback.source_ref])
        .returning(Feedback.channel, Feedback.source_ref)
    )


class SqlFeedbackLookup:
    """A stored feedback by its natural key: what a caller that delivered a message finds once ingest has read
    it (Flux's « Recevoir un retour client », `app/seedgen/sample.py`)."""

    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def find(self, channel: str, source_ref: str) -> int | None:
        async with self._sessions() as session:
            found: int | None = await session.scalar(
                select(Feedback.id).where(Feedback.channel == channel, Feedback.source_ref == source_ref)
            )
            return found
