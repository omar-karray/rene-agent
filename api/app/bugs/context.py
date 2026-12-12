"""What a bug sheet run talks to, injected (`BugsContext`): the real clients in the API, fakes in the tests
(rule 7). The checkpointer is the API's shared one: a waiting sheet survives a restart. Plane is opened for
the send only."""

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from typing import Any

from langgraph.checkpoint.base import BaseCheckpointSaver

from app.bugs.drafting.draft import BugSheetDrafter
from app.bugs.facts_store import FactsReader
from app.bugs.store import SheetStore
from app.core.llm import LLMRouter
from app.runtime.calls import CallSink
from app.stories.basis.store import BasisStore
from app.stories.delivery.plane import PlanePort


@dataclass(frozen=True)
class BugsContext:
    router: LLMRouter
    store: SheetStore
    basis: BasisStore  # the request and its needs, read as a story's draft reads them
    facts: FactsReader  # code's facts now: severity, the PO's override, the accounts
    drafter: BugSheetDrafter
    plane: Callable[[], AbstractAsyncContextManager[PlanePort]]  # opened for the send only
    checkpointer: BaseCheckpointSaver[Any]
    project: str = "CAD"  # the Plane project's identifier
    calls: CallSink | None = None  # the LLM call log; None: calls are not kept (tests)
    run_id: int = 0  # set per invocation by the runner
    web_url: str | None = None  # René's public address, for the feedback links sent to Plane
