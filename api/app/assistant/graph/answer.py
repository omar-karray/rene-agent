"""The `answer` node: the PO's answer, streamed, checked by code, with the turn's token usage.

The answer is a structured call (`Answer`, json_schema, `LLMRouter.stream_structured`): tokens are the growing
`reponse`, sent as monotonic prefixes only. `AnswerCheck` refuses it with French reasons for one retry (a
`reset` event), then code asks a short question built from the turn's objects (ADR-091), the tools' lines
folded under it; when the last attempt announced a change or a story the turn's tools did not make, code
says so instead (« Je n'ai encore rien changé : … », rev 2 rule 3, `answers/promises.py`), and records the
story it offers. Links to objects the turn never read are removed before each check, their words kept.
Every model call of the turn keeps the tokens its provider reported; after the model's answer, `usage` sums
them (null when any call reported none). A fallback is code's: no `usage`.

**A turn whose tools made a card** (René logic 1, the owner's picks of 2026-12-12): code writes its sentence
first (`proposals.proposed_line`: « Je vous propose de renommer le thème TH-124 « … » en « … ». »), sent
live as a `line` event before the model streams and kept as the answer's `proposed_line`; the model only
says why, after it (`LINE_NOTE`). Its text may not deny the card nor offer it again (`AnswerCheck.carded`);
refused twice, or refused for any other reason, it is dropped and the PO reads code's sentence alone, never a
question: the card is the confirmation.

**An acknowledgment** (`read_intent` routes here with `noted`): « ok », « merci » right after a card of this
conversation was decided gets code's one line from the change log (`proposals.noted_line`), no model call.
"""

from collections.abc import Mapping, Sequence
from contextlib import aclosing

from langchain_core.messages import BaseMessage

from app.assistant.answers.answer import Answer, wire
from app.assistant.answers.check import AnswerCheck
from app.assistant.answers.evidence import allowed_figures, citable, key_labels, section_names
from app.assistant.answers.fallback import (
    clarifying_question,
    fallback_details,
    figures_read,
    nothing_changed,
    turn_objects,
)
from app.assistant.answers.promises import changes_made
from app.assistant.graph.binding import active_skill
from app.assistant.graph.events import say, status
from app.assistant.graph.hints import asks_to_compute
from app.assistant.graph.proposals import DECIDE_TOOL, MAX_PROPOSAL_NOTES, noted_line, proposed_line
from app.assistant.graph.state import AssistantContext, AssistantState, Context
from app.assistant.graph.story_turn import code_answer
from app.assistant.refs import ObjectRef
from app.assistant.views import Report, answer_view, log_budget
from app.changes.service import ProposalView
from app.core.llm import Final, LLMOutputError, Partial, Retry, Structured, Tokens, total_tokens
from app.domain.keys import linked_names

# Told to the answer call when code wrote the proposal's sentence first (`proposed_line`).
LINE_NOTE = (
    "le code a écrit lui-même, avant ta réponse, la phrase de la proposition : « {line} » ; sa carte est "
    "juste sous ta réponse et attend la décision de la PO. Ne répète pas cette phrase et ne dis jamais que "
    "rien n'a changé ni ne demande si elle veut que tu le proposes : dis seulement pourquoi, en une ou deux "
    "phrases, d'après les données"
)


def turn_usage(spent: Sequence[Tokens | None], window: int | None = None) -> dict[str, int | None]:
    """The turn's token usage, from what each of its model calls reported: sums and a maximum, by code;
    `window`: the context window the turn's calls were fitted in (the model's, the settings' or the default,
    ADR-061; null: none resolved)."""
    total = total_tokens(spent)
    known = None if total is None else [t["input_tokens"] for t in spent if t is not None]
    return {
        "input_tokens": None if total is None else total["input_tokens"],
        "output_tokens": None if total is None else total["output_tokens"],
        "calls": len(spent),
        "context_tokens": max(known) if known else None,  # the largest prompt: how full the context got
        "context_window": window,  # the window the calls were fitted in: no provider tells it cheaply
    }


