"""The `read_intent` node (TC.36, ADR-106): René reads what the PO wants first, then code takes the path.

    prepare ─ read_intent ─┬─ tools ─ answer     a what-if: code runs `simulate_ranking` with the arguments
                           │                     read; René's docs: code runs his docs search with her message
                           │                     (and before any read, her « oui » to René's story offer:
                           │                     code runs `draft_story` on the offered request, L5.1)
                           ├─ guide              an analysis asked in words (« analyse FB-412 »): code opens
                           │                     the guided session, as `/analyser FB-412` does (rev 2 L6.2)
                           ├─ tools ─ agent …    a question about the ranking or the bugs' triage: code reads
                           │                     that list first (a prefetch), then the agent loop
                           ├─ answer             « ok », « merci » right after a card of this conversation was
                           │                     decided: code confirms it from the change log (`noted`)
                           └─ agent ⇄ tools …    a change to propose, a question, or a read that does not hold

A router step, not a second agent: one read (`app/assistant/intent.py`: code's rules first, else one
structured call on the turn's own provider and model), then code decides. On a code path the model chooses no
tool: its call is code's (`pending` marked `by_code`), the `tools` node runs it like any call (chip, refs,
focus) and sends the turn to `answer`, whose check holds as on every turn; a call that fails there goes back
to the agent loop. A change keeps the agent loop with a trusted note in `<contexte_ecran>` naming the write
tools bound (writes on); a question is the loop as it was, but a question the read says is `about` the ranking
or the bugs' triage gets that list read by code first (`intent.about_call`, marked `prefetch`: its id `pre-…`,
its chip `auto`, no round of the model's), then the loop: Gemma answered such questions with no tool or with
one object read (golden ranking set, 2026-12-11). Not inside a skill: the skill leads its tools. The read's
model call is fitted in its window like every call (`views.intent_report`, ADR-061).

**The reading is what the write tools go by** (rev 2 rule 1, ADR-112): code no longer reads the PO's wording
to allow a proposal or a story; whether the PO asks for a change is this read of their own words
(`intent.kind`, in the state), and what a write may name stays provenance (`writable`, rule 11). The read also
decides which tools the turn binds (`binding.SCOPE_BY_KIND`, rev 2 layer 3): a question that holds binds the
read tools only, and with writes on its model calls are told so (`QUESTION_NOTE`: a change misread as a
question gets « je peux vous le proposer », never « c'est fait » nor « je ne peux pas »). So the read also
runs inside a skill the PO started, when writes are on: a skill keeps the base proposals for a change (rev 2
rule 4). There the skill still leads: the turn always goes to the agent loop, with the skill's tools, the
read recorded with why (`fallback`).

**The read also loads a skill** (rev 2 L6.2, `skills/switch.py`): a change's read names its action
(`actions.py`, a closed list), which code keeps only when the objects the PO named or pointed at fit it
(`actions.fit_action`, else `unclear`; the kept one is what the turn records). When the read holds, the
one skill that declares that action (`Skill.loads_on`) loads for this turn and the next ones, and René says
so (« Je passe en mode Analyse. », a `skill` event, code's line). A pinned skill stays: no switch, René says
he stays, and the turn runs in it with the base proposals (L6.4). `unclear`, a question, a read that does not
hold: nothing loads. **An analysis opens itself**: once « Analyser les retours » is the turn's skill (loaded
now or already active), an `analyse` or `reanalyse` read hands the turn to `guide` with the session opened
on the feedback named (`moves.open_step`), as `/analyser FB-412` would: the route is `guided`, no model
writes the answer.

**An acknowledgment confirms by code** (René logic 1, the owner's pick 4, 2026-12-12): the read sees the
cards of this conversation the PO decided since their last message (`Asked.decided`, by key and outcome,
from `prepare`'s `decided_cards`). When it reads `acknowledge` and holds, and such a card exists, the route
is `noted`: no tool, no model, `answer` writes code's one line (`proposals.noted_line`). With no card
decided, an acknowledgment goes to the agent loop with the read tools, as a question does.

Not read, the turn goes straight to the agent loop, as before TC.36: the router off
(`AssistantContext.intent`, `ASSISTANT_INTENT`), a set it does not serve (v1: no `simulate_ranking`), or
inside a skill with writes off (nothing to propose: the skill is their intent, ADR-091). The read lands in the
state (`intent`), the live events and the run's stats.
"""

from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Any, cast

from langchain_core.messages import AIMessage

