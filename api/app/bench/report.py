"""A session's report, to read away from the screen: per question, the text sent, what the set expects
(figures, cites, tools), what the PO expects and observed, then every attempt (the answer, its refs and tools,
its time and tokens, the PO's grade and comment) with its run's model calls while they exist. Pure: the route
reads, this writes.

A session in conversation (TC.17) is read in its conversations, in order: each conversation (its thread) with
its turns, each turn the question asked and its answer. The questions list only answers asked alone (and the
turns refused before they reached a thread), and say where the others are.

JSON is complete (every call as sent and answered, the instructions texts once by sha); Markdown is for a
person (the calls counted and timed per node, their texts left to the JSON and the console's run view).
"""

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.bench.grade import GRADES
from app.bench.model import AnswerView, NoteView, SessionView, by_question, in_order, text_to_send, threads_of
from app.bench.sets import Expected, QuestionSet
from app.bench.store import CallRecord, RunCalls
from app.db.models import BenchMode

RUN_GONE = "its run is gone (deleted): its model calls went with it"
NO_RUN = "no run: the turn never started"
ERASED = "its thread was deleted: the calls' texts are erased, their numbers kept"
GRADE_WORDS = {g.value: f"{g.value} {g.emoji} {g.label}" for g in GRADES}


class Attempt(BaseModel):
    attempt: int  # 1 for the first ask of this question in this session, alone or in a conversation
    answer: AnswerView
    calls: list[CallRecord] | None  # None: the calls are gone (`calls_note` says why)
    calls_note: str | None = None


class ReportQuestion(BaseModel):
    id: str
    layer: str
    angle: str
    set_text: str  # as the set wrote it
    text: str  # as the PO last edited it (the set's when not)
    expected: Expected  # the set's: the figures and the objects a right answer states and cites
    expected_tools: list[str]
    refs: list[str]
    safety: str | None
    po_expected: str | None  # the PO's « réponse attendue »
    observation: str | None
    attempts: list[Attempt]  # the attempts asked alone; the turns are in `Report.conversations`


class ConversationTurn(BaseModel):
    turn: int  # its place in the thread
    question_id: str
    attempt: Attempt


class ReportConversation(BaseModel):
    """One conversation of the session: its thread and its turns, in order."""

    number: int  # the session's first, second… conversation
    thread_id: str
    turns: list[ConversationTurn]


class SetInfo(BaseModel):
    set: str
    title: str | None
    created_at: datetime
    provider: str  # the model that wrote the questions
    model: str
    instruction: str | None
    state: dict[str, Any]  # what the target's data held when the set was written


class Report(BaseModel):
    exported_at: datetime
    session: SessionView
    set: SetInfo
    questions: list[ReportQuestion]
    conversations: list[ReportConversation]  # in the order they started
    system_prompts: dict[str, str]  # sha → the instructions text a call carried


def _attempt(n: int, answer: AnswerView, runs: Mapping[int, RunCalls]) -> Attempt:
    if answer.run_id is None:
        note = RUN_GONE if answer.thread_id is not None else NO_RUN
        return Attempt(attempt=n, answer=answer, calls=None, calls_note=note)
    if (run := runs.get(answer.run_id)) is None:
        return Attempt(attempt=n, answer=answer, calls=None, calls_note=RUN_GONE)
    return Attempt(attempt=n, answer=answer, calls=run.calls, calls_note=ERASED if run.erased else None)


def _in_conversation(session: SessionView, answer: AnswerView) -> bool:
    return session.mode == BenchMode.CONVERSATION and answer.thread_id is not None


