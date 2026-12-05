"""Theme clustering (T4.2) and joining existing themes (T4.3): deterministic average linkage on cosine
distance, pure code (hard rule 1)."""

import math
import random

import numpy as np
import pytest

from app.core.embeddings import FakeEmbedder
from app.domain.clustering import (
    DISTANCE_THRESHOLD,
    MIN_SIZE,
    Assignment,
    Clustering,
    assign,
    centroid,
    cluster,
    representatives,
    similarity,
    unit,
)

GANTT = [
    "export PDF du Gantt complet pour le comité",
    "il faut exporter le Gantt complet en PDF",
    "le Gantt complet en PDF pour nos clients",
    "export du Gantt en PDF, toutes les pages",
]
ANDROID = [
    "notifications Android cassées depuis la 4.12",
    "plus de notifications push sur Android depuis la 4.12",
    "Android : aucune notification push depuis la mise à jour 4.12",
]
LONER = ["facture du mois de novembre introuvable"]


def vectors(texts: list[str]) -> list[list[float]]:
    return FakeEmbedder(dimension=256).embed(texts)


def ids_of(texts: list[str], prefix: str) -> list[str]:
    return [f"{prefix}{n}" for n in range(len(texts))]


def dataset() -> tuple[list[str], list[list[float]]]:
    texts = GANTT + ANDROID + LONER
    ids = ids_of(GANTT, "g") + ids_of(ANDROID, "a") + ids_of(LONER, "z")
    return ids, vectors(texts)


def test_close_texts_group_and_a_lone_one_is_residual() -> None:
    ids, vecs = dataset()
    result = cluster(ids, vecs, threshold=0.85, min_size=3)
    assert [c.ids for c in result.clusters] == [("g0", "g1", "g2", "g3"), ("a0", "a1", "a2")]
    assert result.residual == ("z0",)


def test_the_result_does_not_depend_on_the_input_order() -> None:
    ids, vecs = dataset()
    reference = cluster(ids, vecs, threshold=0.85)
    order = list(range(len(ids)))
    for seed in range(5):
        random.Random(seed).shuffle(order)
        shuffled = cluster([ids[k] for k in order], [vecs[k] for k in order], threshold=0.85)
        assert shuffled == reference


def test_same_input_same_output_including_centroids() -> None:
    ids, vecs = dataset()
    assert cluster(ids, vecs, threshold=0.85) == cluster(list(ids), [list(v) for v in vecs], threshold=0.85)


def test_clusters_come_largest_first_then_by_first_id() -> None:
    ids = ["b1", "b2", "b3", "a1", "a2", "a3"]
    vecs = [[1.0, 0.0]] * 3 + [[0.0, 1.0]] * 3  # two tied groups of three
    result = cluster(ids, vecs, threshold=0.5, min_size=3)
    assert [c.ids for c in result.clusters] == [("a1", "a2", "a3"), ("b1", "b2", "b3")]


def test_a_tighter_threshold_splits_and_a_looser_one_merges() -> None:
    ids, vecs = dataset()
    tight = cluster(ids, vecs, threshold=0.05, min_size=1)
    loose = cluster(ids, vecs, threshold=1.99, min_size=1)
    assert len(tight.clusters) == len(ids)  # every text its own group
    assert [len(c.ids) for c in loose.clusters] == [len(ids)]


def test_groups_below_the_minimum_size_are_residual() -> None:
    ids, vecs = dataset()
    result = cluster(ids, vecs, threshold=0.85, min_size=4)
    assert [c.ids for c in result.clusters] == [("g0", "g1", "g2", "g3")]
    assert result.residual == ("a0", "a1", "a2", "z0")


def test_the_defaults_are_the_measured_settings() -> None:
    assert (DISTANCE_THRESHOLD, MIN_SIZE) == (0.395, 4)  # change only with a new measurement (ADR-032)
    ids, vecs = dataset()
    assert cluster(ids, vecs) == cluster(ids, vecs, threshold=0.395, min_size=4)


def test_no_items_and_one_item() -> None:
    assert cluster([], []) == Clustering(clusters=(), residual=())
    one = cluster(["x"], [[0.3, 0.4]], min_size=1)
    assert [c.ids for c in one.clusters] == [("x",)]
    assert one.clusters[0].centroid == pytest.approx((0.6, 0.8))
    assert cluster(["x"], [[0.3, 0.4]]).residual == ("x",)


def test_identical_items_form_one_perfectly_cohesive_cluster() -> None:
    result = cluster(["c", "a", "b"], [[1.0, 2.0, 2.0]] * 3, min_size=3)
    assert [c.ids for c in result.clusters] == [("a", "b", "c")]
    assert result.clusters[0].cohesion == pytest.approx(1.0)
    assert result.clusters[0].centroid == pytest.approx((1 / 3, 2 / 3, 2 / 3))


