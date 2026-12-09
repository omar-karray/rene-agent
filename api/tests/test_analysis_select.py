"""Which feedback a reading run reads (`analysis/reading/select.py`): samples and a comment's context.
Pure."""

from collections import Counter

import pytest

from app.analysis.graphs.runner import parse_selection
from app.analysis.reading.select import (
    Selection,
    UnreadFeedback,
    needs_parent_titles,
    selected,
    stratified,
    with_parent_titles,
)
from app.analysis.requests.match import BacklogItem


def items() -> list[UnreadFeedback]:
    """60 emails, 30 intake, 10 comments: ids 1..100."""
    channels = ["email"] * 60 + ["intake"] * 30 + ["comment"] * 10
    return [UnreadFeedback(n, c, f"texte {n}", f"r-{n}") for n, c in enumerate(channels, start=1)]  # type: ignore[arg-type]


def test_a_stratified_sample_keeps_every_channel_in_proportion() -> None:
    sample = stratified(items(), 20)
    assert len(sample) == 20 and len({i.id for i in sample}) == 20
    assert Counter(i.channel for i in sample) == {"email": 12, "intake": 6, "comment": 2}


def test_the_same_seed_gives_the_same_sample_and_a_smaller_one_is_its_prefix() -> None:
    assert stratified(items(), 20) == stratified(items(), 20)
    assert stratified(items(), 10) == stratified(items(), 20)[:10]
    assert stratified(items(), 20, seed=1) != stratified(items(), 20)


def test_a_limit_above_the_count_takes_everything() -> None:
    assert sorted(i.id for i in stratified(items()[:5], 20)) == [1, 2, 3, 4, 5]


def test_a_selection_keeps_its_ids_then_samples_among_them_in_the_given_order() -> None:
    every = items()
    assert [i.id for i in selected(every, Selection(ids=(7, 3, 99)))] == [3, 7, 99]
    sample = selected(every, Selection(ids=tuple(range(1, 41)), limit=5))
    assert len(sample) == 5 and all(i.id <= 40 for i in sample)
    assert [i.id for i in sample] == sorted(i.id for i in sample)
    assert selected(every, Selection()) == every


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [({"again": True}, "reading again needs the feedback ids"), ({"limit": 0}, "at least 1")],
)
def test_a_selection_refuses_what_it_cannot_mean(kwargs: dict[str, object], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        Selection(**kwargs)  # type: ignore[arg-type]


def test_a_comment_gets_the_title_of_the_work_item_it_sits_under() -> None:
    given = [
        UnreadFeedback(1, "comment", "Pareil chez nous", "c-9"),
        UnreadFeedback(2, "comment", "+1", "c-unknown"),
        UnreadFeedback(3, "email", "Objet\n\nCorps", "c-9"),  # an email is never given a title
    ]
    backlog = [BacklogItem(id="wi-7", ref="CAD-7", title="Tâches récurrentes", comment_ids=("c-9",))]
    assert needs_parent_titles(given) and not needs_parent_titles(given[2:])
    assert [i.parent_title for i in with_parent_titles(given, backlog)] == ["Tâches récurrentes", None, None]


def test_the_command_line_reads_a_sample_ids_and_again() -> None:
    assert parse_selection([]) is None  # everything unread
    assert parse_selection(["--limit", "20"]) == Selection(limit=20)
    assert parse_selection(["--ids", "806, 844", "--again"]) == Selection(ids=(806, 844), again=True)
