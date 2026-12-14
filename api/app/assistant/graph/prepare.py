"""The `prepare` node: everything code does before the model's first call of a turn.

- repairs a tool call a stopped or crashed turn left unanswered, and adds the PO's message;
- checks the screen's selection against the database and writes trusted notes: the page, the selection,
  where each story of the thread stands, the thread's proposals (`proposals`);
- settles a bare number (« #382 ») by code (ADR-060): the one object of that number, or the one already in
  the conversation or on screen; when it still names several objects, the turn goes to `clarify`;
- starts the skill a command of the PO's message names (`/organiser`, ADR-091), and tells the chip on the
  stream (`skill` event, no line, ADR-127 (1)); ends « Rédiger les stories » when its story was sent,
  set aside or deleted on its card since her last message (`story_turn.watch`, rev 2 layer 4b), unless the
  message names an object the skill acts on (« story REQ-295 »: René logic 2);
- hands a step of the guided analysis to `guide` (`/analyser`, a guided button, or inside « Analyser les
  retours » a typed « oui » / « non », « Passer », « Arrêter », « Reprendre », TC.37) before anything else is
  read; on a free question inside that skill, notes where the session stands;
- resolves what the PO's words point at (the focus, ADR-061) and prefetches it (`prefetch`), with the
  screen's object when it is about what she named (`on_screen_about`, never the subject);
- reads her short « oui » as the story René offered on the turn before (`offered_draft`, owner rule C);
- notes what her words ask that a small model misroutes: a what-if, a computation, René's own docs
  (`hints`, ADR-099); asks back, by code, when « l'autre » names no single object, or when a pointing
  word (« celle-ci ») names nothing: no key, no selection, no subject (T9.8);
- decides what a write may name this turn (`writable`), and what the answer may cite (`seen`);
- tells the model what happened since the PO's last message (`memory.activity.catch_up`, ADR-064);
- reads again the focus cards of objects changed since then (a card of this thread decided, any change
  applied or undone on them: `fresh_cards`, René logic 1), so the focus block and the labels beside the keys
  never show a title the PO just changed; and records which cards the PO decided since (`decided_since`).

What the PO wants is read next, by `read_intent` (TC.36), from what this node settled: her message, her
screen and the objects she named or pointed at (`named`).
"""

from collections.abc import Collection, Mapping, Sequence
from datetime import datetime
from typing import Any, cast

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage

from app.assistant.answers.answer import wire
from app.assistant.cleanup.moves import SKILL as CLEANUP_SKILL
from app.assistant.graph.binding import SKILL_SETS, UNSURE, active_skill, bound_tools
from app.assistant.graph.events import tell_skill
from app.assistant.graph.guide import guided_step, skill_context
from app.assistant.graph.hints import turn_hints
from app.assistant.graph.prefetch import fresh_cards, prefetch
from app.assistant.graph.proposals import Standing, decided_cards, proposals
from app.assistant.graph.state import (
    PAGE_LABEL,
    WRITABLE_TYPES,
    AssistantContext,
    AssistantState,
    Context,
    PageContext,
    merge_seen,
)
from app.assistant.graph.story_turn import end_watched
from app.assistant.graph.story_turn import watch as watch_stories
from app.assistant.guided.moves import SKILL as GUIDED_SKILL
from app.assistant.guided.moves import GuidedButton, Step
from app.assistant.memory.activity import Awareness, catch_up
from app.assistant.memory.focus import (
    Focus,
    FollowUp,
    Unresolved,
    focus_of,
    follow_up,
    ref_json,
    render_focus,
    start_turn,
    with_cards,
)
from app.assistant.refs import (
    MAX_PREFETCH,
    RECORD_TYPES,
    REF_TYPES,
    TYPE_LABEL,
    Named,
    ObjectRef,
    Refs,
    ask_other,
    ask_pointed,
    ask_which,
    pick,
    resolve,
    seed_keys_written,
    writes_external,
)
from app.assistant.skills.commands import command_in
from app.assistant.skills.switch import start_skill
from app.assistant.tools.ports import AssistantData, StoryCard, StoryDrafts
from app.assistant.tools.readers.objects import FETCHABLE
from app.assistant.tools.result import merge_refs
from app.assistant.tools.tool import render_result
from app.assistant.tools.writes.story import confirms
from app.core.text_checks import numbers_in

