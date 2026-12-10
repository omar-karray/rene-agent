"""The PO's grade (`app/bench/grade.py`, ADR-120): one scale, 1 to 5, and code's figures over it."""

from app.bench.grade import GRADES, grade_stats


def test_the_scale_runs_from_1_to_5_each_with_an_emoji_and_a_word() -> None:
    assert [g.value for g in GRADES] == [1, 2, 3, 4, 5]
    assert [g.emoji for g in GRADES] == ["😞", "😕", "😐", "🙂", "🤩"]
    assert [g.label for g in GRADES] == ["Wrong", "Partial", "OK, could do better", "OK", "Excellent"]


def test_the_mean_the_counts_and_the_share_at_4_or_more() -> None:
    stats = grade_stats([5, 4, 4, 2, None, 1])  # None: answered, not graded yet
    assert stats.answered == 6
    assert stats.graded == 5
    assert stats.mean == 3.2
    assert stats.counts == {1: 1, 2: 1, 3: 0, 4: 2, 5: 1}
    assert stats.good_share == 3 / 5


def test_nothing_graded_gives_no_mean_and_no_share() -> None:
    stats = grade_stats([None, None])
    assert (stats.graded, stats.mean, stats.good_share) == (0, None, None)
    assert stats.counts == {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