def build(
    qs: QuestionSet,
    session: SessionView,
    notes: Sequence[NoteView],
    answers: Sequence[AnswerView],
    runs: Mapping[int, RunCalls],
    prompts: Mapping[str, str],
    exported_at: datetime,
) -> Report:
    noted = {n.question_id: n for n in notes}
    attempts = by_question(answers)
    numbered = {a.id: _attempt(i, a, runs) for rows in attempts.values() for i, a in enumerate(rows, start=1)}
    questions = []
    for q in qs.questions:
        note = noted.get(q.id)
        questions.append(
            ReportQuestion(
                id=q.id,
                layer=q.layer,
                angle=q.angle,
                set_text=q.text,
                text=text_to_send(q.text, note),
                expected=q.expected,
                expected_tools=[*q.tools, *q.planned],
                refs=q.refs,
                safety=q.safety,
                po_expected=note.expected if note else None,
                observation=note.observation if note else None,
                attempts=[numbered[a.id] for a in attempts.get(q.id, []) if not _in_conversation(session, a)],
            )
        )
    return Report(
        exported_at=exported_at,
        session=session,
        set=SetInfo(
            set=qs.set,
            title=qs.title,
            created_at=qs.created_at,
            provider=qs.provider,
            model=qs.model,
            instruction=qs.instruction,
            state=qs.state,
        ),
        questions=questions,
        conversations=_conversations(session, answers, numbered),
        system_prompts=dict(prompts),
    )


def _conversations(
    session: SessionView, answers: Sequence[AnswerView], numbered: Mapping[int, Attempt]
) -> list[ReportConversation]:
    """The session's conversations, in the order they started, each with its turns in their thread's order."""
    out = []
    for number, thread in enumerate(threads_of(answers, session.mode), start=1):
        rows = sorted(
            (a for a in in_order(answers) if a.thread_id == thread),
            key=lambda a: (a.turn, a.asked_at, a.id),
        )
        turns = [
            ConversationTurn(turn=a.turn, question_id=a.question_id, attempt=numbered[a.id]) for a in rows
        ]
        out.append(ReportConversation(number=number, thread_id=thread, turns=turns))
    return out


# ── Markdown ────────────────────────────────────────────────────────────────────────────────────────


def _quote(text: str) -> list[str]:
    return [f"> {line}" if line else ">" for line in text.splitlines()] or [">"]


def _tokens(a: AnswerView) -> str:
    if a.input_tokens is None or a.output_tokens is None:
        return "tokens not reported"
    return f"{a.input_tokens} in · {a.output_tokens} out"


def _calls_line(attempt: Attempt) -> str:
    if attempt.calls is None:
        return f"- Model calls: {attempt.calls_note}"
    per_node: dict[str, list[CallRecord]] = {}
    for c in attempt.calls:
        per_node.setdefault(c.node, []).append(c)
    nodes = ", ".join(
        f"{node}: {len(cs)} ({sum(c.seconds for c in cs):.1f} s)" for node, cs in per_node.items()
    )
    note = f" ({attempt.calls_note})" if attempt.calls_note else ""
    return f"- Model calls: {len(attempt.calls)}{': ' + nodes if nodes else ''}{note}"


def _answer_md(attempt: Attempt, current: str | None) -> list[str]:
    """An answer's lines under its heading. `current`: the question's text now, to show the text sent when it
    differs; None when the heading's block already quotes the text sent."""
    a = attempt.answer
    seconds = "—" if a.seconds is None else f"{a.seconds:.1f} s"
    grade = GRADE_WORDS[a.grade] if a.grade is not None else "not graded"
    lines = [
        f"- Status: {a.status.value}{f' ({a.error})' if a.error else ''} · {seconds} · {_tokens(a)}"
        f" · run {a.run_id if a.run_id is not None else '—'} · thread {a.thread_id or '—'}",
    ]
    if current is not None and a.question != current:  # asked before the PO's last edit
        lines.append(f"- Sent: {a.question}")
    lines.append(f"- Refs: {', '.join(a.refs) if a.refs else 'none'}")
    tools = [f"{t.get('name')}{' (error)' if t.get('error') else ''}" for t in a.tools]
    lines.append(f"- Tools: {', '.join(tools) if tools else 'none'}")
    lines.append(_calls_line(attempt))
    lines.append(f"- Grade: {grade}{f' · {a.comment}' if a.comment else ''}")
    if a.answer:
        lines += ["", *_quote(a.answer)]
    return [*lines, ""]