# A story's status in the screen's notes. « Laisser de côté » (ADR-127, 0038) replaced « Rejeter »: `rejected`
# stays readable for a row no migration reached, in the same words.
STORY_STATUS: dict[str, str] = {
    "draft": "brouillon",
    "approved": "validée",
    "pushed": "validée et envoyée dans Plane",
    "set_aside": "laissée de côté par la PO",
    "rejected": "laissée de côté par la PO",
}


# Objects code reads for a word of the question that are context, not the answer: a module named in passing
# (« l'API ») does not say what the wiki or the offers say of it, so its prefetch keeps the no-tool reminder.
CONTEXT_TYPES = frozenset({"module"})


def _dangling(messages: Sequence[BaseMessage]) -> list[ToolMessage]:
    """Answers for the tool calls a stopped or crashed turn left without one (the provider refuses a call
    without its answer)."""
    answered = {m.tool_call_id for m in messages if isinstance(m, ToolMessage)}
    last_ai = next((m for m in reversed(messages) if isinstance(m, AIMessage)), None)
    if last_ai is None:
        return []
    return [
        ToolMessage(
            render_result(call["name"], {"erreur": "appel interrompu, sans résultat"}),
            tool_call_id=call["id"] or "",
            name=call["name"],
            artifact={"data": {}, "refs": {}, "count": 0},
        )
        for call in last_ai.tool_calls
        if call["id"] not in answered
    ]


def _story_note(card: StoryCard) -> str:
    """Where a story of the thread stands, as a trusted note."""
    status = STORY_STATUS.get(card.status, card.status)
    if card.waiting:
        status = "brouillon en attente de la validation de la PO"
    story, request = ObjectRef("story", card.story_id), ObjectRef("request", card.request_id)
    return f"story {story} (demande {request}) : {status}"


async def settle(
    data: AssistantData, named: Sequence[Named], contexts: Sequence[Mapping[str, Collection[int]]]
) -> tuple[list[ObjectRef], list[list[ObjectRef]], list[str]]:
    """The bare-number rule (ADR-060) on what the PO named: a `BareNumber` is looked up in each of René's row
    types, then `pick`ed against the objects already in the conversation or on screen: each of `contexts` in
    turn, the narrowest first (the focus, ADR-061, then everything the thread showed), until one settles it.
    Returns the objects to read, the numbers that still name several objects (each with its candidates: code
    asks), and a note for a number that names nothing."""
    objects: list[ObjectRef] = []
    ambiguous: list[list[ObjectRef]] = []
    notes: list[str] = []
    for item in named:
        if isinstance(item, ObjectRef):
            objects.append(item)
            continue
        matches = [t for t in RECORD_TYPES if await data.exists(t, item.number)]
        picked: list[ObjectRef] = []
        for context in contexts:
            picked = pick(item.number, matches, context)
            if len(picked) <= 1:
                break
        if len(picked) == 1:
            objects.append(picked[0])
        elif picked:
            ambiguous.append(picked)
        else:
            notes.append(
                f"le numéro {item.number} n'est ni un retour, ni une demande, ni un thème, ni une story"
            )
    return list(dict.fromkeys(objects)), ambiguous, notes


def _asked(ambiguous: Sequence[Sequence[ObjectRef]]) -> dict[str, Any]:
    """The question code asks instead of guessing, and its candidates as the chat's refs."""
    return {"text": ask_which(ambiguous), "refs": [wire(r).model_dump() for g in ambiguous for r in g]}


def _asked_other(candidates: Sequence[ObjectRef]) -> dict[str, Any]:
    """The question code asks when « l'autre » names no single object (ADR-099), its candidates as refs."""
    return {"text": ask_other(candidates), "refs": [wire(r).model_dump() for r in candidates]}


def _asked_pointed(word: Unresolved) -> dict[str, Any]:
    """The question code asks when a pointing word names nothing the conversation holds (T9.8), its
    candidates as refs."""
    text = ask_pointed(word.types, owner=word.owner, candidates=word.candidates)
    return {"text": text, "refs": [wire(r).model_dump() for r in word.candidates]}


