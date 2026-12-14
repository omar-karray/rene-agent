"""Wires the `assistant` graph (ARCHITECTURE §4.5, ADR-045): the PO's chat, a small custom tool loop.

  START ─ prepare ─┬─ guide ─ END            (a step of the guided analysis: code runs it, TC.37)
                   ├─ clarify ─ END          (a bare number naming several objects: code asks, ADR-060)
                   └─ read_intent ─┬─ tools ─ answer ─ END   (a what-if, René's docs: code's call, TC.36)
                                   ├─ guide ─ END            (an analysis asked in words: rev 2 L6.2)
                                   ├─ answer ─ END           (« ok » after a decided card: code's line)
                                   └─ agent ─┬─ tools ─ agent      (one tool per round, at most MAX_ROUNDS)
                                             ├─ agent              (an invalid call: one retry, the error)
                                             └─ answer ─ END       (no tool call, or the cap reached)

Each node lives in its own module of this package: `prepare.py`, `guide.py`, `clarify.py`, `read_intent.py`,
`agent.py`, `tool_call.py` (the `tools` node) and `answer.py`. `prepare` routes to `guide` when the message is
a step of the guided analysis, to `clarify` when it has a question to ask, else to `read_intent`, which reads
the PO's intent (ADR-106) and sets `next` to `tools` (code's own call), `guide` (an analysis read, which
opens the guided session) or `agent`; `agent` sets `next` to
`tools`, `agent` or `answer`; `tools` returns to `agent`, or to `answer` after code's call ran.

A custom loop rather than LangGraph's prebuilt agent: every model call goes through `LLMRouter` (the
concurrency gate, redaction, hard rule 3), the answer is a separate structured call checked by code (rule 2),
and the loop holds code checks the prebuilt one cannot (arguments, caps, the PO's story intent). Node names
are part of every stored checkpoint: they never change.
"""

from collections.abc import Sequence
from typing import Any

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from app.assistant.graph.agent import agent
from app.assistant.graph.answer import answer
from app.assistant.graph.clarify import clarify
from app.assistant.graph.guide import guide
from app.assistant.graph.prepare import prepare
from app.assistant.graph.read_intent import read_intent
from app.assistant.graph.state import AssistantContext, AssistantState
from app.assistant.graph.tool_call import tool_call


def after_prepare(state: AssistantState) -> str:
    """`guide` for a step of the guided analysis, `clarify` when `prepare` has a question to ask, else
    `read_intent`."""
    if state.get("guided"):
        return "guide"
    return "clarify" if state.get("clarify") else "read_intent"


def after_intent(state: AssistantState) -> str:
    """Where `read_intent` routed the turn: `tools` for code's own call, `guide` for an analysis read (rev 2
    L6.2), `answer` for code's confirmation of a decided card (René logic 1), else the agent loop."""
    routed = state.get("next")
    return routed if routed in ("tools", "guide", "answer") else "agent"


def after_agent(state: AssistantState) -> str:
    """Where `agent` routed the turn (`next`), `answer` by default."""
    return state.get("next", "answer")


def after_tools(state: AssistantState) -> str:
    """`answer` once code's own call ran (TC.36), else back to the agent loop."""
    return "answer" if state.get("next") == "answer" else "agent"


def build_graph() -> StateGraph[AssistantState, AssistantContext, AssistantState, AssistantState]:
    """The uncompiled graph: its seven nodes and their edges."""
    graph = StateGraph(AssistantState, context_schema=AssistantContext)
    graph.add_node("prepare", prepare)
    graph.add_node("guide", guide)
    graph.add_node("clarify", clarify)
    graph.add_node("read_intent", read_intent)
    graph.add_node("agent", agent)
    graph.add_node("tools", tool_call)
    graph.add_node("answer", answer)
    graph.add_edge(START, "prepare")
    graph.add_conditional_edges("prepare", after_prepare, ["guide", "clarify", "read_intent"])
    graph.add_edge("guide", END)
    graph.add_edge("clarify", END)
    graph.add_conditional_edges("read_intent", after_intent, ["tools", "guide", "answer", "agent"])
    graph.add_conditional_edges("agent", after_agent, ["tools", "agent", "answer"])
    graph.add_conditional_edges("tools", after_tools, ["agent", "answer"])
    graph.add_edge("answer", END)
    return graph


type CompiledAssistant = CompiledStateGraph[AssistantState, AssistantContext, AssistantState, AssistantState]

GRAPH = build_graph().compile(name="assistant")  # drawn by the console; turns compile with the checkpointer


def thread_config(thread_id: str, callbacks: Sequence[BaseCallbackHandler] = ()) -> RunnableConfig:
    """The run config that addresses a thread's checkpoint, with the callbacks that trace the turn."""
    return {"configurable": {"thread_id": thread_id}, "callbacks": list(callbacks)}


def compiled(checkpointer: BaseCheckpointSaver[Any]) -> CompiledAssistant:
    """The graph on a checkpointer: how a turn runs and how a thread is read or written between turns."""
    return build_graph().compile(checkpointer=checkpointer, name="assistant")