from app.assistant.actions import GUIDED_ACTIONS, fit_action
from app.assistant.cleanup.moves import SKILL as CLEANUP_SKILL
from app.assistant.cleanup.moves import open_step as cleanup_open
from app.assistant.graph.binding import active_skill, bound_scope, bound_tools, scope_of
from app.assistant.graph.events import code_call_id, status, tell_skill
from app.assistant.graph.guide import skill_context
from app.assistant.graph.hints import WHAT_IF_NOTE
from app.assistant.graph.state import PAGE_LABEL, AssistantContext, AssistantState, Context, PageContext
from app.assistant.graph.story_turn import take_offer
from app.assistant.guided.moves import SKILL as GUIDED_SKILL
from app.assistant.guided.moves import Step, open_step
from app.assistant.intent import (
    Asked,
    Reading,
    Route,
    about_call,
    code_call_args,
    intent_messages,
    intent_record,
    read_by_code,
    read_by_model,
    route_of,
)
from app.assistant.memory.focus import focus_of, ref_of
from app.assistant.refs import TYPE_LABEL, ObjectRef, Refs
from app.assistant.skills.model import Skill
from app.assistant.skills.registry import SKILLS
from app.assistant.skills.switch import SkillChange, load_skill, skill_to_load
from app.assistant.tools.sets.toolset import ToolSet
from app.assistant.tools.tool import Tool
from app.assistant.views import intent_report, log_budget

INTENT_SETS = frozenset({"v2"})  # the tool sets the router serves: its paths call v2's tools

# The write tools bound this turn are written in by code (`change_note`): the proposals grow with the tools.
# René logic 1 (thread 30b9bd48): « tu peux proposer un nom plus descriptif ? » was read as a change, yet the
# agent only read the theme and René asked « souhaitez-vous que je propose … ? »: nothing told him the words
# were his to write. The card is the confirmation: he calls the tool in this message.
CHANGE_NOTE = (
    "message de la PO : une demande de changement ; propose-le dans ce message avec l'outil qui convient "
    "({outils}), même si elle ne donne pas les mots (un titre : écris-le d'après les données de l'objet) : "
    "la carte est la confirmation, ne lui demande pas avant ; rien ne change sans sa décision"
)
CHANGE_OFF_NOTE = (
    "message de la PO : une demande de changement ; René ne propose aucun changement ici (les propositions "
    "sont désactivées) : dis-le, et que la PO le fait elle-même sur l'écran Priorisation ou Insights"
)
# A question binds no write tool (`binding.SCOPE_BY_KIND`); with writes on, René may still propose a change
# if the read was wrong: he says so, and the PO's next message (« fais-le ») is read as the change.
QUESTION_NOTE = (
    "message de la PO lu comme une question : René n'a aucun outil de proposition pour ce message ; si elle "
    "y demande pourtant un changement, ne dis ni qu'il est fait ni que tu ne peux pas : dis que tu peux le "
    "lui proposer, et qu'elle te dise de le faire"
)


def change_note(toolset: ToolSet, bound: Mapping[str, Tool]) -> str:
    """The note for a change: the write tools among the turn's `bound` ones (a proposal, a story), or, with
    none bound (writes off), that René proposes nothing here."""
    writes = [name for name in bound if name not in toolset.reads]
    return CHANGE_NOTE.format(outils=", ".join(writes)) if writes else CHANGE_OFF_NOTE


def reads_intent(ctx: AssistantContext, state: AssistantState) -> bool:
    """Whether this turn's intent is read: the router on, a set it serves, and outside a skill, or inside one
    with writes on (a skill keeps the base proposals, which go by this read)."""
    if not ctx.intent or ctx.toolset.name not in INTENT_SETS:
        return False
    return active_skill(state, ctx.toolset) is None or ctx.writes


def screen_of(page: PageContext | None) -> tuple[list[str], ObjectRef | None]:
    """Her page and her selection as code writes them for the router, and the selected object (a key, no
    title). The eval runner writes its cases' screens through it."""
    if page is None:
        return [], None
    lines = [f"page affichée : {PAGE_LABEL[page.page]}"]
    if page.selection is None:
        return lines, None
    selected = ObjectRef(page.selection.type, page.selection.id)
    return [*lines, f"sélection à l'écran : {TYPE_LABEL[selected.type]} {selected}"], selected


def _before(state: AssistantState) -> str | None:
    """Her message before this one in the thread (her own words: a follow-up « et en Should ? » reads with
    it), None on a thread's first turn."""
    turn = state.get("turn", 0)
    earlier = [e for e in state.get("entries", []) if e.get("kind") == "user" and e.get("turn", 0) < turn]
    return str(earlier[-1]["text"]) if earlier else None


