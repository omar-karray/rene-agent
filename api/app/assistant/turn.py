"""Runs one chat turn end to end: a PO message, from the first tool to the answer, recorded as a `run` row.

Each turn is a run of graph `assistant` with its steps and its model calls; the thread is checkpointed under
`chat-<uuid>`. Every model call of the turn is fitted in the window of the model that answers it (ADR-061,
`ContextBudget.for_model`). The run's stats say which tool set answered and its revision (ADR-073, ADR-084),
the tools called, the budget report of each model call, the focus and the prompt versions sent. A turn that
fails once its run started (a provider out of service, a call over its window, a bug) stays in the thread
(ADR-081): its question, then an `error` entry with the short line code wrote (`failure.describe_failure`),
sent live as the `error` event.
"""

import asyncio
import logging
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from datetime import datetime
from typing import Any, cast
from uuid import uuid4

from langchain_core.callbacks import BaseCallbackHandler
from pydantic import BaseModel

from app.activity.scope import enter_thread
from app.assistant.failure import TurnFailure, describe_failure
from app.assistant.graph.build import CompiledAssistant, compiled, thread_config
from app.assistant.graph.guide import guided_stats
from app.assistant.graph.prepare import user_entry
from app.assistant.graph.state import AssistantContext, AssistantState, PageContext
from app.assistant.guided.moves import GuidedButton
from app.assistant.memory.focus import Focus, focus_of
from app.assistant.views import prompts_sent, skill_sent
from app.core.llm import LLMRouter
from app.runtime.calls import CallLog
from app.runtime.recorder import StepRecorder

log = logging.getLogger(__name__)


def focus_stats(focus: Focus) -> dict[str, Any]:
    """The focus as a run's stats keep it (the console, the Focus eval): its objects, not their cards."""
    return {k: v for k, v in focus.to_state().items() if k != "cards"}


class TurnOutcome(BaseModel):
    """A finished turn: its run, its thread and turn number, and the answer entry the PO sees."""

    run_id: int
    thread_id: str
    turn: int
    answer: dict[str, Any]


CHAT_PREFIX = "chat-"  # every assistant thread id starts so; other graphs use their own (`story-…`)


def new_thread_id() -> str:
    """A fresh chat thread id: `chat-<uuid hex>`."""
    return f"{CHAT_PREFIX}{uuid4().hex}"


_closing: set["asyncio.Future[None]"] = set()  # run rows being closed after a stop, kept from the GC


async def run_turn(
    context: AssistantContext,
    thread_id: str,
    question: str,
    page: PageContext | None = None,
    on_started: Callable[[int], None] | None = None,
    *,
    chosen: str | None = None,  # `local`, `mistral` or a catalog provider id (rev 3)
    chosen_model: str | None = None,
    button: GuidedButton | None = None,
    po_name: str | None = None,
) -> TurnOutcome:
    """One PO message, from the first tool to the answer, recorded as a `run` (graph `assistant`).

    `chosen`: the PO's own model for the chat (the app sends it, checked by the route); without it, the
    console's choice for `assistant`, else the environment default (ADR-062). `chosen_model`: one of that
    provider's allowed models; without it, the console's model when its provider is `chosen`, else
    the provider's default. `run.model` records the one that answered. `button`: the guided entry's button
    the PO pressed with this message (TC.37): code runs that step of the guided analysis. `po_name`: the
    signed-in PO's display name, said to a self-hosted model only (`self_hosted_name`, rule 12)."""
    enter_thread(thread_id)  # what the turn records is this conversation's (its digest leaves it out)
    llm = await context.router.for_graph("assistant", chosen=chosen, chosen_model=chosen_model)
    run_id = await context.runs.start_run(llm.provider, llm.model_name, thread_id)
    if on_started is not None:
        on_started(run_id)
    recorder = StepRecorder()
    callbacks: list[BaseCallbackHandler] = [recorder]
    if context.calls is not None:
        callbacks.append(CallLog(run_id, context.calls))
    # Every call of the turn fits the window of the model that answers it (ADR-061): its catalog entry's,
    # else the settings', else the default; less what it may write.
    limits = llm.limits
    ctx = replace(
        context,
        router=llm,
        run_id=run_id,
        tools=replace(context.tools, thread_id=thread_id),
        budget=context.budget.for_model(limits.context, limits.output_cap),
        po_name=self_hosted_name(llm, po_name),
    )
    graph = compiled(ctx.checkpointer)
    graph_input: AssistantState = {
        "question": question,
        "context": None if page is None else page.model_dump(mode="json"),
        "guided_button": None if button is None else button.model_dump(mode="json"),
    }
    started = time.perf_counter()

    def stats(**more: Any) -> dict[str, Any]:
        """The run row's stats: what every turn records, then `more`."""
        return {
            "thread_id": thread_id,
            "seconds": round(time.perf_counter() - started, 2),
            "steps": [s.model_dump() for s in recorder.steps()],
            # The tool set that answered and its revision (ADR-073, ADR-084): what names a bench answer, and
            # tells a run before a change of the set's tools from one after it. Every run, the eval's too.
            "toolset": ctx.toolset.name,
            "toolset_revision": ctx.toolset.revision,
            **more,
        }

    try:
        state = cast(
            AssistantState, await graph.ainvoke(graph_input, thread_config(thread_id, callbacks), context=ctx)
        )
    except BaseException as e:  # a stop (CancelledError) is recorded like a failure, then goes on
        stopped = not isinstance(e, Exception)
        if not stopped:  # the thread keeps the failed turn, the PO sees it live (ADR-081)
            failure = describe_failure(
                e, llm.configs[llm.active], ctx.clock()
            )  # a limit's `until`: real time
            await _fail(ctx, graph, thread_id, question, page, failure, graph_input["guided_button"])
        closing = asyncio.ensure_future(
            context.runs.finish_run(
                run_id, stats(stopped=True) if stopped else stats(error=f"{type(e).__name__}: {e}"[:500])
            )
        )
        _closing.add(closing)
        closing.add_done_callback(_closing.discard)
        await asyncio.shield(closing)  # a second stop while the row is written does not leave it open
        raise
    entries = state.get("entries", [])
    turn = state["turn"]
    chips = [e for e in entries if e["kind"] == "tool" and e["turn"] == turn]
    final = next(e for e in reversed(entries) if e["kind"] == "answer")
    await context.runs.finish_run(
        run_id,
        stats(
            turn=turn,
            tools=[c["name"] for c in chips],
            prefetched=sum(1 for c in chips if c.get("auto")),
            tool_errors=sum(1 for c in chips if "error" in c),
            rounds=state.get("rounds", 0),
            tool_turns=state.get("tool_turns", 0),
            invalid_calls=state.get("invalid", 0),
            # tool calls the model wrote as text and code recovered (`recover_tool_calls`, ADR-121 amended)
            recovered_calls=state.get("recovered", 0),
            fallback=final["fallback"],
            reworded=final.get("reworded", []),  # section links code renamed rather than fall back (ADR-079)
            clarified=final.get("clarify", False),
            context=state.get("budget_log", []),  # tokens per block, per model call (ADR-061)
            focus=focus_stats(focus_of(state)),
            prompts=prompts_sent(state),
            skill=skill_sent(state, context.toolset),  # the skill whose method the agent read (ADR-091)
            dropped_links=final.get("dropped_links", []),  # links to unread refs code removed (ADR-091, B)
            refused=final.get("refused", []),  # each refused attempt's reasons: why a fallback fell back
            steered=state.get("steered"),  # the tool offered alone in the first round (a what-if, ADR-099)
            # the tools the agent bound, by the router's read (rev 2 layer 3): their scope and names
            bound=state.get("bound"),
            # the PO's intent as read first (TC.36, ADR-106): kind, code or model, confidence, the path taken
            intent=state.get("intent"),
            refused_calls=state.get("refused_calls", []),  # each call code refused, and why (ADR-100)
            # a step of the guided analysis code ran instead of the model (TC.37); absent on other turns
            **({"guided": guided_stats(final)} if "guided" in final else {}),
        ),
    )
    return TurnOutcome(run_id=run_id, thread_id=thread_id, turn=turn, answer=final)


