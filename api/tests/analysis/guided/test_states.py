"""Where a feedback stands (L4.2) and the queue that reads it (L4.3, L4.4): pure, one test per row of the
state table in `app/analysis/guided/states.py`."""

import pytest

from app.analysis.guided.queue import queue_of
from app.analysis.guided.states import (
    FeedbackFacts,
    NeedFacts,
    feedback_status,
    need_status,
    status_counts,
    waiting_needs,
)
from app.domain.vocabulary import FeedbackStatus

OPEN = NeedFacts(request_id=None, later=False, excluded=False, resolution="new")
PLACED = NeedFacts(request_id=7, later=False, excluded=False, resolution="new")
LATER = NeedFacts(request_id=None, later=True, excluded=False, resolution="new")
DROPPED = NeedFacts(request_id=None, later=False, excluded=True, resolution="new")
ANSWERED = NeedFacts(request_id=None, later=False, excluded=False, resolution="exists")
UNGROUNDED = NeedFacts(request_id=None, later=False, excluded=False)
FLAGGED = NeedFacts(request_id=None, later=False, excluded=False, resolution="new", flagged=True)


def test_a_need_s_status_is_its_request_then_its_aside_fact() -> None:
    assert [need_status(n) for n in (OPEN, PLACED, LATER, DROPPED, UNGROUNDED)] == [
        "open",
        "placed",
        "later",
        "excluded",
        "open",
    ]


@pytest.mark.parametrize(
    ("facts", "expected"),
    [
        (FeedbackFacts(1, read=True, excluded=True, needs=(OPEN,)), "excluded"),  # « hors analyse » wins
        (FeedbackFacts(1, read=False, excluded=True), "excluded"),
        (FeedbackFacts(1, read=False), "new"),  # never read, or its reading failed
        (FeedbackFacts(1, read=True, needs=(PLACED, OPEN)), "new"),  # a need still undecided
        (FeedbackFacts(1, read=True, needs=(UNGROUNDED,)), "new"),  # not grounded yet: still asks
        (FeedbackFacts(1, read=True, needs=(LATER, OPEN)), "new"),  # « plus tard » and one never decided
        (FeedbackFacts(1, read=True, needs=(PLACED, LATER)), "partial"),
        (FeedbackFacts(1, read=True, needs=(PLACED, DROPPED)), "analysed"),
        (FeedbackFacts(1, read=True, needs=(DROPPED, DROPPED)), "analysed"),  # all « sans suite »
        (FeedbackFacts(1, read=True), "analysed"),  # a compliment: nothing to decide
        (FeedbackFacts(1, read=True, needs=(ANSWERED,)), "analysed"),  # the documentation answers it
        (FeedbackFacts(1, read=True, frozen=True, needs=(PLACED,)), "analysed"),  # the PO's reading
        # a flagged need (rule 11: code left it open, no model writes from it) asks for no decision
        (FeedbackFacts(1, read=True, needs=(FLAGGED,)), "analysed"),
        (FeedbackFacts(1, read=True, needs=(PLACED, FLAGGED)), "analysed"),
        (FeedbackFacts(1, read=True, needs=(LATER, FLAGGED)), "partial"),
    ],
)
def test_a_feedback_s_state_follows_the_table(facts: FeedbackFacts, expected: FeedbackStatus) -> None:
    assert feedback_status(facts) == expected


def test_waiting_needs_count_the_later_ones_only() -> None:
    assert waiting_needs(FeedbackFacts(1, read=True, needs=(LATER, LATER, PLACED, OPEN))) == 2


def test_a_flagged_need_set_aside_later_is_not_waited_for() -> None:
    flagged_later = NeedFacts(request_id=None, later=True, excluded=False, resolution="new", flagged=True)
    assert waiting_needs(FeedbackFacts(1, read=True, needs=(flagged_later,))) == 0
    assert feedback_status(FeedbackFacts(1, read=True, needs=(flagged_later,))) == "analysed"


def test_the_counts_name_every_state_even_empty() -> None:
    facts = [FeedbackFacts(1, read=False), FeedbackFacts(2, read=True, needs=(LATER,))]
    assert status_counts(facts) == {"new": 1, "partial": 1, "analysed": 0, "excluded": 0}


# ── The scoped queue ────────────────────────────────────────────────────────────────────────────────

WORLD = [
    FeedbackFacts(1, read=False),  # new
    FeedbackFacts(2, read=True, needs=(PLACED, LATER)),  # partial
    FeedbackFacts(3, read=True, needs=(PLACED,)),  # analysed
    FeedbackFacts(4, read=False, excluded=True),  # hors analyse
    FeedbackFacts(5, read=True, needs=(OPEN,)),  # read, a need undecided: new
    FeedbackFacts(6, read=False, frozen=True),  # frozen before it was read: nothing to do
    FeedbackFacts(7, read=True, needs=(LATER,)),  # partial
]


def test_the_default_scope_takes_the_new_ones_read_or_not() -> None:
    assert queue_of(WORLD) == [1, 5]


def test_the_partial_scope_takes_the_feedback_with_needs_later() -> None:
    assert queue_of(WORLD, scope="partial") == [2, 7]
    assert queue_of(WORLD, scope="partial", first=7) == [7, 2]


def test_named_feedback_are_taken_in_order_even_analysed_never_out_of_analysis() -> None:
    assert queue_of(WORLD, named=[3, 4, 1, 3, 6, 99]) == [3, 1]  # 4 hors analyse, 6 unreadable, 99 unknown


def test_first_is_ahead_even_outside_the_scope_but_never_out_of_analysis() -> None:
    assert queue_of(WORLD, first=3) == [3, 1, 5]  # a named feedback is taken even when read (L3.3)
    assert queue_of(WORLD, first=4) == [1, 5]
