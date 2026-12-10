"""The partition check of a `RequestPlan` (plan §13): every bucket in exactly one request, no unknown key.
The check that would have kept SMS apart from the notification filters, and Asana's attachments from Drive.
Pure."""

import pytest

from app.analysis.requests.model import PlannedRequest, RequestPlan, partition_problems

KEYS = ("B1", "B2", "B3")


def plan(*buckets: list[str]) -> RequestPlan:
    return RequestPlan(
        requests=[
            PlannedRequest(
                title=f"Demande {n}", description="Ce que les clients demandent, en deux phrases.", buckets=b
            )
            for n, b in enumerate(buckets, start=1)
        ]
    )


def test_a_partition_has_no_problem() -> None:
    assert partition_problems(plan(["B1", "B3"], ["B2"]), KEYS) == []
    assert partition_problems(plan(["B1", "B2", "B3"]), KEYS) == []


def test_a_bucket_left_out_is_named() -> None:
    assert partition_problems(plan(["B1"], ["B3"]), KEYS) == [
        "paquets absents de toute demande : B2 (chaque paquet doit être dans une demande)"
    ]


def test_a_bucket_in_two_requests_is_named() -> None:
    assert partition_problems(plan(["B1", "B2"], ["B2", "B3"]), KEYS) == [
        "paquets dans plusieurs demandes : B2 (chaque paquet dans une seule demande)"
    ]


def test_a_bucket_listed_twice_in_one_request_counts_as_doubled() -> None:
    assert partition_problems(plan(["B1", "B1", "B2", "B3"]), KEYS) == [
        "paquets dans plusieurs demandes : B1 (chaque paquet dans une seule demande)"
    ]


def test_an_unknown_key_is_named_and_the_problems_come_in_one_order() -> None:
    problems = partition_problems(plan(["B3", "B9"], ["B3", "b1"]), KEYS)
    assert problems == [
        "paquets absents de toute demande : B1, B2 (chaque paquet doit être dans une demande)",
        "paquets dans plusieurs demandes : B3 (chaque paquet dans une seule demande)",
        "clés inconnues : B9, b1 (les seules clés sont B1, B2, B3)",
    ]


def test_one_bucket_allows_one_request_only() -> None:
    # a second request must list a key too: B1 again (doubled) or an unknown one
    assert partition_problems(plan(["B1"], ["B1"]), ("B1",)) != []
    assert partition_problems(plan(["B1"]), ("B1",)) == []


def test_keys_are_compared_as_given_after_trimming() -> None:
    assert partition_problems(plan([" B1 ", "B2"], ["B3"]), KEYS) == []


@pytest.mark.parametrize("keys", [(), ("B1", "B1")])
def test_the_buckets_must_be_distinct_and_at_least_one(keys: tuple[str, ...]) -> None:
    with pytest.raises(ValueError):
        partition_problems(plan(["B1"]), keys)
