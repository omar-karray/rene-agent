"""Open needs → saved requests and new groups, by code (plan §13): `clustering.assign` then
`cluster(min_size=1)` per kind family, deterministic, a group of one allowed; a low-cohesion group shown in
buckets. Pure, offline.

Vectors are points on a circle, `at(degrees)`: the cosine distance between two needs is 1 - cos(angle), so a
test reads its geometry. At the thresholds used here (0.3 = about 45°) needs 10° apart group, 90° never."""

import math
import random

from app.analysis.requests.group import attach, buckets_of, new_groups
from app.analysis.requests.model import NeedGroup, OpenNeed
from app.analysis.requests.store import SavedRequest
from app.core.embeddings import Vector
from app.domain.vocabulary import NeedKind

DISTANCE = 0.3


def at(degrees: float) -> Vector:
    return [math.cos(math.radians(degrees)), math.sin(math.radians(degrees)), 0.0]


def need(
    id: int,
    degrees: float,
    kind: NeedKind = "feature",
    statement: str | None = None,
    *,
    suspicious: bool = False,
) -> OpenNeed:
    return OpenNeed(
        id=id,
        feedback_id=100 + id,
        position=0,
        kind=kind,
        statement=statement or f"besoin {id}",
        quotes=(f"citation {id}",),
        module=None,
        vector=at(degrees),
        suspicious=suspicious,
        account_id=f"acct-{id}",
    )


def saved(id: int, kind: str, *degrees: float) -> SavedRequest:
    return SavedRequest(
        id=id,
        kind=kind,
        title=f"Demande {id}",
        description="Une demande déjà enregistrée.",
        need_vectors=tuple(at(d) for d in degrees),
        checked=True,
    )


def ids(group: NeedGroup) -> list[int]:
    return [n.id for n in group.needs]


# ── New groups ──────────────────────────────────────────────────────────────────────────────────────


def test_close_needs_group_far_ones_stand_alone_and_a_bug_never_joins_a_feature() -> None:
    needs = [need(1, 0), need(2, 8), need(3, 90), need(4, 4, kind="bug"), need(5, 95)]
    groups = new_groups(needs, distance=DISTANCE)

    assert [(g.key, g.kind, ids(g)) for g in groups] == [
        ("feature-1", "feature", [1, 2]),
        ("feature-3", "feature", [3, 5]),
        ("bug-4", "bug", [4]),  # a group may be one need
    ]
    assert groups[0].cohesion > 0.99 and math.isclose(math.hypot(*groups[0].centroid), 1.0)


def test_grouping_is_the_same_in_any_input_order() -> None:
    needs = [need(i, d) for i, d in enumerate([0, 7, 12, 40, 47, 90, 160, 165], start=1)]
    first = new_groups(needs, distance=DISTANCE)
    for seed in range(5):
        shuffled = needs[:]
        random.Random(seed).shuffle(shuffled)
        assert new_groups(shuffled, distance=DISTANCE) == first


def test_groups_are_ordered_by_kind_then_size_then_lowest_need_id() -> None:
    needs = [need(10, 90), need(2, 0), need(3, 5), need(4, 10), need(9, 180, kind="bug"), need(11, 95)]
    assert [g.key for g in new_groups(needs, distance=DISTANCE)] == ["feature-2", "feature-10", "bug-9"]


def test_nothing_open_makes_no_group() -> None:
    assert new_groups([], distance=DISTANCE) == ()


# ── Attaching to saved requests ─────────────────────────────────────────────────────────────────────


def test_an_open_need_joins_the_saved_request_of_its_kind_it_is_close_to() -> None:
    requests = [saved(7, "feature", 0, 6), saved(8, "bug", 0), saved(9, "feature")]  # 9: no needs yet
    needs = [need(1, 3), need(2, 2, kind="bug"), need(3, 90), need(4, 1, kind="bug")]

    attachment = attach(needs, requests, similarity=1 - DISTANCE)

    assert attachment.joins == {7: (1,), 8: (2, 4)}
    assert [n.id for n in attachment.left] == [3]


