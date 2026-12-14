"""The batch's selection (TV.1 S3, owner decision 12): which requests of the plan a `draft_stories` run
drafts, and why it skips the others. Pure, offline."""

from typing import Any

import pytest

from app.stories.batch.select import BatchCandidate, Skip, kept_stories, select_batch
from app.stories.views import StoryListItem


def candidate(request_id: int, position: int, **changes: Any) -> BatchCandidate:
    values: dict[str, Any] = {
        "request_id": request_id,
        "kind": "feature",
        "title": f"Demande {request_id}",
        "position": position,
        "category": "must",
    }
    return BatchCandidate.model_validate(values | changes)


def test_the_first_n_features_in_plan_order_are_chosen() -> None:
    plan = [candidate(30, 3), candidate(10, 1), candidate(20, 2), candidate(40, 4)]

    assert select_batch(plan, 2) == ((10, 20), ())


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"kind": "bug"}, "bug"),
        ({"story_id": 5}, "has_story"),
        ({"backlog_ref": "CAD-7"}, "in_backlog"),
        ({"set_aside": True}, "set_aside"),
        ({"in_flight": True}, "in_flight"),
    ],
)
def test_each_skip_names_its_reason_and_the_next_request_takes_the_place(
    changes: dict[str, Any], reason: str
) -> None:
    plan = [candidate(10, 1, **changes), candidate(20, 2), candidate(30, 3)]

    assert select_batch(plan, 2) == ((20, 30), (Skip(request_id=10, reason=reason),))  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"kind": "bug", "in_flight": True, "story_id": 5}, "bug"),
        ({"in_flight": True, "story_id": 5, "backlog_ref": "CAD-7"}, "in_flight"),
        ({"story_id": 5, "backlog_ref": "CAD-7", "set_aside": True}, "has_story"),
        ({"backlog_ref": "CAD-7", "set_aside": True}, "in_backlog"),
    ],
)
def test_one_reason_per_skip_the_first_that_holds(changes: dict[str, Any], reason: str) -> None:
    _, skips = select_batch([candidate(10, 1, **changes)], 1)

    assert skips == (Skip(request_id=10, reason=reason),)  # type: ignore[arg-type]


def test_a_set_aside_request_is_drafted_again_only_when_asked() -> None:
    plan = [candidate(10, 1, set_aside=True), candidate(20, 2)]

    assert select_batch(plan, 2, include_set_aside=True) == ((10, 20), ())
    # asked or not, a request in the backlog stays skipped
    plan = [candidate(10, 1, set_aside=True, backlog_ref="CAD-7")]
    assert select_batch(plan, 1, include_set_aside=True) == ((), (Skip(request_id=10, reason="in_backlog"),))


def test_wont_is_outside_the_horizon_neither_chosen_nor_skipped() -> None:
    plan = [candidate(10, 1), candidate(20, 2, category="wont"), candidate(30, 3, category="wont")]

    assert select_batch(plan, 5) == ((10,), ())


def test_only_the_skips_met_before_the_nth_choice_are_reported() -> None:
    plan = [candidate(10, 1, story_id=1), candidate(20, 2), candidate(30, 3, kind="bug"), candidate(40, 4)]

    assert select_batch(plan, 1) == ((20,), (Skip(request_id=10, reason="has_story"),))


def test_fewer_than_n_when_the_horizon_runs_out() -> None:
    plan = [candidate(10, 1), candidate(20, 2, story_id=3)]

    assert select_batch(plan, 5) == ((10,), (Skip(request_id=20, reason="has_story"),))
    assert select_batch([], 5) == ((), ())


def test_a_rerun_after_every_request_got_its_story_drafts_nothing() -> None:
    first, _ = select_batch([candidate(10, 1), candidate(20, 2)], 2)
    after = [candidate(rid, n, story_id=rid * 10) for n, rid in enumerate(first, start=1)]

    chosen, skips = select_batch(after, 2)
    assert chosen == () and [s.reason for s in skips] == ["has_story", "has_story"]


def test_the_selection_refuses_what_it_cannot_order() -> None:
    with pytest.raises(ValueError, match="at least 1"):
        select_batch([candidate(10, 1)], 0)
    with pytest.raises(ValueError, match="request 10"):
        select_batch([candidate(10, 1), candidate(10, 2)], 1)


# ── The stories a request already has ───────────────────────────────────────────────────────────────


def row(story_id: int, request_id: int, status: str, waiting: bool = False) -> StoryListItem:
    return StoryListItem.model_validate(
        {
            "story_id": story_id,
            "request_id": request_id,
            "title": "t",
            "status": status,
            "waiting": waiting,
            "points": None,
            "invest_passed": None,
        }
    )


def test_a_request_keeps_its_newest_waiting_approved_or_pushed_story() -> None:
    rows = [  # newest first, as `list_stories` answers
        row(9, 1, "set_aside"),
        row(8, 1, "pushed"),
        row(7, 2, "draft", waiting=True),
        row(6, 3, "draft", waiting=False),  # its run failed before the review: no story to keep
        row(5, 4, "approved"),
        row(4, 4, "pushed"),
    ]

    assert kept_stories(rows) == {1: 8, 2: 7, 4: 5}