def _asked_back(
    ambiguous: Sequence[Sequence[ObjectRef]], follow: FollowUp, page: PageContext | None
) -> dict[str, Any] | None:
    """The question code asks instead of the model, if any: a bare number naming several objects, then
    « l'autre » naming no single one, then a pointing word naming nothing, unless she selected something
    the data no longer holds (the screen's note says so, and René answers from it)."""
    if ambiguous:
        return _asked(ambiguous)
    if follow.which_other is not None:
        return _asked_other(follow.which_other)
    if follow.which_pointed is not None and (page is None or page.selection is None):
        return _asked_pointed(follow.which_pointed)
    return None


def _aware(awareness: Awareness) -> AssistantState:
    """The turn's activity, as the state keeps it (`activity.catch_up`)."""
    return {
        "activity_mark": awareness.mark,
        "activity_from": awareness.since,
        "activity_block": awareness.block,
    }


async def _screen(data: AssistantData, page: PageContext | None) -> tuple[list[str], Refs, ObjectRef | None]:
    """The page's trusted notes and its selection, checked against the database: the notes, the selection
    as citable ids, and the selected object (None when nothing, or nothing that exists, is selected)."""
    if page is None:
        return [], {}, None
    notes = [f"page affichée : {PAGE_LABEL[page.page]}"]
    if (sel := page.selection) is None:
        return notes, {}, None
    key = ObjectRef(sel.type, sel.id)
    if not await data.exists(sel.type, sel.id):
        notes.append(f"sélection à l'écran introuvable : {TYPE_LABEL[sel.type]} {key}")
        return notes, {}, None
    notes.append(f"sélection à l'écran : {TYPE_LABEL[sel.type]} {key}")
    return notes, {sel.type: [sel.id]}, key


async def _story_notes(drafts: StoryDrafts, story_ids: Sequence[int]) -> tuple[list[str], Refs]:
    """Where each of the thread's last five stories stands, as trusted notes, and what those notes make
    citable (ADR-072): each story and its request."""
    notes: list[str] = []
    stories: Refs = {}
    for story_id in list(story_ids)[-5:]:
        if (card := await drafts.card(story_id)) is not None:
            notes.append(_story_note(card))
            stories = merge_refs(stories, {"story": [card.story_id], "request": [card.request_id]})
    return notes, stories


async def on_screen_about(
    data: AssistantData, named: Sequence[ObjectRef], selected: ObjectRef | None
) -> ObjectRef | None:
    """The object on screen when it is about one the PO named, or one she named is about it (owner rule A,
    ADR-091): its theme or one of its modules is the named object (REQ-264 on screen, « Spart AI » named),
    or the reverse (TH-12 on screen, one of its requests named). None otherwise: the screen is not read for
    a message about something else, and a named object is never read twice."""
    if selected is None or not named or selected in named:
        return None
    about_screen = await data.related(selected)
    for ref in named:
        if ref in about_screen or selected in await data.related(ref):
            return selected
    return None


def _writable(
    question: str, earlier: Mapping[str, list[int]], seen: Refs, follow: FollowUp
) -> dict[str, list[int]]:
    """What a write may name this turn, by type: a number of the PO's own message (« demande 34 »,
    « REQ-34 »), the object selected on screen, the object their words pointed at, and what the thread showed
    before this turn. What a prefetch shows never joins: it reads customer words."""
    numbers = [int(n) for n in numbers_in(question) if n == n.to_integral_value()]
    return {
        kind: list(
            dict.fromkeys(
                [
                    *earlier.get(kind, []),
                    *seen.get(kind, []),
                    *numbers,
                    *(int(r.id) for r in follow.refs if r.type == kind),
                ]
            )
        )
        for kind in WRITABLE_TYPES
    }


