"""Builds what each model call of a turn receives, and each call's budget report (ADR-061).

`tool_view` builds the agent's messages: the instructions and the earlier exchanges first, so the model
server reuses its prompt cache, then this turn's question with the screen, the focus and the activity, its
tool calls and results, and the no-tool reminder when it applies. `answer_view` builds the answer call's
messages: the same history, then the question with every tool result of the turn, delimited (rule 11). The
prompts are the files of `app/prompts/` (rule 6).
"""

import logging
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage

from app.assistant.graph.binding import SKILL_SETS, active_skill
from app.assistant.graph.state import AssistantState
from app.assistant.intent import PROMPT as INTENT
from app.assistant.memory.budget import ContextBudget, estimate_tokens, measure
from app.assistant.memory.focus import EMPTY
from app.assistant.memory.history import current, earlier, message_tokens
from app.assistant.memory.results import fit_results, turn_data
from app.assistant.skills.model import Skill
from app.assistant.skills.registry import NONE, active_text, catalogue
from app.assistant.tools.sets.names import ToolSetName
from app.assistant.tools.sets.toolset import ToolSet
from app.assistant.tools.sets.v1 import V1
from app.core.prompts import Prompt, load_prompt

log = logging.getLogger(__name__)


SYSTEM = load_prompt("assistant_system")
ANSWER = load_prompt("assistant_answer")
# The no-tool reminder: one file for both sets, the bound set's readers written in by code (`ToolSet.readers`,
# ADR-075).
NUDGE = load_prompt("assistant_nudge")
NUDGES: dict[ToolSetName, Prompt] = {"v1": NUDGE, "v2": NUDGE}


NO_TOOL = "(aucun outil appelé pour cette question)"  # the answer call's data when no tool ran


Report = dict[str, Any]  # one model call's tokens per block (`memory.budget.measure`)


def notes_text(notes: Sequence[str]) -> str:
    """The screen's notes as a bulleted list, « - (aucun) » when there are none."""
    return "\n".join(f"- {n}" for n in notes) if notes else "- (aucun)"


def date_text(at: datetime) -> str:
    """The day the prompts give as today (`demo_now`), ISO."""
    return at.date().isoformat()


def _volatile(state: AssistantState) -> tuple[str, str, str]:
    """The blocks that change from turn to turn, sent last (the prompt cache): the screen, the focus, what
    happened since the last message."""
    activity = state.get("activity_block") or EMPTY
    return notes_text(state.get("notes", [])), state.get("focus_block") or EMPTY, activity


def system_text(demo_now: datetime, toolset: ToolSet, skill: Skill | None = None) -> str:
    """The agent's instructions: the bound set's tool names (`prompt_slots`), the skills the PO may start
    (titles and descriptions only: progressive disclosure, ADR-091) and the method of the one she started.
    A set the skills are not written in lists none: a command starts nothing there (`binding.SKILL_SETS`)."""
    return SYSTEM.render_system(
        demo_now=date_text(demo_now),
        competences=catalogue() if toolset.name in SKILL_SETS else NONE,
        competence_active=active_text(skill),
        **toolset.prompt_slots,
    )


def tool_view(
    state: AssistantState,
    demo_now: datetime,
    budget: ContextBudget,
    *,
    writes: bool = False,
    toolset: ToolSet = V1,
    skill: Skill | None = None,
) -> tuple[list[BaseMessage], Report]:
    """The agent's view and its budget report. The stable part first, so the model server reuses its prompt
    cache: the instructions (with the skill the PO started, if any: it changes only when she starts or
    leaves one), the earlier exchanges (within the history budget); then this turn: its question followed by
    the screen and the focus, its tool calls and results (within the results budget)."""
    messages = state.get("messages", [])
    system = system_text(demo_now, toolset, skill)
    bound = toolset.bound(writes, None if skill is None else skill.tools)
    history, history_cut = earlier(messages, budget.history)
    this_turn = current(messages)
    question = str(this_turn[0].content) if this_turn else state["question"]
    turn, results_cut = fit_results(this_turn[1:], budget.results)
    screen, focus, activity = _volatile(state)
    asked = HumanMessage(
        SYSTEM.render_user(question=question, contexte=screen, focus=focus, activite=activity)
    )
    reminded = state.get("nudged") and state.get("rounds", 0) == 0  # until a tool has run this turn
    nudge = (
        [HumanMessage(NUDGES[toolset.name].render_user(lecteurs=toolset.readers(bound)))] if reminded else []
    )
    sizes = {
        "instructions": estimate_tokens(system) + sum(message_tokens(m) for m in nudge),
        "tools": toolset.tokens(writes, None if skill is None else skill.tools),
        "history": sum(message_tokens(m) for m in history),
        "question": estimate_tokens(question),
        "results": sum(message_tokens(m) for m in turn),
        "screen": estimate_tokens(screen),
        "focus": estimate_tokens(focus),
        "activity": estimate_tokens(activity),
    }
    cut = {"history": history_cut, "results": results_cut, "focus": state.get("focus_cut", 0)}
    report = measure("agent", sizes, cut=cut, budget=budget)
    return [SystemMessage(system), *history, asked, *turn, *nudge], report


