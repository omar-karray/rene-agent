"""Keeps the chat's conversation list (`chat_thread`): history, search, rename and a real delete.

The LangGraph checkpoint of a thread (`chat-<uuid>`) is the record of a conversation; `chat_thread` is a
projection of it, written by code, so the history can list and search conversations without opening every
checkpoint. No model call anywhere here.

- Each conversation is its owner's (rev 2, ADR-116): the person signed in when it was created (`owner`,
  `chat_thread.username`; `local` without a gate). The history lists a person's own only; the routes answer
  another person's thread with 404, never its content (`owner_of`: a thread with no row is the one this
  process created it for, else `local`'s).
- When a turn starts (`after_question`): the row exists, its title is the first question if it has none yet
  (`title_of`), and it moved now. The window shows the title while the first answer is still being written.
- When a turn ends, answered, stopped or failed (`after_turn`): what the checkpoint holds now, projected
  (`project`): the number of exchanges, the questions and answers as text, the time of the last thing
  written. A title the PO gave is kept.
- Title: the first question, whitespace collapsed, cut at a word boundary to at most
  `TITLE_CHARS` characters, « … » included. A rename is 1 to `TITLE_MAX` characters, trimmed.
- Search: a substring of the title or the text, ignoring case and accents. `search` holds both folded
  (`fold`: lower case, accents removed by Unicode decomposition) and the query is folded the same way, so no
  database extension is needed, at the cost of one column.
- Delete (the text is erased everywhere): the checkpoint (`adelete_thread`), the row, and the `messages` /
  `response` of the model calls of the thread's runs, found by `run.stats.thread_id` (written at the start
  and at the end of every turn). The runs and the calls' numbers stay, so the console's statistics do not
  change; each erased run gets `stats.erased = true`.
- Backfill (`backfill`): a row for each conversation that has a checkpoint and none yet, run by
  `make migrate`. It only inserts missing rows: running it twice changes nothing.
"""

import unicodedata
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any, Literal, Protocol, cast

from langgraph.checkpoint.base import BaseCheckpointSaver
from pydantic import BaseModel
from sqlalchemy import (
    CursorResult,
    Delete,
    Result,
    ScalarSelect,
    Select,
    Update,
    delete,
    func,
    select,
    text,
    update,
)
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.activity.scope import LOCAL
from app.assistant.checkpoint import read_entries
from app.db.models import ChatOrigin, ChatThread, LlmCall, Run

TITLE_CHARS = 60  # a title made from the first question, « … » included
TITLE_MAX = 80  # a title the PO writes (the column's size)
LIST_MAX = 100  # conversations the history lists at most
ELLIPSIS = "…"
DASHES = chr(0x2013) + chr(0x2014)  # en and em dash
TRIM = f" ,;:.!?-{DASHES}"  # left at the end of a cut title, noise before « … »
Origin = Literal["product", "console"]


# ── The rules, pure ─────────────────────────────────────────────────────────────────────────────────────


def collapse(value: str) -> str:
    """Every run of whitespace (newlines included) as one space, none at the ends."""
    return " ".join(value.split())


def title_of(question: str) -> str:
    """The first question as a title: collapsed, cut at the last word boundary that fits `TITLE_CHARS`
    with « … », or inside a word longer than that."""
    words = collapse(question)
    if len(words) <= TITLE_CHARS:
        return words
    room = TITLE_CHARS - len(ELLIPSIS)
    space = words.rfind(" ", 0, room + 1)  # a space at `room` still leaves `room` characters before it
    head = words[:space].rstrip(TRIM) if space > 0 else ""
    return f"{head or words[:room].rstrip()}{ELLIPSIS}"


def fold(value: str) -> str:
    """For the search: lower case (casefold), accents removed (é → e, ç → c), whitespace collapsed."""
    decomposed = unicodedata.normalize("NFKD", value)
    return collapse("".join(c for c in decomposed if not unicodedata.combining(c)).casefold())


class TitleError(ValueError):
    """A title the PO wrote that is empty or too long once trimmed."""


