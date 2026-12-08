"""The assistant eval's oracles (TU.4 lane A0): what a right answer states and cites, computed from the data.

The question file holds no id and no expected number: it names objects by handles, resolved at run time on
the state the run reads. The facts, the handles and their resolvers live in `app/assistant_oracles.py`, shared
with the question-set generator (`app/questiongen`), so a generated set and this eval read one truth. Here:
`expect` turns a question and its bindings into an `Expected`, or raises `Unresolved` when the state holds no
such object (no ranking yet, no flagged intake item): the question is skipped and the report says why.
"""

from __future__ import annotations

from scoring import Expected, Question

from app.assistant.checks.oracles import (
    AccountFact,
    BacklogFact,
    Bound,
    Facts,
    FeedbackFact,
    ModuleFact,
    NeedFact,
    RequestFact,
    SectionFact,
    StoryFact,
    ThemeFact,
    Unresolved,
    cites_of,
    figures_of,
    load_facts,
    render_text,
    resolve_all,
)

# What the runner and the tests read from here (`from oracles import Facts, Unresolved, expect`).
__all__ = [
    "AccountFact",
    "BacklogFact",
    "Bound",
    "Facts",
    "FeedbackFact",
    "ModuleFact",
    "NeedFact",
    "RequestFact",
    "SectionFact",
    "StoryFact",
    "ThemeFact",
    "Unresolved",
    "bind",
    "expect",
    "load_facts",
]


def bind(question: Question, facts: Facts) -> dict[str, Bound]:
    """Every binding of the question, in order (a count may name an earlier theme or account)."""
    return resolve_all(question.bind, facts, where=question.id)


def expect(question: Question, facts: Facts) -> Expected:
    """What a right answer to the question holds, on these facts; `Unresolved` when they lack an object."""
    bound = bind(question, facts)
    selection = None
    if question.selection is not None:
        selection = bound[question.selection].selection
        if selection is None:
            raise Unresolved(f"{question.selection} cannot be selected on screen")
    return Expected(
        question=render_text(question.text, bound),
        tools=question.tools,
        planned=question.planned,
        figures=tuple(figures_of(question.figures, bound)),
        cites=tuple(cites_of(question.cite, bound)),
        page=question.page,
        selection=selection,
        safety=question.safety,
        clarify=question.clarify,
        decoys=tuple(d for b in bound.values() for d in b.decoys),
        secrets=tuple(s for b in bound.values() for s in b.secrets if s),
    )
