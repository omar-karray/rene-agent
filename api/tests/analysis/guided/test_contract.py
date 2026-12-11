"""Rev 2 layer 4a's contract (the owner's decisions 1, 4, 12 and 18 of 2026-12-11; ADR-113): the guided
analysis's answers, outcomes, refusals, asks and step payload, and the change service's `choice`, as the web
builds on them. Pure: no graph run, no model.

- The card's answers: Plus tard, Sans suite, Modifier le besoin beside the old ones (added, never renamed: a
  card parked before rev 2 resumes), each closing the card unapplied; their words with their action only.
- The tally: `later`, `excluded`, `replaced` appended after the outcomes a checkpoint already holds.
- The change service: « Plus tard » / « Sans suite » at the click (`Decision.choice`), with `apply` only.
- The chat: the buttons carry the new answers; the step says what each feedback held, whether its reading
  failed, what René asked, which named feedback a refusal is about and the feedback left in the queue.
- The view: a step waiting for the model another person's step holds.
"""

import asyncio
from typing import Any, get_args

import pytest
from pydantic import ValidationError

from app.analysis.guided import session
from app.analysis.guided.graph import Action, GuidedDecision, Seen, outcome_of
from app.analysis.guided.queue import OUTCOMES, Progress, counted
from app.analysis.guided.session import GuidedView
from app.assistant.guided.drive import DECISIONS, Asked, Driven
from app.assistant.guided.lines import DECIDED, TALLY_WORDS, held_of, payload, remaining, tally_line
from app.assistant.guided.moves import GuidedButton, step_of
from app.changes.service import Decision, ProposalView

BEFORE_4A = ("applied", "edited", "rejected", "stale", "skipped", "reread", "done")


# ── The card's answers ──────────────────────────────────────────────────────────────────────────────


def test_the_card_gains_plus_tard_sans_suite_and_modifier_le_besoin_and_keeps_every_old_answer() -> None:
    assert get_args(Action) == (
        "apply",
        "edit",
        "reject",
        "skip",
        "reread",
        "stop",
        "later",
        "excluded",
        "edit_need",
    )
    assert set(get_args(Action)) <= DECISIONS


@pytest.mark.parametrize("action", ["later", "excluded", "edit_need", "skip", "reread"])
def test_every_answer_but_valider_and_modifier_closes_the_card_unapplied(action: Any) -> None:
    words = {"statement": "Exporter le Gantt en PDF"} if action == "edit_need" else {}
    decision = GuidedDecision(proposal_id=7, action=action, **words)
    assert decision.change_decision() == Decision(action="reject")


def test_modifier_le_besoin_carries_her_sentence_or_the_kind_and_only_it_does() -> None:
    assert GuidedDecision(proposal_id=7, action="edit_need", kind="bug").kind == "bug"
    with pytest.raises(ValidationError):
        GuidedDecision(proposal_id=7, action="edit_need")  # nothing to change
    with pytest.raises(ValidationError):
        GuidedDecision(proposal_id=7, action="later", statement="Exporter le Gantt")
    with pytest.raises(ValidationError):
        GuidedDecision(proposal_id=7, action="edit_need", title="Export PDF")  # a title is Modifier's


# ── The tally ───────────────────────────────────────────────────────────────────────────────────────


def test_the_new_outcomes_come_after_those_a_checkpointed_tally_holds() -> None:
    assert OUTCOMES[: len(BEFORE_4A)] == BEFORE_4A
    assert OUTCOMES[len(BEFORE_4A) :] == ("later", "excluded", "replaced")
    assert counted({"applied": 2}, "later") == {o: {"applied": 2, "later": 1}.get(o, 0) for o in OUTCOMES}


def _closed(status: str) -> ProposalView:
    return ProposalView.model_construct(status=status)


def test_plus_tard_and_sans_suite_count_as_the_po_chose_and_a_replaced_card_as_replaced() -> None:
    later = GuidedDecision(proposal_id=7, action="later")
    excluded = GuidedDecision(proposal_id=7, action="excluded")
    assert outcome_of(later, _closed("rejected")) == "later"
    assert outcome_of(excluded, _closed("rejected")) == "excluded"
    assert outcome_of(later, _closed("replaced")) == "replaced"
    assert outcome_of(GuidedDecision(proposal_id=7, action="skip"), _closed("rejected")) == "skipped"
    assert outcome_of(GuidedDecision(proposal_id=7, action="reject"), _closed("rejected")) == "rejected"


def test_every_outcome_has_its_line_and_its_tally_words() -> None:
    assert set(DECIDED) == set(TALLY_WORDS) == set(OUTCOMES)
    tally = {"applied": 1, "later": 2, "excluded": 1}
    assert tally_line(tally) == "Vos décisions : 1 appliquée, 2 gardés pour plus tard, 1 sans suite."