def test_a_bug_never_joins_a_feature_request_and_far_needs_stay_open() -> None:
    attachment = attach([need(1, 0, kind="bug"), need(2, 80)], [saved(7, "feature", 0)], similarity=0.7)
    assert attachment.joins == {} and [n.id for n in attachment.left] == [1, 2]


def test_attaching_then_grouping_gives_the_requests_grouping_from_zero_would() -> None:
    """ADR-041's identity: a need arriving later joins the request its neighbours made."""
    a, b, c, far = need(1, 0), need(2, 10), need(3, 5), need(4, 90)
    from_zero = new_groups([a, b, c, far], distance=DISTANCE)

    first = new_groups([a, b, far], distance=DISTANCE)
    requests = [
        SavedRequest(n, "feature", f"Demande {n}", "Déjà là.", tuple(x.vector for x in g.needs), True)
        for n, g in enumerate(first, start=1)
    ]
    later = attach([c], requests, similarity=1 - DISTANCE)

    assert [ids(g) for g in from_zero] == [[1, 2, 3], [4]]
    assert later.joins == {1: (3,)} and later.left == ()


def test_attaching_is_the_same_in_any_input_order() -> None:
    requests = [saved(7, "feature", 0), saved(8, "feature", 45)]
    needs = [need(i, d) for i, d in enumerate([2, 20, 25, 43, 50, 120], start=1)]
    first = attach(needs, requests, similarity=1 - DISTANCE)
    assert attach(list(reversed(needs)), list(reversed(requests)), similarity=1 - DISTANCE) == first


# ── Buckets: what the model partitions ──────────────────────────────────────────────────────────────


def group_of(*needs: OpenNeed, cohesion: float) -> NeedGroup:
    return NeedGroup(
        key=f"feature-{needs[0].id}",
        kind="feature",
        needs=tuple(sorted(needs, key=lambda n: n.id)),
        centroid=at(0),
        cohesion=cohesion,
    )


def test_a_cohesive_group_is_one_bucket_of_its_distinct_statements_most_frequent_first() -> None:
    group = group_of(
        need(1, 0, statement="Notifications par SMS"),
        need(2, 1, statement="Recevoir un SMS"),
        need(3, 2, statement="notifications par sms."),  # the same statement as #1, written otherwise
        need(4, 3, statement="Texte d'un client signalé", suspicious=True),
        cohesion=0.95,
    )
    [bucket] = buckets_of(group, cohesion=0.85)
    assert bucket.key == "B1" and bucket.need_ids == (1, 2, 3)  # a flagged need is never shown
    assert bucket.statements == ("Notifications par SMS", "Recevoir un SMS")


def test_a_low_cohesion_group_is_split_into_buckets_of_near_identical_needs_keyed_by_lowest_id() -> None:
    group = group_of(
        need(5, 40, statement="Filtrer les notifications par type"),
        need(1, 0, statement="Notifications par SMS"),
        need(3, 42, statement="Filtres par type de notification"),
        need(2, 1, statement="Recevoir un SMS"),
        cohesion=0.80,
    )
    buckets = buckets_of(group, cohesion=0.85, distance=0.05)
    assert [(b.key, b.need_ids) for b in buckets] == [("B1", (1, 2)), ("B2", (3, 5))]


def test_buckets_are_bounded_by_widening_the_distance() -> None:
    needs = [need(i, i * 9) for i in range(1, 21)]  # 20 needs, 9° apart: 20 buckets at a tight distance
    buckets = buckets_of(group_of(*needs, cohesion=0.5), cohesion=0.85, distance=0.001, limit=4)
    assert 1 < len(buckets) <= 4
    assert sorted(i for b in buckets for i in b.need_ids) == list(range(1, 21))


def test_a_group_of_flagged_needs_only_has_no_bucket() -> None:
    assert buckets_of(group_of(need(1, 0, suspicious=True), cohesion=1.0)) == ()