@pytest.mark.parametrize(
    ("ids", "vecs", "options", "message"),
    [
        (["a"], [], {}, "1 ids for 0 vectors"),
        (["a", "a"], [[1.0], [1.0]], {}, "duplicate ids"),
        (["a"], [[1.0]], {"threshold": 0.0}, "between 0 and 2"),
        (["a"], [[1.0]], {"min_size": 0}, "at least 1"),
    ],
)
def test_invalid_input_is_refused(
    ids: list[str], vecs: list[list[float]], options: dict, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        cluster(ids, vecs, **options)


def test_representatives_are_the_members_closest_to_the_centroid_ties_by_id() -> None:
    center = [1.0, 0.0]
    vecs = [[0.0, 1.0], [1.0, 0.1], [1.0, 0.1], [1.0, 0.5]]
    assert representatives(["far", "b", "a", "mid"], vecs, center, k=3) == ["a", "b", "mid"]
    assert representatives([], [], center, k=3) == []


def test_unit_centroid_and_similarity_helpers() -> None:
    rows = np.array([[3.0, 4.0], [0.0, 0.0]])
    assert unit(rows).tolist() == [[0.6, 0.8], [0.0, 0.0]]  # a zero row stays zero, no division error
    assert centroid(np.array([[1.0, 0.0], [0.0, 1.0]])) == pytest.approx([2**-0.5, 2**-0.5])
    assert similarity(np.array([[2.0, 0.0], [0.0, 3.0]]), np.array([1.0, 0.0])) == pytest.approx([1.0, 0.0])


# ── Joining existing themes (T4.3, ADR-041) ─────────────────────────────────────────────────────────
# Vectors at an angle in the plane: a point at θ from a theme whose members sit at 0° is at cosine distance
# 1 - cos θ, so the 0.395 threshold falls at ~52.8°.


def at(*degrees: float) -> list[list[float]]:
    return [[math.cos(math.radians(d)), math.sin(math.radians(d))] for d in degrees]


ANDROID_THEME = {1: at(0, 0, 0, 0)}


def test_an_item_joins_the_theme_clustering_would_have_merged_it_into() -> None:
    result = assign(["near", "far"], at(50, 120), ANDROID_THEME)  # distances 0.357 and 1.5
    assert result.joins == {1: ("near",)}


def test_an_item_just_beyond_the_threshold_stays_residual() -> None:
    assert assign(["x"], at(55), ANDROID_THEME).joins == {}  # distance 0.426 > 0.395


def test_the_closest_theme_wins_and_a_tie_goes_to_the_lower_theme_id() -> None:
    themes = {7: [[1.0, 0.0]], 3: [[0.0, 1.0]]}
    assert assign(["x"], at(30), themes).joins == {7: ("x",)}
    assert assign(["y"], [[1.0, 1.0]], themes).joins == {3: ("y",)}  # exactly equidistant: 3 before 7


def test_joining_repeats_until_nothing_joins_so_a_rerun_joins_nothing() -> None:
    """60° is too far from the theme alone; once the 50° item joined, the theme reaches it."""
    themes = {1: at(0)}
    first = assign(["a", "b"], at(50, 60), themes, min_size=4)
    assert (first.joins, first.passes) == ({1: ("a", "b")}, 2)

    grown = {1: at(0, 50, 60)}
    assert assign(["c"], at(170), grown).joins == {}  # the next run: what is left stays left
    assert first.centroids[1] == pytest.approx(centroid(np.array(grown[1])).tolist())


def test_a_tight_new_group_is_judged_as_a_whole_and_stays_together() -> None:
    """The live injection (offline mode, ~12 items): item by item, its closest members would be absorbed by
    a nearby theme; as a group it is too far, so none joins and `group_new_themes` makes it a new theme."""
    offline = at(45, 55, 60, 65)  # 45° alone would join (0.293); the group's mean distance is 0.449
    result = assign(["o1", "o2", "o3", "o4"], offline, ANDROID_THEME, min_size=4)
    assert result.joins == {}


def test_a_new_group_close_to_a_theme_joins_it_whole() -> None:
    result = assign(["n1", "n2", "n3", "n4"], at(20, 25, 30, 35), ANDROID_THEME, min_size=4)
    assert result.joins == {1: ("n1", "n2", "n3", "n4")}


def test_joining_does_not_depend_on_the_input_order() -> None:
    ids = ["a", "b", "c", "d", "e"]
    vecs = at(10, 50, 60, 100, 170)
    themes = {1: at(0, 5), 2: at(90, 95)}
    reference = assign(ids, vecs, themes, min_size=4)
    order = list(range(len(ids)))
    for seed in range(5):
        random.Random(seed).shuffle(order)
        assert assign([ids[k] for k in order], [vecs[k] for k in order], themes, min_size=4) == reference


def test_nothing_joins_without_themes_or_items() -> None:
    assert assign(["x"], at(0), {}) == Assignment(joins={}, centroids={}, passes=0)
    assert assign([], [], ANDROID_THEME) == Assignment(joins={}, centroids={}, passes=0)


def test_joining_refuses_what_clustering_refuses() -> None:
    with pytest.raises(ValueError, match="duplicate ids"):
        assign(["a", "a"], at(0, 0), ANDROID_THEME)