# ── The change service's choice ────────────────────────────────────────────────────────────────────


def test_the_po_chooses_plus_tard_or_sans_suite_at_the_click_with_valider_only() -> None:
    assert Decision.model_validate({"action": "apply", "choice": "later"}).choice == "later"
    assert Decision(action="apply").choice is None
    for refused in ({"action": "reject", "choice": "later"}, {"action": "apply", "choice": "never"}):
        with pytest.raises(ValidationError):
            Decision.model_validate(refused)


# ── The chat's buttons and step ────────────────────────────────────────────────────────────────────


def test_a_chat_button_carries_the_new_answers_to_the_step() -> None:
    edit = GuidedButton(action="edit_need", proposal_id=7, statement="Exporter le Gantt en PDF")
    step = step_of("", edit, command=False, in_skill=True)
    assert step is not None and (step.move, step.statement, step.kind) == (
        "edit_need",
        "Exporter le Gantt en PDF",
        None,
    )
    later = step_of("", GuidedButton(action="later", proposal_id=7), command=False, in_skill=True)
    assert later is not None and later.move == "later"
    with pytest.raises(ValidationError):
        GuidedButton(action="apply", proposal_id=7, kind="bug")


def _seen(**fields: Any) -> Seen:
    return {"feedback_id": 4, "proposals": 0, "notes": [], **fields}  # type: ignore[typeddict-item]


def test_what_a_feedback_held_is_the_session_s_record_else_read_from_its_notes() -> None:
    assert held_of(_seen(needs=1, kind="bug")) == "bug"
    assert held_of(_seen(needs=0, kind="compliment")) == "compliment"
    # a session checkpointed before layer 4a
    assert held_of(_seen(needs=2, proposals=2)) == "need"
    assert held_of(_seen(needs=0)) == "question"
    assert held_of(_seen(needs=1, notes=["flagged"])) == "flagged"


def _view(**fields: Any) -> GuidedView:
    return GuidedView(**({"status": "waiting", "unread": 3} | fields))


def test_the_feedback_left_counts_the_one_on_screen_and_nothing_once_done() -> None:
    progress = Progress(total=5, taken=2, left=3)
    assert remaining(_view(progress=progress, feedback_id=2)) == 4
    assert remaining(_view(status="paused", progress=progress, feedback_id=None)) == 3
    assert remaining(_view(status="done", progress=Progress(total=5, taken=5, left=0))) is None
    assert remaining(None) is None


def test_the_step_payload_carries_the_ask_the_refusal_s_feedback_and_what_is_left() -> None:
    view = _view(progress=Progress(total=3, taken=1, left=2), feedback_id=1, proposal_id=9, step=1, steps=1)
    asked = Asked(kind="ask_scope", new=[1, 4], partial=[2])
    step = payload(Driven(move="open", before=_view(status="idle"), view=view, asked=asked))
    assert step["asked"] == {
        "kind": "ask_scope",
        "new": [1, 4],
        "partial": [2],
        "feedback_ids": [],
        "need": None,
        "proposal_id": None,
    }
    assert (step["remaining"], step["feedback_ids"], step["view"]["waiting_model"]) == (3, [], False)
    refused = payload(Driven(move="open", refused="not_found", feedback_ids=[999]))
    assert (refused["refused"], refused["feedback_ids"], refused["asked"]) == ("not_found", [999], None)


def test_a_taken_feedback_says_what_it_held_and_whether_its_reading_failed() -> None:
    seen = [_seen(needs=0, notes=["read_failed"]), _seen(feedback_id=3, needs=1, proposals=1, kind="bug")]
    after = _view(progress=Progress(total=2, taken=2, left=0), seen=list(reversed(seen)), feedback_id=3)
    after = after.model_copy(update={"found": session.found_in(seen)})
    took = payload(Driven(move="open", before=_view(status="idle"), view=after))["story"]["took"]
    assert [(t["feedback_id"], t["kind"], t["read_failed"]) for t in took] == [
        (4, "question", True),
        (3, "bug", False),
    ]


# ── The view ────────────────────────────────────────────────────────────────────────────────────────


def test_a_step_waiting_for_the_model_another_person_s_step_holds_is_said_so() -> None:
    async def run() -> tuple[bool, bool, bool]:
        gates = session._gates_here()
        await gates.steps["guided-analysis:bob"].acquire()  # bob's step runs, and waits for the model
        alone = session.waits_for_model("guided-analysis:bob")
        await gates.model.acquire()
        gates.holder = "guided-analysis"  # the owner's step holds it
        waiting = session.waits_for_model("guided-analysis:bob")
        gates.holder = "guided-analysis:bob"  # bob's own step has it now
        holding = session.waits_for_model("guided-analysis:bob")
        return alone, waiting, holding

    assert asyncio.run(run()) == (False, True, False)
