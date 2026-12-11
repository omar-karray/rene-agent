"""In-memory stand-ins shared by the tests (offline): the Plane client, a scripted chat model that calls
tools and streams structured answers (the chat assistant, T8.1), the assistant's conversation list, and an
embedder whose model server goes off (ADR-055)."""

import itertools
import json
from collections.abc import AsyncIterator, Sequence
from datetime import UTC, datetime
from typing import Any

from langchain_core.callbacks import AsyncCallbackManagerForLLMRun, CallbackManagerForLLMRun
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from langchain_core.runnables import Runnable, RunnableLambda
from pydantic import Field, ValidationError

from app.assistant.refs import ObjectRef
from app.assistant.threads import (
    Erased,
    Fields,
    Origin,
    Projection,
    ThreadSummary,
    after_question,
    after_turn,
    created,
    matches,
    renamed,
    summary,
)
from app.connectors.plane import (
    Comment,
    IntakeItem,
    Label,
    NewWorkItem,
    PlaneClient,
    Project,
    State,
    WorkItem,
)
from app.core.embeddings import EmbeddingUnavailable, FakeEmbedder, Vector


class FakePlane(PlaneClient):
    """Plane in memory, keeping the behaviours T3.1 measured: pending intake is not in the work-item list."""

    def __init__(self) -> None:
        super().__init__("http://plane.test", "key", "cadenza")
        self._ids = (f"id-{n}" for n in itertools.count(1))
        self.project: Project | None = None
        self.state_list = [
            State(id=f"st-{name}", name=name, group="backlog")
            for name in ("Backlog", "Todo", "In Progress", "Done", "Cancelled")
        ]
        self.label_list: list[Label] = []
        self.items: list[WorkItem] = []
        self.intake: list[IntakeItem] = []
        self.comment_list: list[Comment] = []
        self.calls = 0

    def _work_item(self, name: str, html: str, **fields: Any) -> WorkItem:
        return WorkItem(
            id=next(self._ids),
            project="p",
            sequence_id=len(self.items) + len(self.intake) + 1,
            name=name,
            description_html=html,
            created_at=datetime(2026, 12, 10, tzinfo=UTC),
            **fields,
        )

    async def projects(self) -> list[Project]:
        return [self.project] if self.project else []

    async def create_project(self, name: str, identifier: str) -> Project:
        self.project = Project(id="p", identifier=identifier, name=name)
        return self.project

    async def enable_intake(self, project_id: str) -> Project:
        assert self.project
        self.project = self.project.model_copy(update={"intake_view": True})
        return self.project

    async def states(self, project_id: str) -> list[State]:
        return self.state_list

    async def labels(self, project_id: str) -> list[Label]:
        return list(self.label_list)

    async def create_label(self, project_id: str, name: str, color: str) -> Label:
        self.label_list.append(Label(id=next(self._ids), name=name))
        return self.label_list[-1]

    async def work_items(self, project_id: str) -> list[WorkItem]:
        return list(self.items)

    async def create_work_item(self, project_id: str, item: NewWorkItem) -> WorkItem:
        self.calls += 1
        fields = item.model_dump(exclude={"name", "description_html"})
        self.items.append(self._work_item(item.name, item.description_html, **fields))
        return self.items[-1]

    async def intake_items(self, project_id: str) -> list[IntakeItem]:
        return list(self.intake)

    async def create_intake_item(
        self,
        project_id: str,
        name: str,
        description_html: str,
        *,
        external_source: str | None = None,
        external_id: str | None = None,
    ) -> IntakeItem:
        self.calls += 1
        detail = self._work_item(
            name, description_html, external_source=external_source, external_id=external_id
        )
        self.intake.append(
            IntakeItem(
                id=next(self._ids),
                issue=detail.id,
                status=-2,
                issue_detail=detail,
                created_at=detail.created_at,
            )
        )
        return self.intake[-1]

    async def comments(self, project_id: str, item_id: str) -> list[Comment]:
        return [c for c in self.comment_list if c.issue == item_id]

    async def create_comment(
        self,
        project_id: str,
        item_id: str,
        comment_html: str,
        *,
        external_source: str | None = None,
        external_id: str | None = None,
    ) -> Comment:
        self.calls += 1
        self.comment_list.append(
            Comment(
                id=next(self._ids),
                issue=item_id,
                comment_html=comment_html,
                external_source=external_source,
                external_id=external_id,
                created_at=datetime(2026, 12, 10, tzinfo=UTC),
            )
        )
        return self.comment_list[-1]


