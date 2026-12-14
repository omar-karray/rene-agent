"""Builds what each model call of a turn receives, and each call's budget report (ADR-061).

`tool_view` builds the agent's messages: the instructions and the earlier exchanges first, so the model
server reuses its prompt cache, then this turn's question with the screen, the focus and the activity, its
tool calls and results, and the no-tool reminder when it applies. `answer_view` builds the answer call's
messages: the same history, then the question with every tool result of the turn, delimited (rule 11). The
prompts are the files of `app/prompts/` (rule 6).

Each view is fitted in its call's room before it is sent (`memory/fit.py`): the older exchanges become code's
one line, this turn's results are abridged, and a call that does not fit even so raises `ContextOverflow`;
its report says what was cut and kept, and the window it was fitted in (`budget.measure`).
"""

import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage

from app.assistant.graph.binding import SKILL_SETS, active_skill
from app.assistant.graph.state import AssistantState
from app.assistant.intent import PROMPT as INTENT
from app.assistant.memory.budget import ContextBudget, check_room, estimate_tokens, measure
from app.assistant.memory.fit import Fitted, fit_call, with_line
from app.assistant.memory.focus import EMPTY
from app.assistant.memory.history import current, message_tokens
from app.assistant.skills.model import Skill
from app.assistant.skills.registry import NONE, active_text, catalogue
from app.assistant.tools.sets.toolset import ToolSet, tool_tokens
from app.assistant.tools.sets.v2 import V2
from app.assistant.tools.tool import Tool
from app.core.prompts import load_prompt

log = logging.getLogger(__name__)


SYSTEM = load_prompt("assistant_system")
ANSWER = load_prompt("assistant_answer")
# The no-tool reminder: one file, the bound tools' readers written in by code (`ToolSet.readers`, ADR-075).
NUDGE = load_prompt("assistant_nudge")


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


def po_name_text(po_name: str | None) -> str:
    """The sentence that names the signed-in PO (owner report R13), after the instructions' first lines; empty
    without a name. The caller passes a name only on a self-hosted model (`AssistantContext.po_name`, rule
    12)."""
    return f" La PO connectée s'appelle {po_name}." if po_name else ""


def system_text(
    demo_now: datetime, toolset: ToolSet, skill: Skill | None = None, *, po_name: str | None = None
) -> str:
    """The agent's instructions: the bound set's tool names (`prompt_slots`), the skills the PO may start
    (titles and descriptions only: progressive disclosure, ADR-091) and the method of the one she started.
    A set the skills are not written in lists none: a command starts nothing there (`binding.SKILL_SETS`).
    `po_name`: the signed-in PO's display name, said only when given (`po_name_text`)."""
    return SYSTEM.render_system(
        demo_now=date_text(demo_now),
        nom_po=po_name_text(po_name),
        competences=catalogue() if toolset.name in SKILL_SETS else NONE,
        competence_active=active_text(skill),
        **toolset.prompt_slots,
    )


def tool_view(
    state: AssistantState,
    demo_now: datetime,
    budget: ContextBudget,
    *,
    bound: Mapping[str, Tool],
    toolset: ToolSet = V2,
    skill: Skill | None = None,
    po_name: str | None = None,
) -> tuple[list[BaseMessage], Report]:
    """The agent's view and its budget report. The stable part first, so the model server reuses its prompt
    cache: the instructions (with the skill the PO started, if any: it changes only when she starts or
    leaves one), the earlier exchanges (within the history budget); then this turn: its question followed by
    the screen and the focus, its tool calls and results (within the results budget). `bound`: the tools the
    call binds (`binding.bound_tools`), what the budget's `tools` block weighs and the reminder lists.
    `po_name`: the signed-in PO's display name, in the instructions (`system_text`)."""
    messages = state.get("messages", [])
    system = system_text(demo_now, toolset, skill, po_name=po_name)
    this_turn = current(messages)
    question = str(this_turn[0].content) if this_turn else state["question"]
    screen, focus, activity = _volatile(state)
    asked = HumanMessage(
        SYSTEM.render_user(question=question, contexte=screen, focus=focus, activite=activity)
    )
    reminded = state.get("nudged") and state.get("rounds", 0) == 0  # until a tool has run this turn
    nudge = [HumanMessage(NUDGE.render_user(lecteurs=toolset.readers(bound)))] if reminded else []
    fixed = {
        "instructions": estimate_tokens(system) + sum(message_tokens(m) for m in nudge),
        "tools": tool_tokens(bound),
        **_asked_sizes(message_tokens(asked), screen, focus, activity),
    }
    fitted = fit_call(messages, sum(fixed.values()), budget)
    sizes = {**fixed, "history": fitted.history.tokens, "results": fitted.results.tokens}
    report = _report("agent", sizes, fixed, fitted, state, budget)
    view = [SystemMessage(system), *fitted.history.messages, asked, *fitted.results.messages, *nudge]
    return with_line(fitted.history.line, view), report