def asked_of(state: AssistantState) -> tuple[Asked, list[int]]:
    """What the router reads, from the state `prepare` left, and the requests a simulation may change: those
    she designated (named, pointed at, the conversation's subject) and the one on her screen."""
    raw = state.get("context")
    screen, selected = screen_of(PageContext.model_validate(raw) if raw else None)
    named = [ref_of(r) for r in state.get("named", [])]
    subject = focus_of(state).primary
    designated = list(dict.fromkeys([*named, *([subject] if subject is not None else [])]))
    asked = Asked(state["question"], _before(state), screen, designated, state.get("decided_cards", []))
    allowed = [*asked.requests(), *([int(selected.id)] if selected and selected.type == "request" else [])]
    return asked, allowed


async def _held(ctx: AssistantContext, reading: Reading) -> tuple[Route, str | None]:
    """A simulation's requests checked against the data (the resolver's own check, `exists`): one that does
    not exist sends the turn to the agent loop, which reads and says so."""
    assert reading.simulation is not None
    for change in reading.simulation.changes:
        if not await ctx.tools.data.exists("request", change.request):
            return "agent", f"{ObjectRef('request', change.request)} does not exist"
    return "simulation", None


def proposal_note(reading: Reading, toolset: ToolSet, bound: Mapping[str, Tool], writes: bool) -> str | None:
    """What the agent loop is told of proposals: for a change, the write tools `bound` (`change_note`); for a
    read that bound none though writes are on (a question, `binding.SCOPE_BY_KIND`), that René proposes
    nothing this message unless the PO asks; else nothing."""
    if reading.kind == "change":
        return change_note(toolset, bound)
    if writes and bound_scope(toolset, bound) == "reads":
        return QUESTION_NOTE
    return None


def _notes(reading: Reading, route: Route, notes: Sequence[str], proposal: str | None) -> list[str]:
    """The trusted notes the read adds for the model calls that follow: a what-if said as one when code's
    rule had not said it; in the agent loop, what René may do about a change (`proposal_note`)."""
    added: list[str] = []
    if reading.kind == "what_if" and WHAT_IF_NOTE not in notes:
        added.append(WHAT_IF_NOTE)
    if proposal is not None and route == "agent":
        added.append(proposal)
    return [*notes, *added]


async def read_intent(state: AssistantState, runtime: Context) -> AssistantState:
    """The `read_intent` node: the PO's intent read (by code, else by the model), the skill it loads (if any),
    then the path: code's call (`tools`, then `answer`) or the agent loop; inside a skill, always the loop."""
    ctx = runtime.context
    if (drafted := await take_offer(ctx, state)) is not None:  # her « oui » to René's story offer (L5.1)
        return drafted
    if not reads_intent(ctx, state):
        return {"next": "agent"}
    asked, allowed = asked_of(state)
    reading = read_by_code(asked)
    reports: list[dict[str, Any]] = []
    if reading is None:
        # the read is a model call: fitted in its window like the others (ADR-061), reported with them
        reports.append(intent_report(intent_messages(asked), ctx.budget))
        log_budget(reports[-1], ctx.run_id)
        await status(ctx, "thinking")  # the read takes a model call: the PO sees René at work
        reading = await read_by_model(ctx.router, asked)
    named = [ref_of(r) for r in state.get("named", [])]
    reading = _kept(reading, named)
    focus, change = load_skill(focus_of(state), _to_load(reading, named), subject=_subject(named))
    skill = active_skill({"focus": focus.to_state()}, ctx.toolset)
    opened = _opened(reading, skill, named)
    # the tools this turn binds, by the read (`binding.SCOPE_BY_KIND`): code's paths call read tools only
    bound = bound_tools(
        ctx.toolset, ctx.writes, skill, scope_of(reading.kind, reading.source, reading.confidence)
    )
    route, fallback = route_of(reading, allowed, bound)
    if route == "simulation":
        route, fallback = await _held(ctx, reading)
    if route == "docs" and not asked.message.strip():
        route, fallback = "agent", "nothing to search"
    if skill is not None and route != "agent":  # the skill leads its turns: its method, its tools
        route, fallback = "agent", f"inside the skill {skill.name}"
    if opened is not None:  # an analysis asked in words: code opens the session, as its command does
        route, fallback = "guided", None
    noted = _noted(reading, state)
    if noted:  # « ok » after a decided card: code's confirmation, no tool (René logic 1)
        route, fallback = "noted", None
    intent = intent_record(reading, route, fallback)
    await ctx.emit({"type": "intent", **intent})
    proposal = proposal_note(reading, ctx.toolset, bound, ctx.writes)
    notes = _notes(reading, route, state.get("notes", []), proposal)
    if change is not None and (said := change.note()) is not None:
        notes.append(said)
    loaded, loaded_refs = ([], {}) if opened is not None else await _loaded_context(ctx, change, skill)
    out: AssistantState = {
        "intent": intent,
        "notes": [*notes, *loaded],
        **({"seen": cast(dict[str, list[int]], loaded_refs)} if loaded_refs else {}),
        # the read's tokens count in the turn's usage (a code read made no call)
        **({"spent": [*state.get("spent", []), reading.tokens]} if reading.source == "model" else {}),
        **({"budget_log": [*state.get("budget_log", []), *reports]} if reports else {}),
    }
    if change is not None:  # René's switch, or his stay in the pinned skill: said before his answer
        out |= {"focus": focus.to_state(), "entries": [await tell_skill(ctx, state["turn"], change)]}
    if opened is not None:  # `guide` runs the step and answers, by code
        return {**out, "guided": opened.model_dump(mode="json"), "next": "guide"}
    if noted:  # `answer` writes code's line from the change log
        return {**out, "noted": noted, "next": "answer"}
    if route != "agent":  # code's call: `tools` runs it, then the answer is written
        return {**out, **_code_call(*code_call_args(route, reading, state["question"]))}
    listed = about_call(reading, bound) if skill is None else None
    if listed is None:
        return {**out, "next": "agent"}
    # a question about the ranking or the bugs' triage: code reads that list first, then the agent loop
    return {**out, **_code_call(*listed, prefetch=True)}