def self_hosted_name(llm: LLMRouter, po_name: str | None) -> str | None:
    """The PO's display name as the turn's prompts may say it: only on a self-hosted provider; a cloud one
    gets none (rule 12, the owner's word for R13), whatever its masker would do with it."""
    return None if llm.configs[llm.active].cloud else po_name


async def _fail(
    ctx: AssistantContext,
    graph: CompiledAssistant,
    thread_id: str,
    question: str,
    page: PageContext | None,
    failure: TurnFailure,
    button: Mapping[str, Any] | None = None,
) -> None:
    """A failed turn, kept in its thread and sent live. The event goes out even when the thread cannot be
    written (the checkpointer down with the rest): the PO then sees the failure until the next reload."""
    turn: int | None = None
    try:
        turn = await record_failure(graph, thread_id, question, page, failure, ctx.clock(), button)
    except Exception:
        log.exception("assistant: could not record the failed turn of %s", thread_id)
    await ctx.emit(
        {
            "type": "error",
            "turn": turn,
            "detail": failure.detail,
            "summary": failure.summary,
            "retryable": failure.retryable,
            "cause": failure.cause,  # whom it blames: the workbench records it (ADR-096)
            # the provider's limit (rev 3): the notice on the composer reads it; absent on other failures
            **({"limit": failure.limit} if failure.limit is not None else {}),
        }
    )


async def record_failure(
    graph: CompiledAssistant,
    thread_id: str,
    question: str,
    page: PageContext | None,
    failure: TurnFailure,
    at: datetime,
    button: Mapping[str, Any] | None = None,
) -> int:
    """Writes a failed turn into the thread's checkpoint, as if its `answer` step had run: the PO's question
    (with the card's `button` it is, if any) when `prepare`'s step was not saved (the failure came first),
    then the `error` entry, with the question again so « Réessayer » works after a reload. Returns the turn's
    number. The model's transcript is left as it is: the next turn's `prepare` repairs what a failure left
    dangling, as after a stop."""
    config = thread_config(thread_id)
    values = cast(AssistantState, (await graph.aget_state(config)).values or {})
    turn = values.get("turn", 0)
    entries = values.get("entries") or []
    update: AssistantState = {}
    added: list[dict[str, Any]] = []
    if not _asked_and_open(entries, turn, question):
        turn += 1
        added.append(user_entry(turn, question, page, at, button))
        update["turn"] = turn
    added.append(
        {
            "kind": "error",
            "turn": turn,
            "at": at.isoformat(timespec="seconds"),
            "detail": failure.detail,
            "summary": failure.summary,
            "retryable": failure.retryable,
            "question": question,
            # kept with the turn: after a reload the notice is read again from the last error, until `until`
            **({"limit": failure.limit} if failure.limit is not None else {}),
        }
    )
    update["entries"] = added
    await graph.aupdate_state(config, update, as_node="answer")
    return turn


def _asked_and_open(entries: Sequence[Mapping[str, Any]], turn: int, question: str) -> bool:
    """`prepare` saved this question as `turn`, and nothing ended that turn yet (no answer, no error)."""
    of_turn = [e for e in entries if e.get("turn") == turn]
    asked = any(e.get("kind") == "user" and e.get("text") == question for e in of_turn)
    return asked and not any(e.get("kind") in ("answer", "error") for e in of_turn)