def clean_title(value: str) -> str:
    """A rename: trimmed, inner whitespace collapsed, 1 to `TITLE_MAX` characters."""
    title = collapse(value)
    if not 1 <= len(title) <= TITLE_MAX:
        raise TitleError(f"a title has 1 to {TITLE_MAX} characters once trimmed")
    return title


@dataclass(frozen=True)
class Projection:
    """What a checkpoint's entries say about the conversation."""

    first_question: str | None
    turns: int  # the PO's messages: one per exchange
    text: str  # the questions and answers, in order, one per paragraph
    started: datetime | None  # the first message
    moved: datetime | None  # the last thing written (a message or an answer)


def _at(entry: Mapping[str, Any]) -> datetime | None:
    """When an entry was written, from its ISO `at`; None when it has none."""
    at = entry.get("at")
    return datetime.fromisoformat(at) if isinstance(at, str) and at else None


def project(entries: Sequence[Mapping[str, Any]]) -> Projection:
    """The checkpoint's entries (what the PO saw) as the row's fields. Tool chips carry no text of their own:
    their results are data the answer already cites."""
    questions = [str(e.get("text", "")) for e in entries if e.get("kind") == "user"]
    said = [str(e["text"]) for e in entries if e.get("kind") in ("user", "answer") and e.get("text")]
    times = [at for e in entries if (at := _at(e)) is not None]
    return Projection(
        first_question=questions[0] if questions else None,
        turns=len(questions),
        text="\n\n".join(said),
        started=min(times) if times else None,
        moved=max(times) if times else None,
    )


@dataclass(frozen=True)
class Fields:
    """A row's content, as the rules compute it (the stores only keep it). `owner`: the person whose
    conversation it is (ADR-116), set when the row is made and never changed."""

    title: str | None
    origin: Origin | None
    created_at: datetime
    updated_at: datetime
    turns: int
    text: str
    owner: str = LOCAL

    @property
    def search(self) -> str:
        """The folded title and text the search matches against."""
        return fold(f"{self.title or ''}\n{self.text}")


def created(origin: Origin | None, at: datetime, owner: str = LOCAL) -> Fields:
    """A new row of `owner`'s: no title, no exchange yet."""
    return Fields(title=None, origin=origin, created_at=at, updated_at=at, turns=0, text="", owner=owner)


def after_question(current: Fields | None, question: str, at: datetime, owner: str = LOCAL) -> Fields:
    """A turn starts: the row exists (origin unknown if the thread was created elsewhere, its owner the person
    asking), the title is the first question unless the row has one, and the conversation moved now."""
    row = current or created(None, at, owner)
    return replace(row, title=row.title or title_of(question), updated_at=max(row.updated_at, at))


def after_turn(current: Fields | None, projection: Projection, at: datetime, owner: str = LOCAL) -> Fields:
    """A turn ended: the checkpoint's exchanges and text; the title kept if set (by the first question or the
    PO), else made from the first question. `at` stands in for a checkpoint without times; `owner` makes a
    missing row."""
    start = projection.started or at
    row = current or created(None, start, owner)
    title = row.title or (title_of(projection.first_question) if projection.first_question else None)
    return replace(
        row,
        title=title,
        created_at=min(row.created_at, start),
        updated_at=projection.moved or at,
        turns=projection.turns,
        text=projection.text,
    )


def renamed(current: Fields, title: str) -> Fields:
    """The row with the PO's title, cleaned (`clean_title`)."""
    return replace(current, title=clean_title(title))


def matches(fields: Fields, q: str | None, owner: str) -> bool:
    """Whether a row is listed for `owner`'s search: only their own, every one for no query, else the folded
    query as a substring."""
    return fields.owner == owner and (not q or fold(q) in fields.search)


def owner_of(row_owner: str | None, created_for: str | None) -> str:
    """Whose conversation a thread is: its row's owner; with no row, the person this process created it for;
    else `local` (a conversation older than its row: the backfill and the migration leave those to `local`, so
    a signed-in person never reads one that is not theirs)."""
    return row_owner or created_for or LOCAL


# ── What the routes return ─────────────────────────────────────────────────────────────────────────────


class ThreadSummary(BaseModel):
    """One conversation in the history."""

    id: str
    title: str
    origin: Origin | None  # None: unknown (a row the backfill or a turn created)
    created_at: datetime
    updated_at: datetime
    turns: int