async def _streamed(
    ctx: AssistantContext,
    view: Sequence[BaseMessage],
    checker: AnswerCheck,
    spent: list[Tokens | None],
    refused: list[str],
) -> tuple[Structured[Answer] | None, str]:
    """Streams the structured answer to the PO as monotonic prefixes of `reponse`, resets the PO's view when
    the check refuses the first attempt, appends each attempt's tokens to `spent` and each refused attempt's
    reasons to `refused` (the schema's or the check's, as the retry fed them back). Returns the checked result
    (None when both attempts were refused) and the text the PO last saw."""
    sent = ""
    result: Structured[Answer] | None = None
    stream = ctx.router.stream_structured(Answer, view, check=checker)
    try:
        async with aclosing(stream) as events:
            async for event in events:
                if isinstance(event, Partial):
                    text = event.data.get("reponse")
                    if isinstance(text, str) and len(text) > len(sent) and text.startswith(sent):
                        await ctx.emit({"type": "token", "text": text[len(sent) :]})
                        sent = text
                elif isinstance(event, Retry):
                    refused.append(event.error)
                    sent = ""
                    checker.last = True  # the stream resumes into the last attempt only after this event
                    spent.append(event.tokens)
                    await ctx.emit({"type": "reset", "reason": "check"})
                    await ctx.emit({"type": "status", "phase": "checking"})
                elif isinstance(event, Final):
                    result = event.result
                    spent.append(result.tokens)
    except LLMOutputError as e:  # the last attempt refused too: its reasons end the message
        refused.append(str(e))
        result = None
    return result, sent


async def _bugs(ctx: AssistantContext, state: AssistantState) -> frozenset[int]:
    """Which of the turn's requests are bugs: the fallback's question says « le bug REQ-264 »."""
    requests = [r.id for r in turn_objects(state) if r.type == "request" and isinstance(r.id, int)]
    return frozenset([i for i in requests if await ctx.tools.data.request_kind(i) == "bug"])


async def _fallback(
    ctx: AssistantContext, state: AssistantState, checker: AnswerCheck, seen: Mapping[str, Sequence[int]]
) -> tuple[Answer, int | None]:
    """Code's answer when both attempts were refused, and the request a story was offered for (None: no
    offer): what is true when the last one announced what no tool made (rev 2, `nothing_changed`); the
    figures read when the PO asked René to compute and the refusal was a figure no data gave (ADR-099); else
    the short question of owner rule B."""
    refused = checker.refused
    if refused is not None and refused.unbacked:
        return nothing_changed(state, refused.unbacked, seen)
    computed = refused is not None and bool(refused.invented) and asks_to_compute(state["question"])
    if computed and (read := figures_read(state, seen)) is not None:
        return read, None
    return clarifying_question(state, await _bugs(ctx, state), seen), None


async def _proposals(ctx: AssistantContext, ids: Sequence[int]) -> list[ProposalView]:
    """The thread's proposals of these ids, in their order (none without the proposals port)."""
    port, thread = ctx.tools.changes, ctx.tools.thread_id
    if not ids or port is None or thread is None:
        return []
    by_id = {p.id: p for p in await port.in_thread(thread, MAX_PROPOSAL_NOTES)}
    return [by_id[i] for i in ids if i in by_id]


def carded_ids(state: AssistantState) -> list[int]:
    """The proposals this turn's tools made (their chips' `proposal_id`; a refused call made none), in call
    order; never a card the PO decided by a typed « oui » (`decide_proposal`)."""
    turn = state.get("turn")
    return [
        int(e["proposal_id"])
        for e in state.get("entries", [])
        if e.get("kind") == "tool"
        and e.get("turn") == turn
        and e.get("proposal_id") is not None
        and e.get("error") is None
        and e.get("name") != DECIDE_TOOL
    ]


def _targets(views: Sequence[ProposalView]) -> list[dict[str, int | str]]:
    """The cards' targets as an answer's refs (a need is no citable type)."""
    refs = [ObjectRef(v.target.type, v.target.id) for v in views if v.target.type != "need"]
    return [wire(r).model_dump() for r in dict.fromkeys(refs)]


def _code_said(text: str, refs: list[dict[str, int | str]], **more: object) -> dict[str, object]:
    """An answer code wrote: its text and refs, no model."""
    return {
        "text": text,
        "refs": refs,
        "provider": None,
        "model": None,
        "seconds": None,
        "fallback": False,
        **more,
    }


async def noted_answer(ctx: AssistantContext, state: AssistantState) -> dict[str, object] | None:
    """Code's confirmation of the cards decided since the PO's last message, when `read_intent` read an
    acknowledgment (`noted`); None for any other turn, or when none of those cards can be read."""
    views = await _proposals(ctx, state.get("noted") or [])
    if not views:
        return None
    return _code_said(noted_line(views, state.get("undone_since", [])), _targets(views), noted=True)