async def _loaded_context(
    ctx: AssistantContext, change: SkillChange | None, skill: Skill | None
) -> tuple[list[str], Refs]:
    """The context of a skill code loaded this turn (`guide.skill_context`: the analysis's session), so René
    has it in this turn, as `prepare` gives it to a skill already active; nothing when no skill was loaded."""
    if change is None or change.reason != "auto" or change.pinned:
        return [], {}
    return await skill_context(ctx.guided, skill, ctx.cleanup)


def _noted(reading: Reading, state: AssistantState) -> list[int]:
    """The cards an acknowledgment confirms: those the PO decided since their last message, when the read is
    `acknowledge` and holds; none otherwise (the agent loop answers)."""
    if reading.kind != "acknowledge" or not reading.holds:
        return []
    return list(state.get("decided_since", []))


def _kept(reading: Reading, named: Sequence[ObjectRef]) -> Reading:
    """The read with its action as code keeps it (`actions.fit_action`): `unclear` when the objects the PO
    named or pointed at in the message (never the screen's object read beside it) do not fit it."""
    if reading.action is None:
        return reading
    return replace(reading, action=fit_action(reading.action, [r.type for r in named]))


def _to_load(reading: Reading, named: Sequence[ObjectRef]) -> Skill | None:
    """The skill the read loads (`switch.skill_to_load`): by its action and whether it holds, and the types
    of what the PO named or pointed at in the message."""
    return skill_to_load(reading.action, reading.holds, [r.type for r in named], SKILLS.values())


def _subject(named: Sequence[ObjectRef]) -> str | None:
    """What a skill's own entry line names (« Je passe en mode Story, pour REQ-12. »): the first object the PO
    named or pointed at in the message; None when they named none (rev 2 layer 4b)."""
    return str(named[0]) if named else None


def _opened(reading: Reading, skill: Skill | None, named: Sequence[ObjectRef]) -> Step | None:
    """The guided session's opening an analysis read asks (`analyse`, `reanalyse`) on the feedback named,
    when « Analyser les retours » is the turn's skill and the read holds; None otherwise (pinned in another
    skill: no switch, René answers in it). Rev 2 layer 4b: the backlog's guided cleanup a `cleanup` read asks
    (« fais le ménage dans le backlog »), inside « Organiser les demandes », when the PO named no object: on
    one theme or request, René tidies it with the skill's tools."""
    if not reading.holds or skill is None:
        return None
    if reading.action == "cleanup" and skill.name == CLEANUP_SKILL:
        return None if named else cleanup_open()
    if reading.action not in GUIDED_ACTIONS or skill.name != GUIDED_SKILL:
        return None
    return open_step([int(r.id) for r in named if r.type == "feedback"])


def _code_call(name: str, args: dict[str, Any], *, prefetch: bool = False) -> AssistantState:
    """Code's own call for the `tools` node (`by_code`, id `pre-…`); `prefetch`: the turn goes on to the agent
    loop after it, not to the answer."""
    call: dict[str, Any] = {"name": name, "args": args, "id": code_call_id()}
    pending = {**call, "by_code": True, **({"prefetch": True} if prefetch else {})}
    return {"messages": [AIMessage("", tool_calls=[call])], "pending": pending, "next": "tools"}
