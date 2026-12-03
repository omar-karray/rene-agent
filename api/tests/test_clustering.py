"""Theme clustering (T4.2): deterministic average-linkage on cosine distance, pure code (hard rule 1)."""

import random

import numpy as np
import pytest

from app.core.embeddings import FakeEmbedder
from app.domain.clustering import (
    DISTANCE_THRESHOLD,
    MIN_SIZE,
    Clustering,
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
    assert (DISTANCE_THRESHOLD, MIN_SIZE) == (0.41, 4)  # change only with a new measurement (ADR-032)
    ids, vecs = dataset()
    assert cluster(ids, vecs) == cluster(ids, vecs, threshold=0.41, min_size=4)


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