async def prepare(state: AssistantState, runtime: Context) -> AssistantState:
    """The `prepare` node: the turn's notes, settled numbers, focus, prefetch, writable ids and activity."""
    ctx = runtime.context
    question = state["question"]
    turn = state.get("turn", 0) + 1
    page = PageContext.model_validate(state["context"]) if state.get("context") else None
    notes, seen, selected = await _screen(ctx.tools.data, page)
    story_notes, stories = await _story_notes(ctx.tools.drafts, state.get("seen", {}).get("story", []))
    notes += story_notes
    entry = user_entry(turn, question, page, ctx.clock(), state.get("guided_button"))
    # The screen the message was sent from goes with it: the PO's history shows « depuis REQ-12 ». A card's
    # button goes with it too: the chat draws no bubble for a click (ADR-127 (1)).
    sent = {"index": turn, "text": question, "at": entry["at"], "context": entry["context"]}
    if "button" in entry:
        sent["button"] = entry["button"]
    await ctx.emit({"type": "user", **sent})
    # The stories and bugs' sheets the conversation watches, read again: one sent, set aside or deleted on its
    # card since her last message ends « Rédiger les stories » (rev 2 layer 4b), unless her message names an
    # object the skill acts on (René logic 2): the end applies once the message is read (`end_watched`).
    ended, still_open = await watch_stories(ctx, state, focus_of(state), turn)
    # A step of the guided analysis (TC.37): code runs it in `guide`, no model call, nothing else read. The PO
    # asked it: the thread is in the skill from here.
    if (step := guided_step(state, ctx.toolset)) is not None:
        current, end = await end_watched(ctx, focus_of(state), ended, (), turn)
        skill_of_step = CLEANUP_SKILL if step.flow == "cleanup" else GUIDED_SKILL  # rev 2 layer 4b
        focus, started_entries = await _start_skill(ctx, turn, current, skill_of_step)
        guided = _guided_turn(state, turn, [entry, *end, *started_entries], step, focus)
        return {**guided, **still_open.state()}
    standing = await proposals(ctx, question, turn, state.get("proposals_decided"))
    notes.extend(standing.notes)
    decided = standing.chips
    seen = merge_refs(seen, standing.refs)
    # Keys read from the data, not guessed (« BL-11 » → its sequence id, from the backlog snapshot).
    known = await ctx.tools.data.known(question)
    named = resolve(question, known, types=FETCHABLE)
    # A seed key she wrote is said by code, not left to the model (BL rules in the prompts misled Gemma).
    notes += [
        f"« {seed} », écrit par la PO, est l'ancien nom de l'élément {ref} : cite-le par {ref}"
        for seed, ref in seed_keys_written(question, known)
    ]
    # The story skill's end, unless what she named is the skill's work (« story REQ-295 »: René logic 2).
    typed = [n.type for n in named if isinstance(n, ObjectRef)]
    before, end = await end_watched(ctx, focus_of(state), ended, typed, turn)
    entry_and_end = [entry, *end]
    # A bare number is settled by code (ADR-060): against what the conversation is about first (the focus, and
    # the screen), then against everything the thread showed.
    # A command in the PO's own message starts a skill (ADR-091): code sets it, never the model (rule 11).
    # On a set the skills are not written in, it starts nothing (`SKILL_SETS`).
    started = command_in(question) if ctx.toolset.name in SKILL_SETS else None
    told: list[dict[str, Any]] = []
    if started is not None:
        before, told = await _start_skill(ctx, turn, before, started.name)
        notes.append(f"la PO a lancé la compétence « {started.title} » ({started.command})")
    # Inside « Analyser les retours », a free question: René answers, the session waits; he is told where it
    # stands, and what it shows is citable (TC.37).
    skill = active_skill({"focus": before.to_state()}, ctx.toolset)
    skill_notes, skill_refs = await skill_context(ctx.guided, skill, ctx.cleanup)
    notes += skill_notes
    seen = merge_refs(seen, skill_refs)
    # Her short « oui » asks for the story René offered on the turn before, for that request only (owner rule
    # C); a « oui » that decided a waiting proposal answered the proposal.
    offered = state.get("offered_draft")
    confirmed = offered if offered is not None and not decided and confirms(question) else None
    another = confirmed is not None and state.get("offered_another", False)
    if confirmed is not None:
        what = "une autre story" if another else "le brouillon de story"
        notes.append(f"la PO a confirmé {what} proposé pour {ObjectRef('request', confirmed)}")
    # What her own words ask that a small model misroutes (ADR-099): a what-if, a computation, René's docs.
    bound = bound_tools(ctx.toolset, ctx.writes, skill, UNSURE)  # not read yet: every tool
    notes += turn_hints(question, bound, ctx.toolset.prompt_slots.get("recherche_docs", "search_docs"))
    on_screen = cast(dict[str, list[int]], seen)
    in_focus_before: dict[str, list[int]] = {
        t: [int(r.id) for r in before.refs() if r.type == t] for t in RECORD_TYPES
    }
    about = merge_seen(on_screen, in_focus_before)
    shown = merge_seen(state.get("seen"), on_screen)
    objects, ambiguous, unknown = await settle(ctx.tools.data, named, (about, shown))
    notes += unknown
    # The focus (ADR-061): what the PO's words point at (« celle-ci », « ce rang », « ses comptes »,
    # « l'autre »), resolved by code (a key in the message, the object on screen, the subject), is read like
    # what they named; only what they named becomes the subject.
    follow = follow_up(question, before, selected, objects)
    asked = _asked_back(ambiguous, follow, page)
    if asked is not None:  # code asks which: nothing is read, no model is called, the focus and the mark stay
        block, cut = render_focus(before, FollowUp(), limit=ctx.budget.focus)
        return {
            **_turn_start(state, turn, notes, seen, asked),
            "messages": [*_dangling(state.get("messages", [])), HumanMessage(question)],
            "entries": [*entry_and_end, *told, *decided],
            **still_open.state(),
            **_decisions(standing),
            "focus": before.to_state(),  # a skill her command started holds for the next message
            "focus_block": block,
            "focus_cut": cut,
            "named": [],
            "writable": {},
        }
    pointed = list(dict.fromkeys([*objects, *follow.refs]))[:MAX_PREFETCH]
    # The screen's object about what she named (or the reverse) is read too, never made the subject (owner
    # rule A): « que se passe-t-il avec Spart AI ? » with REQ-264, a Spart AI bug, on screen.
    beside = await on_screen_about(ctx.tools.data, pointed, selected)
    if beside is not None:
        notes.append(
            f"l'objet à l'écran {beside} concerne ce que la PO a nommé : le code l'a lu aussi, mais le sujet "
            "reste ce qu'elle a nommé"
        )
    read = list(dict.fromkeys([*pointed, *([beside] if beside else [])]))[:MAX_PREFETCH]
    focus = start_turn(before, named=objects)
    awareness = await catch_up(
        ctx.tools.activity, state.get("activity_mark"), ctx.tools.thread_id, new_thread=turn == 1
    )
    # What changed since her last message is read again (René logic 1): the cards the prefetch reads anyway
    # come from it, the others by code alone, no chip.
    refreshed = await fresh_cards(
        ctx, [r for r in changed_in_focus(before, awareness, standing) if r not in read]
    )
    fetched, chips, found, cards = await prefetch(ctx, read, turn, seed_keys=writes_external(question))
    focus = with_cards(focus, [*refreshed, *cards])
    focus_block, focus_cut = render_focus(focus, follow, limit=ctx.budget.focus)
    writable = _writable(question, state.get("seen", {}), seen, follow)
    in_focus: Refs = {t: [int(r.id) for r in focus.refs() if r.type == t] for t in REF_TYPES}
    return {
        **_turn_start(state, turn, notes, seen, None),
        **_aware(awareness),
        "messages": [*_dangling(state.get("messages", [])), HumanMessage(question), *fetched],
        "entries": [*entry_and_end, *told, *decided, *chips],
        **still_open.state(),
        **_decisions(standing),
        "undone_since": sorted(awareness.undone),  # a decided card's change undone since: its line says so
        # what the focus holds is citable: a tool showed it, or the PO put it there (checked by the API); so
        # is what code wrote in the other blocks: the activity lines (a run's key too) and the screen's
        # stories with their requests (ADR-072). A section: only once a tool of the turn renders it.
        "seen": cast(dict[str, list[int]], merge_refs(seen, stories, found, in_focus, awareness.refs)),
        "focus": focus.to_state(),
        "named": [ref_json(r) for r in pointed],  # the screen's object read beside is not hers (rule A)
        "confirmed_draft": confirmed,
        "confirmed_another": another,
        "focus_block": focus_block,
        "focus_cut": focus_cut,
        "writable": writable,  # what a prefetch shows never joins: customer words read
        "customer_read": bool(fetched) and ctx.toolset.read_tool.customer_text,
        # what the PO named answers from the data read; a module read for a word of hers does not (above)
        "prefetched": bool(fetched) and any(r.type not in CONTEXT_TYPES for r in pointed),
    }


