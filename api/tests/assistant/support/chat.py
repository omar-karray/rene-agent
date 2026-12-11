"""Helpers other test files import, first written for `tests/assistant/graph/test_graph.py`."""

import asyncio
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver

from app.assistant.graph.state import AssistantContext, PageContext
from app.assistant.refs import RecordType
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.sets.v2 import V2
from app.assistant.turn import TurnOutcome, run_turn
from app.core.llm import LLMRouter
from app.core.llm.config import ModelLimits, Quirk
from app.domain.vocabulary import Segment
from app.retrieval.feedback_search import SearchHit
from tests.assistant.support.world import FakeData, FakeDrafts
from tests.support.fakes import ScriptedToolModel

ENV = {
    "LMSTUDIO_URL": "http://mac-mini.test:1234/v1",
    "LMSTUDIO_MODEL": "gemma-test",
    "LLM_PROVIDER": "local",
}


DEMO_NOW = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)


THREAD = "chat-test"


# The scripted model's window: wide, so a test of something else never meets it (ADR-061); a test of the
# window chooses its own (`Chat(window=…)`).
WIDE_WINDOW = 131_072

STOP = AIMessage("")  # a tool turn with no tool call: the model has what it needs


class MemoryRuns:
    def __init__(self) -> None:
        self.runs: dict[int, dict[str, Any]] = {}

    async def start_run(self, provider: str, model: str, thread_id: str) -> int:
        self.runs[len(self.runs) + 1] = {
            "provider": provider,
            "model": model,
            "stats": {"thread_id": thread_id},
        }
        return len(self.runs)

    async def finish_run(self, run_id: int, stats: dict[str, Any]) -> None:
        self.runs[run_id]["stats"] = stats


class Chat:
    """One test's world: the model, the readers, the stories, the checkpointer and the events emitted."""

    def __init__(
        self,
        *script: Any,
        data: FakeData | None = None,
        drafts: FakeDrafts | None = None,
        quirks: tuple[Quirk, ...] = (),
        window: int | None = WIDE_WINDOW,
    ) -> None:
        """`quirks` and `window`: the chat model's, as the catalog would declare them (ADR-121, ADR-061);
        `window` None: the model declares none (the settings' or the default window applies)."""
        self.model = ScriptedToolModel(script=list(script))
        self.data = data or FakeData()
        self.drafts = drafts or FakeDrafts()
        self.quirks = quirks
        self.window = window
        self.saver = InMemorySaver()
        self.runs = MemoryRuns()
        self.events: list[dict[str, Any]] = []

    def context(self) -> AssistantContext:
        async def emit(event: dict[str, Any]) -> None:
            self.events.append(event)

        return AssistantContext(
            router=self.router(),
            tools=ToolEnv(data=self.data, drafts=self.drafts),
            checkpointer=self.saver,
            runs=self.runs,
            demo_now=DEMO_NOW,
            emit=emit,
            clock=lambda: DEMO_NOW,
            toolset=V2,  # René's tool set (ADR-110)
        )

    def router(self) -> LLMRouter:
        """The router on the scripted model, its quirks and window declared as the catalog would."""
        router = LLMRouter(ENV, models={"local": self.model})
        local = router.configs["local"]
        limits = {} if self.window is None else {local.model: ModelLimits(context=self.window)}
        quirks = {local.model: self.quirks} if self.quirks else {}
        router.configs["local"] = replace(local, model_quirks=quirks, model_limits=limits)
        return router

    def ask(self, question: str, page: PageContext | None = None) -> TurnOutcome:
        return asyncio.run(run_turn(self.context(), THREAD, question, page))

    def kinds(self) -> list[str]:
        return [e["type"] if e["type"] != "status" else f"status:{e['phase']}" for e in self.events]

    def answers(self) -> list[dict[str, Any]]:
        return [e for e in self.events if e["type"] == "answer"]

    def streamed_text(self) -> str:
        return "".join(e["text"] for e in self.events if e["type"] == "token")

    def system_seen(self, call: int) -> str:
        return str(self.model.seen[call][0].content)

    def block_seen(self, call: int, tag: str) -> str:
        """A volatile block the model received in a call (`contexte_ecran`, `focus`): at the end of the PO's
        message, never in the instructions (ADR-061: the prompt cache)."""
        opening = f"<{tag}>\n"
        assert opening not in self.system_seen(call)
        text = next(str(m.content) for m in reversed(self.model.seen[call]) if opening in str(m.content))
        return text[text.index(f"<{tag}>") + len(tag) + 2 : text.index(f"</{tag}>")].strip()

    def screen_seen(self, call: int) -> str:
        return self.block_seen(call, "contexte_ecran")


def everything_seen(model: ScriptedToolModel) -> str:
    return "\n".join(repr(m) for call in model.seen for m in call)


class Collide(FakeData):
    """Feedback 12 exists too: « #12 » names a feedback and a request."""

    async def exists(self, kind: RecordType, ref_id: int) -> bool:
        return (kind, ref_id) == ("feedback", 12) or await super().exists(kind, ref_id)


class Blocking(FakeData):
    """A search that never ends: the turn is stopped while the tool runs."""

    def __init__(self) -> None:
        super().__init__()
        self.started = asyncio.Event()

    async def search(
        self, query: str, *, theme_id: int | None, segment: Segment | None, limit: int
    ) -> list[SearchHit]:
        self.started.set()
        await asyncio.Event().wait()
        return []  # pragma: no cover