@dataclass(frozen=True)
class AnswerView:
    """The answer call's messages, its budget report, and what it sends of the conversation (`fitted`): the
    answer's checks read the figures of what was sent, not of the whole transcript."""

    messages: list[BaseMessage]
    report: Report
    fitted: Fitted


def answer_view(
    state: AssistantState,
    demo_now: datetime,
    budget: ContextBudget,
    *,
    skill: Skill | None = None,
    po_name: str | None = None,
) -> AnswerView:
    """The answer's view and its budget report: the instructions (with the method of the skill the PO
    started, if any: how its answer is written, ADR-099), the earlier exchanges as question and answer, then
    this turn's question with every tool result it got (delimited), the screen and the focus. No tool-call
    messages: this call binds no tool. `po_name`: the signed-in PO's display name (`po_name_text`)."""
    messages = state.get("messages", [])
    system = ANSWER.render_system(
        demo_now=date_text(demo_now), nom_po=po_name_text(po_name), competence_active=active_text(skill)
    )
    screen, focus, activity = _volatile(state)

    def user(data: str) -> str:
        return ANSWER.render_user(
            question=state["question"], donnees=data, contexte=screen, focus=focus, activite=activity
        )

    fixed = {
        "instructions": estimate_tokens(system),
        **_asked_sizes(estimate_tokens(user("")), screen, focus, activity),
    }
    fitted = fit_call(messages, sum(fixed.values()), budget, results_only=True)
    data = "\n\n".join(str(m.content) for m in fitted.results.tool_results) or NO_TOOL
    sizes = {**fixed, "history": fitted.history.tokens, "results": estimate_tokens(data)}
    report = _report("answer", sizes, fixed, fitted, state, budget)
    view = [SystemMessage(system), *fitted.history.messages, HumanMessage(user(data))]
    return AnswerView(with_line(fitted.history.line, view), report, fitted)


def intent_report(messages: Sequence[BaseMessage], budget: ContextBudget) -> Report:
    """The intent reader's call (`read_intent`, TC.36) as the budget sees it: its instructions and the PO's
    message with code's lines; nothing to cut (no history, no tool result). Raises `ContextOverflow` when it
    does not fit even so."""
    system = sum(message_tokens(m) for m in messages if isinstance(m, SystemMessage))
    question = sum(message_tokens(m) for m in messages if not isinstance(m, SystemMessage))
    sizes = {"instructions": system, "question": question}
    report = measure("read_intent", sizes, cut={}, budget=budget)
    check_room("read_intent", report["total"], report["total"], budget)
    return report


def _asked_sizes(message: int, screen: str, focus: str, activity: str) -> dict[str, int]:
    """The PO's message as one call renders it, by block: the screen, the focus and the activity; the
    question is the rest (her words and the template around the blocks)."""
    blocks = {
        "screen": estimate_tokens(screen),
        "focus": estimate_tokens(focus),
        "activity": estimate_tokens(activity),
    }
    return {"question": max(message - sum(blocks.values()), 0), **blocks}


def _report(
    call: str,
    sizes: dict[str, int],
    fixed: dict[str, int],
    fitted: Fitted,
    state: AssistantState,
    budget: ContextBudget,
) -> Report:
    """One call's report (`budget.measure`), checked against its room: what code cut and kept, the focus's
    cut lines with them. Raises `ContextOverflow` when the call is over its room with everything cut."""
    cut = {**fitted.cut(), "focus": state.get("focus_cut", 0)}
    report = measure(call, sizes, cut=cut, budget=budget, kept=fitted.kept())
    check_room(call, report["total"], sum(fixed.values()), budget)
    return report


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
    """Says in the API's log what the budget cut, and warns when a call fills most of its room (the model's
    window less its output and the margin, ADR-061)."""
    if report["window_warning"]:
        share = round(100 * report["total"] / max(report["room"], 1))
        log.warning(
            "assistant %s call (run %d): about %d tokens, %d%% of its %d-token room (a %d-token window)",
            report["call"],
            run_id,
            report["total"],
            share,
            report["room"],
            report["window"],
        )
    if report["cut"]:
        log.info("assistant %s call (run %d): cut to the budget %s", report["call"], run_id, report["cut"])