def answer_view(
    state: AssistantState, demo_now: datetime, budget: ContextBudget, *, skill: Skill | None = None
) -> tuple[list[BaseMessage], Report]:
    """The answer's view and its budget report: the instructions (with the method of the skill the PO
    started, if any: how its answer is written, ADR-099), the earlier exchanges as question and answer, then
    this turn's question with every tool result it got (delimited), the screen and the focus. No tool-call
    messages: this call binds no tool."""
    messages = state.get("messages", [])
    results, results_cut = turn_data(messages, budget)
    data = "\n\n".join(str(m.content) for m in results) or NO_TOOL
    system = ANSWER.render_system(demo_now=date_text(demo_now), competence_active=active_text(skill))
    history, history_cut = earlier(messages, budget.history)
    screen, focus, activity = _volatile(state)
    user = ANSWER.render_user(
        question=state["question"], donnees=data, contexte=screen, focus=focus, activite=activity
    )
    sizes = {
        "instructions": estimate_tokens(system),
        "history": sum(message_tokens(m) for m in history),
        "question": estimate_tokens(state["question"]),
        "results": estimate_tokens(data),
        "screen": estimate_tokens(screen),
        "focus": estimate_tokens(focus),
        "activity": estimate_tokens(activity),
    }
    cut = {"history": history_cut, "results": results_cut, "focus": state.get("focus_cut", 0)}
    report = measure("answer", sizes, cut=cut, budget=budget)
    return [SystemMessage(system), *history, HumanMessage(user)], report


def prompts_sent(state: AssistantState) -> dict[str, str]:
    """The prompt files this turn's model calls sent, each with its version (`stats.prompts`, beside
    `stats.toolset`, ADR-075): a bench answer is « before » or « after » a prompt change by what its run
    says, not by a set's title. Read off the calls the turn made (its budget log), the reminder's flag and
    the intent's read (the model read it: `read_intent`, TC.36); a question code asked (`clarify`) sent
    none."""
    calls = {report["call"] for report in state.get("budget_log", [])}
    read = (state.get("intent") or {}).get("source") == "model"
    sent = [
        *([INTENT] if read else []),
        *([SYSTEM] if "agent" in calls else []),
        *([NUDGE] if state.get("nudged") else []),
        *([ANSWER] if "answer" in calls else []),
    ]
    return {prompt.name: prompt.version for prompt in sent}


def skill_sent(state: AssistantState, toolset: ToolSet) -> str | None:
    """The skill whose method this turn's agent calls carried (`stats.skill`, ADR-091: « organiser v1 »),
    beside `stats.prompts`: a skill's body is versioned like a prompt file. None outside one."""
    calls = {report["call"] for report in state.get("budget_log", [])}
    skill = active_skill(state, toolset)
    return skill.ref if skill is not None and "agent" in calls else None


def log_budget(report: Report, run_id: int) -> None:
    """Says in the API's log what the budget cut, and warns when a call nears the model's window (before the
    server would cut the prompt itself)."""
    if report["window_warning"]:
        share = round(100 * report["total"] / report["window"])
        log.warning(
            "assistant %s call (run %d): about %d tokens, %d%% of the model's %d-token window",
            report["call"],
            run_id,
            report["total"],
            share,
            report["window"],
        )
    if report["cut"]:
        log.info("assistant %s call (run %d): cut to the budget %s", report["call"], run_id, report["cut"])