def summary(thread_id: str, fields: Fields) -> ThreadSummary:
    """A row as the history lists it."""
    return ThreadSummary(
        id=thread_id,
        title=fields.title or "",
        origin=fields.origin,
        created_at=fields.created_at,
        updated_at=fields.updated_at,
        turns=fields.turns,
    )


@dataclass(frozen=True)
class Erased:
    """What a delete erased besides the checkpoint."""

    row: bool  # the history row existed
    runs: int  # runs of the thread, kept, marked `erased`
    calls: int  # their model calls, texts emptied, numbers kept


# ── The store ─────────────────────────────────────────────────────────────────────────────────────────


class ThreadStore(Protocol):
    """Where the conversation rows live; each method applies one of the rules above. A row's owner is set
    when it is made (`owner`: the person the thread was created or first asked for) and only `search` and
    `owner_of` read it: the routes check the owner before any other method (ADR-116)."""

    async def create(self, thread_id: str, origin: Origin, at: datetime, owner: str) -> None:
        """A new thread's row, with the frame that started it (`created`)."""
        ...

    async def question(self, thread_id: str, question: str, at: datetime, owner: str) -> None:
        """A turn starts (`after_question`)."""
        ...

    async def turn_ended(self, thread_id: str, projection: Projection, at: datetime, owner: str) -> None:
        """A turn ended (`after_turn`)."""
        ...

    async def insert_missing(self, thread_id: str, projection: Projection, at: datetime) -> bool:
        """The backfill's row (`local`'s), only when the thread has none; whether one was added."""
        ...

    async def search(self, q: str | None, limit: int, owner: str) -> list[ThreadSummary]:
        """`owner`'s titled rows matching `q`, newest activity first."""
        ...

    async def owner_of(self, thread_id: str) -> str | None:
        """The row's owner; None when the thread has no row."""
        ...

    async def get(self, thread_id: str) -> ThreadSummary | None:
        """One titled row; None when there is none."""
        ...

    async def rename(self, thread_id: str, title: str) -> ThreadSummary | None:
        """The PO's title (`renamed`); None for an unknown thread."""
        ...

    async def erase(self, thread_id: str) -> Erased:
        """In one transaction: the thread's runs' call texts, the runs' `erased` mark, the row."""
        ...


def like_pattern(q: str) -> str:
    """A folded query as a LIKE substring pattern, its wildcards taken literally (escape character `\\`)."""
    escaped = fold(q).replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def search_query(q: str | None, limit: int, owner: str) -> Select[ChatThread]:
    """`owner`'s titled conversations matching `q`, newest activity first (the index on `username,
    updated_at`)."""
    query = select(ChatThread).where(ChatThread.username == owner, ChatThread.title.is_not(None))
    if q:
        query = query.where(ChatThread.search.like(like_pattern(q), escape="\\"))
    return query.order_by(ChatThread.updated_at.desc(), ChatThread.id).limit(limit)


def thread_runs(thread_id: str) -> ScalarSelect[int]:
    """The ids of the assistant runs of a thread: tied by `stats.thread_id`, never guessed."""
    return (
        select(Run.id)
        .where(Run.graph == "assistant", Run.stats["thread_id"].astext == thread_id)
        .scalar_subquery()
    )


def erase_statements(thread_id: str) -> tuple[Update, Update, Delete]:
    """The calls' texts emptied (numbers kept), the runs marked, the row deleted."""
    runs = thread_runs(thread_id)
    calls = update(LlmCall).where(LlmCall.run_id.in_(runs)).values(messages=[], response=None)
    marked = (
        update(Run)
        .where(Run.id.in_(runs))
        .values(stats=Run.stats.op("||")(func.jsonb_build_object("erased", True)))
    )
    return calls, marked, delete(ChatThread).where(ChatThread.id == thread_id)


def _fields(row: ChatThread) -> Fields:
    """A database row as the rules read it."""
    return Fields(
        title=row.title,
        origin=None if row.origin is None else row.origin.value,
        created_at=row.created_at,
        updated_at=row.updated_at,
        turns=row.turns,
        text=row.text,
        owner=row.username,
    )