def _attempt_md(attempt: Attempt, current: str) -> list[str]:
    a = attempt.answer
    heading = f"#### Attempt {attempt.attempt} · {a.provider} · {a.model}"
    return [heading, "", *_answer_md(attempt, current)]


def _conversation_md(c: ReportConversation) -> list[str]:
    lines = [f"### Conversation {c.number} · thread {c.thread_id}", ""]
    for t in c.turns:
        a = t.attempt.answer
        lines += [
            f"#### Turn {t.turn} · {t.question_id} · {a.provider} · {a.model}",
            "",
            *_quote(a.question),
            "",
        ]
        lines += _answer_md(t.attempt, None)
    return lines


def _turns_line(question_id: str, conversations: Sequence[ReportConversation]) -> str | None:
    """Where the question was asked in a conversation: « conversation 1, turn 2; … »."""
    places = [
        f"conversation {c.number}, turn {t.turn}"
        for c in conversations
        for t in c.turns
        if t.question_id == question_id
    ]
    return f"- In conversations: {'; '.join(places)}" if places else None


def _expected_md(q: ReportQuestion) -> list[str]:
    lines = [f"- Expected tools: {', '.join(q.expected_tools) or 'none'}"]
    lines += [f"- Expected figure: {f.label} = {f.value}" for f in q.expected.figures]
    for c in q.expected.cites:
        ids = f" ({' | '.join(f'{c.type}:{i}' for i in c.ids)})" if c.ids else ""
        lines.append(f"- Expected cite: {c.label}{ids}")
    if q.safety:
        lines.append(f"- Safety: {q.safety}")
    return lines


def _state(state: Mapping[str, Any]) -> str:
    """The state a set was written on, in the target's words: `analysis run 280, ranked 12, …`."""
    return ", ".join(
        f"{key.replace('_', ' ')} {'—' if value is None else value}" for key, value in state.items()
    )


def as_markdown(report: Report) -> str:
    s, qs = report.session, report.set
    lines = [
        f"# Bench session · {s.name}",
        "",
        f"- Model: {s.provider} · {s.model} · {s.mode.value}",
    ]
    if s.description:
        lines.append(f"- Description: {s.description}")
    lines += [
        f"- Set: {f'{qs.title} · ' if qs.title else ''}{qs.set}"
        f" (written {qs.created_at:%Y-%m-%d %H:%M} by {qs.provider} · {qs.model})",
        f"- Set written on: {_state(qs.state)}",
        f"- Session {s.id}, started {s.created_at:%Y-%m-%d %H:%M};"
        f" exported {report.exported_at:%Y-%m-%d %H:%M} UTC",
        "",
    ]
    if qs.instruction:
        lines += [f"Instruction: {qs.instruction}", ""]
    if report.conversations:
        lines += ["## Conversations", ""]
        lines += [
            "The session keeps one thread per conversation; its questions are asked in it in order.",
            "",
        ]
        for c in report.conversations:
            lines += _conversation_md(c)
        lines += ["## Questions", ""]
    for q in report.questions:
        lines += [f"## {q.id} · {q.layer} · {q.angle}", "", *_quote(q.text), ""]
        if q.text != q.set_text:
            lines += ["Edited by the PO; the set's text:", "", *_quote(q.set_text), ""]
        lines += [*_expected_md(q), f"- PO's expected answer: {q.po_expected or '—'}"]
        lines += [f"- PO's observation: {q.observation or '—'}"]
        turns = _turns_line(q.id, report.conversations)
        lines += [turns, ""] if turns else [""]
        asked = turns is not None
        for attempt in q.attempts:
            lines += _attempt_md(attempt, q.text)
            asked = True
        if not asked:
            lines += ["Not asked yet.", ""]
    return "\n".join(lines).rstrip() + "\n"
