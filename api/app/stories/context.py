"""What a story run talks to, injected (`StoriesContext`): the real clients in the API, fakes in the tests
(hard rule 7, `tests/stories/support/fakes.py`).

The checkpointer is the API's shared one (`app/db/checkpointer.py`): a waiting story survives a restart. Plane
is opened for the push only. The drafter, critic and estimator hold the canon's prompts, rendered once.

Two reads for the Plane payload (S2, D11): `category`, the request's MoSCoW category in the plan now (its
priority in Plane; None: no plan, priority none), and `web_url`, René's public address (the « Pourquoi »
section links each feedback key to its page; None: keys without links).

One read for a batch (S3): `plan`, the plan now under a lens (`prioritization.ranking.current_plan`, no model
call), which `draft_stories` drafts the top of. None: no batch can run (a context for one story).
"""

from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from typing import Any

from langgraph.checkpoint.base import BaseCheckpointSaver

from app.core.llm import LLMRouter
from app.prioritization.rules.plan import Plan
from app.prioritization.rules.scoring import MoSCoW
from app.runtime.calls import CallSink
from app.runtime.work import NULL_WORK, WorkLog, WorkSink
from app.stories.basis.store import BasisStore
from app.stories.delivery.export import ExportSink
from app.stories.delivery.plane import PlanePort
from app.stories.drafting.draft import StoryDrafter
from app.stories.estimation.estimate import StoryEstimator
from app.stories.review.critic import StoryCritic
from app.stories.store import StoriesStore


@dataclass(frozen=True)
class StoriesContext:
    router: LLMRouter
    store: StoriesStore  # S2: story rows and runs
    basis: BasisStore  # S1: what a draft reads of its request
    drafter: StoryDrafter  # S1
    critic: StoryCritic  # S2
    estimator: StoryEstimator  # S2
    plane: Callable[[], AbstractAsyncContextManager[PlanePort]]  # opened for the push only
    exports: ExportSink
    checkpointer: BaseCheckpointSaver[Any]
    project: str = "CAD"  # the Plane project's identifier
    calls: CallSink | None = None  # the LLM call log; None: calls are not kept (tests)
    works: WorkSink | None = None  # where runs' work logs go (ADR-126); None: no log kept (tests)
    run_id: int = 0  # set per invocation by the runner
    work: WorkLog = NULL_WORK  # set per invocation with `run_id`: what each step does to the story (ADR-126)
    batch_run_id: int | None = None  # set when a batch started the draft
    category: Callable[[int], Awaitable[MoSCoW | None]] | None = None  # S2: a request's plan category
    web_url: str | None = None  # S2: René's public address, for the feedback links sent to Plane
    plan: Callable[[str | None], Awaitable[Plan]] | None = None  # S3: the plan now, under a lens