# ── A chat model for the assistant (T8.1) ──────────────────────────────────────────────────────────


def tool_call(name: str, call_id: str = "", **args: Any) -> AIMessage:
    """A scripted tool turn: the model calls `name` with `args`."""
    return AIMessage("", tool_calls=[{"name": name, "args": args, "id": call_id or f"call-{name}"}])


def with_usage(message: AIMessage, input_tokens: int, output_tokens: int) -> AIMessage:
    """A scripted call that reports its token usage, as a provider does in `usage_metadata`."""
    total = input_tokens + output_tokens
    usage = {"input_tokens": input_tokens, "output_tokens": output_tokens, "total_tokens": total}
    return message.model_copy(update={"usage_metadata": usage})


def answer_json(reponse: str, refs: Sequence[tuple[str, int]] = ()) -> AIMessage:
    """A scripted streamed answer: the JSON the json_schema call returns, `reponse` before `refs`, its refs
    written as keys (`("request", 3)` → « REQ-3 », ADR-060)."""
    body = {"reponse": reponse, "refs": [str(ObjectRef(t, i)) for t, i in refs]}  # type: ignore[arg-type]
    return AIMessage(json.dumps(body, ensure_ascii=False))


class ScriptedToolModel(GenericFakeChatModel):
    """Stands in for the provider's chat model in the assistant's tests.

    - `bind_tools` returns the model itself and records the tools bound (and any keyword, e.g. a
      `tool_choice`); `bind(response_format=...)` goes through LangChain and reaches `_astream` as a keyword.
    - Each call, invoked or streamed, takes the next item of `script`: an `AIMessage` (tool calls kept), or an
      exception, which is raised (a provider failure).
    - Streaming yields the content in pieces of `piece` characters, like a server sending tokens, then the
      message's `usage_metadata`, if it has one, in a last empty chunk (where OpenAI-compatible servers put
      it).
    - `seen` keeps every message list the model received, so a test can prove what never reached it.
    """

    messages: Any = Field(default_factory=lambda: iter(()))
    script: list[Any] = Field(default_factory=list)
    seen: list[list[BaseMessage]] = Field(default_factory=list)
    tools: list[list[dict[str, Any]]] = Field(default_factory=list)
    tool_kwargs: list[dict[str, Any]] = Field(default_factory=list)  # keywords given to bind_tools
    streamed: list[dict[str, Any]] = Field(default_factory=list)  # keywords of each streamed call
    piece: int = 6

    def bind_tools(self, tools: Sequence[Any], **kwargs: Any) -> "ScriptedToolModel":  # type: ignore[override]
        self.tools.append([dict(t) for t in tools])
        self.tool_kwargs.append(kwargs)
        return self

    def with_structured_output(self, schema: Any, **kwargs: Any) -> Runnable[Any, Any]:  # type: ignore[override]
        """A structured call (René's intent read, TC.36): the next item of `script`, its content parsed by
        `schema` as the provider's json_schema answer is; an invalid one is a parsing error, which the router
        feeds back for its one retry."""

        async def call(messages: Sequence[BaseMessage]) -> dict[str, Any]:
            message = self._next(list(messages))
            try:
                parsed = schema.model_validate_json(str(message.content))
            except ValidationError as e:
                return {"parsed": None, "parsing_error": str(e), "raw": message}
            return {"parsed": parsed, "parsing_error": None, "raw": message}

        return RunnableLambda(call)

    def _next(self, messages: list[BaseMessage]) -> AIMessage:
        self.seen.append(list(messages))
        if not self.script:
            raise AssertionError("the scripted model has no answer left")
        out = self.script.pop(0)
        if isinstance(out, BaseException):
            raise out
        assert isinstance(out, AIMessage)
        return out

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        return ChatResult(generations=[ChatGeneration(message=self._next(messages))])

    async def _astream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: AsyncCallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[ChatGenerationChunk]:
        self.streamed.append(kwargs)
        message = self._next(messages)
        content = str(message.content)
        for start in range(0, len(content), self.piece):
            yield ChatGenerationChunk(message=AIMessageChunk(content=content[start : start + self.piece]))
        if message.usage_metadata:  # an OpenAI-compatible server asked for `include_usage`: one last chunk
            yield ChatGenerationChunk(
                message=AIMessageChunk(content="", usage_metadata=message.usage_metadata)
            )


