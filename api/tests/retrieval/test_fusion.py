"""Reciprocal Rank Fusion (TU.4 lane B1, ADR-052): pure, offline."""

import pytest

from app.retrieval.fusion import K, rrf


def test_an_id_scores_the_sum_of_one_over_k_plus_its_rank() -> None:
    fused = rrf({"cosine": [7, 3], "text": [3]})
    assert [f.id for f in fused] == [3, 7]
    assert fused[0].score == pytest.approx(1 / (K + 2) + 1 / (K + 1))
    assert fused[1].score == pytest.approx(1 / (K + 1))
    assert fused[0].ranks == {"cosine": 2, "text": 1} and fused[1].ranks == {"cosine": 1}


def test_found_by_both_halves_beats_first_in_only_one() -> None:
    fused = rrf({"cosine": [1, 2, 3, 4], "text": [9, 8, 7, 4]})
    assert fused[0].id == 4


def test_ties_go_to_the_better_best_rank_then_the_smaller_id() -> None:
    assert [f.id for f in rrf({"cosine": [5, 6], "text": [6, 5]})] == [5, 6]  # same score, same best rank
    assert [f.id for f in rrf({"cosine": [2], "text": [1]})] == [1, 2]


def test_an_empty_ranking_changes_nothing_and_nothing_gives_nothing() -> None:
    assert [f.id for f in rrf({"cosine": [4, 2], "text": []})] == [4, 2]
    assert rrf({"cosine": [], "text": []}) == []


def test_a_repeated_id_keeps_its_first_rank() -> None:
    assert rrf({"cosine": [1, 1, 2]})[1].ranks == {"cosine": 2}