def changed_in_focus(focus: Focus, awareness: Awareness, standing: Standing) -> list[ObjectRef]:
    """The focus's objects changed since the PO's last message: touched by a change applied or undone (any
    conversation, any page), or the target of a card the PO decided since. Pure."""
    decided = {ObjectRef(p.target.type, p.target.id) for p in standing.decided if p.target.type != "need"}
    return [r for r in focus.refs() if r in awareness.changed or r in decided]


def _decisions(standing: Standing) -> AssistantState:
    """The proposals' record a turn keeps (`state.proposals_decided`, `decided_since`)."""
    return {
        "proposals_decided": list(standing.known),
        "decided_since": [p.id for p in standing.decided],
        "decided_cards": decided_cards(standing.decided),
    }


async def _start_skill(
    ctx: AssistantContext, turn: int, focus: Focus, name: str
) -> tuple[Focus, list[dict[str, Any]]]:
    """The PO starts a skill in their message (`switch.start_skill`): the focus in it, and, when it changed,
    the thread's entry once the change is said on the stream."""
    started, change = start_skill(focus, name)
    return started, [] if change is None else [await tell_skill(ctx, turn, change)]


def user_entry(
    turn: int,
    question: str,
    page: PageContext | None,
    at: datetime,
    button: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """The PO's message as the thread keeps it, with the screen it was sent from. `button`: the card's button
    the message is (a guided step's, TC.37), kept as data: the thread's record says what the PO decided, and
    the chat draws no bubble for it (ADR-127 (1): the card compacts and René's line answers the click)."""
    return {
        "kind": "user",
        "turn": turn,
        "text": question,
        "context": None if page is None else page.model_dump(mode="json"),
        "at": at.isoformat(timespec="seconds"),
        **({"button": clicked(button)} if button else {}),
    }


def clicked(button: Mapping[str, Any]) -> dict[str, Any]:
    """A card's button as the thread records it: what the PO pressed and on what, its defaults left out."""
    return GuidedButton.model_validate(button).model_dump(mode="json", exclude_defaults=True)


def _guided_turn(
    state: AssistantState, turn: int, entries: list[dict[str, Any]], step: Step, focus: Focus
) -> AssistantState:
    """A turn that is a step of the guided analysis: the PO's message kept (`entries`: it, and the skill's
    start if the step started it), the thread in the skill (`focus`: the command and a button put it there),
    and the step for `guide`. Nothing is read, no model is called."""
    return {
        **_turn_start(state, turn, [], {}, None),
        "messages": [*_dangling(state.get("messages", [])), HumanMessage(state["question"])],
        "entries": entries,
        "focus": focus.to_state(),
        "named": [],
        "writable": {},
        "guided": step.model_dump(mode="json"),
    }


def _turn_start(
    state: AssistantState, turn: int, notes: list[str], seen: Refs, asked: dict[str, Any] | None
) -> AssistantState:
    """What every turn starts with: its notes, its counters at zero, the question code asks (if any)."""
    return {
        "turn": turn,
        "seen": cast(dict[str, list[int]], seen),
        "notes": notes,
        "budget_log": [],
        "rounds": 0,  # a prefetch is code's: it takes none of the model's rounds
        "tool_turns": 0,
        "invalid": 0,
        "recovered": 0,
        "drafted": False,
        "proposed": False,
        "offered_draft": None,  # René's offer lives one message: read above, then forgotten
        "offered_another": False,
        "confirmed_draft": None,
        "confirmed_another": False,
        "customer_read": False,
        "nudged": False,
        "steered": None,
        "bound": None,  # set by the agent node, when the turn reaches it
        "intent": None,  # read by `read_intent` (TC.36), when the turn reaches it
        "refused_calls": [],
        "prefetched": False,
        "spent": [],
        "pending": None,
        "clarify": asked,
        "guided": None,
        "decided_since": [],  # `_decisions` sets them on a turn that read the proposals
        "decided_cards": [],
        "noted": None,
    }
