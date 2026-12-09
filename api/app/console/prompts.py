"""Developer console, "Prompts" (TC.8): every prompt file, where it is used, and what the call log says of it.

Read-only: a prompt changes in git, then `make eval` (hard rule 6). Two views:
- `/console/prompts`: each file in pipeline order, with its version and history, the graph and nodes using it
  and the schema its answer fills (`app/console/prompt_usage.py`, the one declaration), and from the call log
  (`llm_call`, TC.4) how many calls used it and the last one;
- `/console/prompts/{name}`: the same, plus the system text and the user template as in the file, its slots
  (trusted context in the system part; data in the user part, with what it carries and its delimiter), the
  output JSON schema, and its last calls, each with what the Runs tab needs to open it.

Calls are matched to a prompt by the rule `prompt_usage` states (by run graph and node for instructions, by
the message's opening for a prompt sent as a message) and counted by Postgres (hard rule 1). The counts cover
every version of the file: the log keeps the rendered text, not the version. `None` means outside the call log
(the eval baseline), never a guess.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Any, Literal, Protocol

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import ColumnElement, column, exists, func, select, tuple_
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.console.prompt_usage import (
    BY_NAME,
    USAGES,
    Scope,
    SentAs,
    Usage,
    marker,
    node_pairs,
    slots_of,
    text_of,
)
from app.db.models import LlmCall, Run
from app.db.session import get_sessionmaker

router = APIRouter(prefix="/console", tags=["console"])

RECENT_CALLS = 10  # on a prompt's detail


# ── the call log, behind a protocol (the tests use a fake) ──────────────────────────────────────────────


@dataclass(frozen=True)
class CallMatch:
    """Which logged calls used a prompt: those of these (graph, node) pairs, or those carrying `opening`."""

    pairs: tuple[tuple[str, str], ...] = ()
    opening: str | None = None

    @classmethod
    def of(cls, usage: Usage) -> "CallMatch | None":
        """None: the prompt runs outside the call log (the eval baseline)."""
        if (opening := marker(usage)) is not None:
            return cls(opening=opening)
        pairs = tuple(node_pairs(usage))
        return cls(pairs=pairs) if pairs else None

    @property
    def by(self) -> Literal["node", "message"]:
        return "message" if self.opening is not None else "node"


class CallRef(BaseModel):
    """One logged call, as the Runs tab opens it (`/console/runs?run={run_id}&node={node}`)."""

    call_id: int
    run_id: int
    graph: str
    node: str
    seq: int
    at: datetime


class PromptCalls(BaseModel):
    total: int
    recent: list[CallRef]  # newest first


class PromptLogReader(Protocol):
    async def calls(self, match: CallMatch, recent: int) -> PromptCalls: ...


class SqlPromptLogReader:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    @staticmethod
    def _where(match: CallMatch) -> ColumnElement[bool]:
        if match.opening is None:
            return tuple_(Run.graph, LlmCall.node).in_(match.pairs)
        message = func.jsonb_array_elements(LlmCall.messages).table_valued(column("value", JSONB)).alias("m")
        return exists(
            select(1)
            .select_from(message)
            .where(
                message.c.value["role"].astext == "human",
                func.starts_with(message.c.value["content"].astext, match.opening),
            )
        )

    async def calls(self, match: CallMatch, recent: int) -> PromptCalls:
        where = self._where(match)
        async with self._sessions() as session:
            total = await session.scalar(
                select(func.count()).select_from(LlmCall).join(Run, Run.id == LlmCall.run_id).where(where)
            )
            rows = await session.execute(
                select(LlmCall.id, LlmCall.run_id, Run.graph, LlmCall.node, LlmCall.seq, LlmCall.created_at)
                .join(Run, Run.id == LlmCall.run_id)
                .where(where)
                .order_by(LlmCall.id.desc())
                .limit(recent)
            )
            refs = [
                CallRef(call_id=i, run_id=r, graph=g, node=n, seq=s, at=at)
                for i, r, g, n, s, at in rows.tuples()
            ]
        return PromptCalls(total=total or 0, recent=refs)


def get_prompt_log_reader() -> PromptLogReader:
    return SqlPromptLogReader(get_sessionmaker())


Reader = Annotated[PromptLogReader, Depends(get_prompt_log_reader)]


# ── views ───────────────────────────────────────────────────────────────────────────────────────────────


class PromptSummary(BaseModel):
    name: str
    version: str | None  # None: the unversioned retry, sent as is
    history: list[str]  # the file's notes after the header (`v2 (TT.3): …`), as written
    scope: Scope  # graph | shared (the retry) | eval (the baseline)
    graph: str | None
    nodes: list[str]
    sent_as: SentAs  # instructions (system + user template) | message (an extra human message)
    schema_name: str | None  # the Pydantic class the answer fills; None: see `note`
    note: str
    matched_by: Literal["node", "message"] | None  # how calls are counted; None: outside the call log
    calls: int | None  # every version; None: outside the call log
    last_call: CallRef | None


class SlotView(BaseModel):
    name: str
    part: Literal["system", "user"]
    untrusted: bool  # in the user part: data, never instructions (rule 11)
    customer: bool  # customer text, or text written from it
    source: str | None  # what it carries (user part)
    delimiter: str | None  # the tag it sits in, or `message` when it is the whole message


class PromptDetail(PromptSummary):
    system: str | None  # None: the file has no instructions part
    user: str
    slots: list[SlotView]
    output_schema: dict[str, Any] | None
    recent_calls: list[CallRef]  # newest first, at most RECENT_CALLS


def summary(usage: Usage, logged: PromptCalls | None, match: CallMatch | None) -> PromptSummary:
    text = text_of(usage)
    return PromptSummary(
        name=usage.prompt,
        version=text.version,
        history=list(text.history),
        scope=usage.scope,
        graph=usage.graph,
        nodes=list(usage.nodes),
        sent_as=usage.sent_as,
        schema_name=usage.schema.__name__ if usage.schema else None,
        note=usage.note,
        matched_by=match.by if match else None,
        calls=logged.total if logged else None,
        last_call=logged.recent[0] if logged and logged.recent else None,
    )


def slot_views(usage: Usage) -> list[SlotView]:
    return [
        SlotView(
            name=s.name,
            part=s.part,
            untrusted=s.part == "user",
            customer=bool(s.source and s.source.customer),
            source=s.source.text if s.source else None,
            delimiter=s.delimiter,
        )
        for s in slots_of(usage)
    ]


async def _logged(reader: PromptLogReader, match: CallMatch | None, recent: int) -> PromptCalls | None:
    return await reader.calls(match, recent) if match else None


@router.get("/prompts")
async def prompts(reader: Reader) -> list[PromptSummary]:
    views: list[PromptSummary] = []
    for usage in USAGES:
        match = CallMatch.of(usage)
        views.append(summary(usage, await _logged(reader, match, 1), match))
    return views


@router.get("/prompts/{name}")
async def prompt(name: str, reader: Reader) -> PromptDetail:
    if (usage := BY_NAME.get(name)) is None:
        raise HTTPException(status_code=404, detail="unknown prompt")
    match = CallMatch.of(usage)
    logged = await _logged(reader, match, RECENT_CALLS)
    text = text_of(usage)
    return PromptDetail(
        **summary(usage, logged, match).model_dump(),
        system=text.system,
        user=text.user,
        slots=slot_views(usage),
        output_schema=usage.schema.model_json_schema() if usage.schema else None,
        recent_calls=logged.recent if logged else [],
    )