def _write(row: ChatThread, fields: Fields) -> None:
    """The rules' fields onto a database row, its search column included."""
    row.username = fields.owner
    row.title = fields.title
    row.origin = None if fields.origin is None else ChatOrigin(fields.origin)
    row.created_at = fields.created_at
    row.updated_at = fields.updated_at
    row.turns = fields.turns
    row.text = fields.text
    row.search = fields.search


def _count(result: Result[Any]) -> int:
    """The rows an UPDATE or DELETE touched."""
    return int(cast(CursorResult[Any], result).rowcount)


class SqlThreadStore:
    """`chat_thread` in Postgres. Each change reads the row under a lock, applies the rule, writes it back."""

    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def _change(
        self,
        thread_id: str,
        change: Callable[[Fields | None], Fields | None],
        *,
        only_if_missing: bool = False,
    ) -> Fields | None:
        """Reads the row under a lock, applies `change` and writes the result; None when nothing is written
        (`change` returned None, or the row exists and `only_if_missing`)."""
        async with self._sessions() as session, session.begin():
            row = await session.get(ChatThread, thread_id, with_for_update=True)
            if row is not None and only_if_missing:
                return None
            fields = change(None if row is None else _fields(row))
            if fields is None:
                return None
            if row is None:
                row = ChatThread(id=thread_id)
                session.add(row)
            _write(row, fields)
            return fields

    async def create(self, thread_id: str, origin: Origin, at: datetime, owner: str) -> None:
        await self._change(thread_id, lambda current: current or created(origin, at, owner))

    async def question(self, thread_id: str, question: str, at: datetime, owner: str) -> None:
        await self._change(thread_id, lambda current: after_question(current, question, at, owner))

    async def turn_ended(self, thread_id: str, projection: Projection, at: datetime, owner: str) -> None:
        await self._change(thread_id, lambda current: after_turn(current, projection, at, owner))

    async def insert_missing(self, thread_id: str, projection: Projection, at: datetime) -> bool:
        done = await self._change(thread_id, lambda _: after_turn(None, projection, at), only_if_missing=True)
        return done is not None

    async def search(self, q: str | None, limit: int, owner: str) -> list[ThreadSummary]:
        async with self._sessions() as session:
            rows = (await session.scalars(search_query(q, limit, owner))).all()
        return [summary(row.id, _fields(row)) for row in rows]

    async def owner_of(self, thread_id: str) -> str | None:
        async with self._sessions() as session:
            return await session.scalar(select(ChatThread.username).where(ChatThread.id == thread_id))

    async def get(self, thread_id: str) -> ThreadSummary | None:
        async with self._sessions() as session:
            row = await session.get(ChatThread, thread_id)
        return None if row is None or row.title is None else summary(row.id, _fields(row))

    async def rename(self, thread_id: str, title: str) -> ThreadSummary | None:
        fields = await self._change(thread_id, lambda current: current and renamed(current, title))
        return None if fields is None else summary(thread_id, fields)

    async def erase(self, thread_id: str) -> Erased:
        calls, marked, row = erase_statements(thread_id)
        async with self._sessions() as session, session.begin():
            erased_calls = _count(await session.execute(calls))
            erased_runs = _count(await session.execute(marked))
            deleted = _count(await session.execute(row))
        return Erased(row=deleted > 0, runs=erased_runs, calls=erased_calls)


# ── Backfill (make migrate) ──────────────────────────────────────────────────────────────────────────


# The chat threads that have a checkpoint: what the backfill reads.
CHAT_THREADS_SQL = text(
    "select distinct thread_id from checkpoints where checkpoint_ns = '' and thread_id like 'chat-%'"
)


async def backfill(
    checkpointer: BaseCheckpointSaver[Any], store: ThreadStore, thread_ids: Iterable[str], at: datetime
) -> int:
    """A row for each conversation that has a checkpoint and no row yet; returns how many were added.
    Idempotent: an existing row (projected by a turn, renamed by the PO) is never touched. Origin unknown."""
    added = 0
    for thread_id in sorted(set(thread_ids)):
        projection = project(await read_entries(checkpointer, thread_id))
        if projection.turns and await store.insert_missing(thread_id, projection, at):
            added += 1
    return added