class MemoryThreads:
    """`chat_thread` in memory, on the same rules as `SqlThreadStore` (`app/assistant/threads.py`). `runs`:
    the run log the turns wrote (`MemoryRuns.runs`); `calls`: their model calls by run id. A delete erases
    in both."""

    def __init__(
        self,
        runs: dict[int, dict[str, Any]] | None = None,
        calls: dict[int, list[dict[str, Any]]] | None = None,
    ) -> None:
        self.rows: dict[str, Fields] = {}
        self.runs = runs if runs is not None else {}
        self.calls = calls if calls is not None else {}

    async def create(self, thread_id: str, origin: Origin, at: datetime, owner: str) -> None:
        self.rows.setdefault(thread_id, created(origin, at, owner))

    async def question(self, thread_id: str, question: str, at: datetime, owner: str) -> None:
        self.rows[thread_id] = after_question(self.rows.get(thread_id), question, at, owner)

    async def turn_ended(self, thread_id: str, projection: Projection, at: datetime, owner: str) -> None:
        self.rows[thread_id] = after_turn(self.rows.get(thread_id), projection, at, owner)

    async def insert_missing(self, thread_id: str, projection: Projection, at: datetime) -> bool:
        if thread_id in self.rows:
            return False
        self.rows[thread_id] = after_turn(None, projection, at)
        return True

    async def search(self, q: str | None, limit: int, owner: str) -> list[ThreadSummary]:
        found = [(i, f) for i, f in self.rows.items() if f.title is not None and matches(f, q, owner)]
        found.sort(key=lambda row: row[0])
        found.sort(key=lambda row: row[1].updated_at, reverse=True)
        return [summary(i, f) for i, f in found[:limit]]

    async def owner_of(self, thread_id: str) -> str | None:
        row = self.rows.get(thread_id)
        return None if row is None else row.owner

    async def get(self, thread_id: str) -> ThreadSummary | None:
        row = self.rows.get(thread_id)
        return None if row is None or row.title is None else summary(thread_id, row)

    async def rename(self, thread_id: str, title: str) -> ThreadSummary | None:
        if (row := self.rows.get(thread_id)) is None:
            return None
        self.rows[thread_id] = renamed(row, title)
        return summary(thread_id, self.rows[thread_id])

    async def erase(self, thread_id: str) -> Erased:
        runs = [i for i, r in self.runs.items() if (r.get("stats") or {}).get("thread_id") == thread_id]
        erased_calls = 0
        for run_id in runs:
            self.runs[run_id]["stats"] = {**self.runs[run_id]["stats"], "erased": True}
            for call in self.calls.get(run_id, []):
                call.update(messages=[], response=None)
                erased_calls += 1
        return Erased(row=self.rows.pop(thread_id, None) is not None, runs=len(runs), calls=erased_calls)


class DownEmbedder(FakeEmbedder):
    """The model server going off: `works_for` calls answered, then every call refused, as `ServerEmbedder`
    refuses it when the server cannot be reached."""

    def __init__(self, works_for: int = 0) -> None:
        super().__init__(dimension=256)
        self.calls, self.works_for = 0, works_for

    def embed(self, texts: Sequence[str]) -> list[Vector]:
        self._call()
        return super().embed(texts)

    def embed_query(self, text: str) -> Vector:
        self._call()
        return super().embed_query(text)

    def _call(self) -> None:
        self.calls += 1
        if self.calls > self.works_for:
            raise EmbeddingUnavailable("the model server is unreachable (ConnectError)")