async def answer(state: AssistantState, runtime: Context) -> AssistantState:
    """The `answer` node: the checked answer (or code's fallback), sent to the PO with the turn's usage."""
    ctx = runtime.context
    if (drafted := code_answer(state)) is not None:  # code's own draft: code's line, no model (rev 2 L5.1)
        return await say(ctx, state["turn"], drafted, None)
    if (noted := await noted_answer(ctx, state)) is not None:  # « ok » after a decided card: code's line
        return await say(ctx, state["turn"], noted, None)
    carded = await _proposals(ctx, carded_ids(state))
    line = proposed_line(carded) if carded else None
    told = {**state, "notes": [*state.get("notes", []), LINE_NOTE.format(line=line)]} if line else state
    seen = citable(state)
    sections = section_names(state)
    built = answer_view(
        told, ctx.demo_now, ctx.budget, skill=active_skill(state, ctx.toolset), po_name=ctx.po_name
    )
    view, report = built.messages, built.report
    allowed = allowed_figures(told, ctx.demo_now, built.fitted)
    if line is not None:  # code's sentence first, live: the model's why streams under it
        await ctx.emit({"type": "line", "text": line})
    await status(ctx, "answering")
    spent = list(state.get("spent", []))
    log_budget(report, ctx.run_id)
    # A drafted story's card is the story: the answer only introduces it. What it announces, the turn's
    # tools made (rev 2 rule 3).
    made = changes_made(state)
    checker = AnswerCheck(
        seen, allowed, sections, story_shown=state.get("drafted", False), made=made, carded=line is not None
    )
    refused: list[str] = []
    result, sent = await _streamed(ctx, view, checker, spent, refused)
    if result is None and sent:
        await ctx.emit({"type": "reset", "reason": "fallback"})
    if line is not None:
        return await _say_carded(ctx, state, line, carded, result, spent, refused, report)
    offered: int | None = None  # a story code's own line offers (`nothing_changed`): their « oui » drafts it
    if result is not None:
        final = result.value
    else:
        final, offered = await _fallback(ctx, state, checker, seen)
    # « Nom(ACC-05) » made the link it means, by code, once the check passed (a fallback is code's own text)
    if result is not None:
        final = final.model_copy(update={"reponse": linked_names(final.reponse, key_labels(state))})
    shown = {
        "text": final.reponse,
        "refs": [r.model_dump() for r in final.cited()],
        "provider": None if result is None else result.provider,
        "model": None if result is None else result.model,
        "seconds": None if result is None else round(result.seconds, 2),
        "fallback": result is None,
        # the section links code renamed on the last attempt (`AnswerCheck`), in the run row's stats too
        **({"reworded": checker.reworded} if result is not None and checker.reworded else {}),
        # the links to refs the turn never read, removed by code before the check (owner rule B): provenance
        **({"dropped_links": checker.dropped} if result is not None and checker.dropped else {}),
        # why each attempt was refused: why a fallback fell back, or what a passed retry fixed (run stats)
        **({"refused": refused} if refused else {}),
        # a fallback is a question; what the tools returned stays folded under it
        **(fallback_details(state) if result is None else {}),
    }
    # A fallback is code's: no model answer to count.
    window = None if ctx.budget.fit is None else ctx.budget.fit.size
    usage = None if result is None else turn_usage(spent, window)
    said = await say(ctx, state["turn"], shown, usage)
    out: AssistantState = {**said, "budget_log": [*state.get("budget_log", []), report]}
    return {**out, "offered_draft": offered} if offered is not None else out


async def _say_carded(
    ctx: AssistantContext,
    state: AssistantState,
    line: str,
    carded: Sequence[ProposalView],
    result: Structured[Answer] | None,
    spent: Sequence[Tokens | None],
    refused: list[str],
    report: Report,
) -> AssistantState:
    """The answer of a turn whose tools made cards: code's sentence, then the model's why when its check
    passed; code's sentence alone otherwise (never a question: the card is the confirmation)."""
    targets = _targets(carded)
    stats = {"refused": refused} if refused else {}
    if result is None:  # the model's text was refused: it is dropped, the sentence stands alone
        shown = _code_said(line, targets, proposed_line=line, **stats)
        said = await say(ctx, state["turn"], shown, None)
        return {**said, "budget_log": [*state.get("budget_log", []), report]}
    why = linked_names(result.value.reponse, key_labels(state))
    refs = list(
        {
            (r["type"], r["id"]): r for r in [*targets, *(r.model_dump() for r in result.value.cited())]
        }.values()
    )
    shown = {
        "text": f"{line}\n\n{why}",
        "refs": refs,
        "provider": result.provider,
        "model": result.model,
        "seconds": round(result.seconds, 2),
        "fallback": False,
        "proposed_line": line,  # code's, first; the chat draws it apart from the model's why
        **stats,
    }
    window = None if ctx.budget.fit is None else ctx.budget.fit.size
    said = await say(ctx, state["turn"], shown, turn_usage(spent, window))
    return {**said, "budget_log": [*state.get("budget_log", []), report]}
