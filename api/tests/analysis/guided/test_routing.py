"""Step 2 of the two-step analysis (ADR-127, board 4): one route per need, pure (`guided/routing.py`)."""

import pytest
from pydantic import ValidationError

from app.analysis.guided.routing import (
    Drafted,
    NeedRoute,
    Route,
    RouteChoice,
    RouteRefused,
    choose,
    nearest,
    new_requests,
    routes_of,
)
from app.analysis.requests.model import OpenNeed, WrittenRequest
from app.analysis.requests.place import Placement
from app.analysis.requests.store import SavedRequest
from app.analysis.requests.write import Writing


def open_need(id: int, vector: list[float], kind: str = "feature", *, suspicious: bool = False) -> OpenNeed:
    return OpenNeed(
        id=id,
        feedback_id=931,
        position=id - 1,
        kind=kind,  # type: ignore[arg-type]
        statement=f"besoin {id}",
        quotes=(),
        module=None,
        vector=vector,
        suspicious=suspicious,
        account_id="acct",
    )


def saved(id: int, *vectors: list[float], kind: str = "feature") -> SavedRequest:
    return SavedRequest(
        id=id, kind=kind, title=f"REQ {id}", description="", need_vectors=vectors, checked=True
    )


def written(*need_ids: int, kind: str = "feature", title: str = "Alerter avant le quota") -> WrittenRequest:
    return WrittenRequest(
        key=f"{kind}-{need_ids[0]}",
        kind=kind,  # type: ignore[arg-type]
        title=title,
        description="Les clients veulent être alertés.",
        need_ids=need_ids,
        centroid=[1.0, 0.0, 0.0],
    )


ONE, TWO, THREE = open_need(1, [1.0, 0.0, 0.0]), open_need(2, [0.0, 1.0, 0.0]), open_need(3, [0.7, 0.7, 0.0])
WORDS = {1: ("besoin 1", "feature"), 2: ("besoin 2", "feature"), 3: ("besoin 3", "feature")}


def placement() -> Placement:
    """Need 1 joins REQ-306, need 3 gets a new request René wrote, need 2 is flagged, nothing written."""
    flagged = open_need(2, [0.0, 1.0, 0.0], suspicious=True)
    return Placement(
        needs=(ONE, flagged, THREE),
        joins={306: (1,)},
        writing=Writing(written=(written(3),)),
    )


def test_the_nearest_request_is_the_closest_of_the_need_s_kind_by_mean_similarity() -> None:
    requests = [
        saved(306, [1.0, 0.0, 0.0], [0.9, 0.1, 0.0]),
        saved(305, [0.0, 1.0, 0.0]),
        saved(361, [1.0, 0.0, 0.0], kind="bug"),  # the closest, but a bug: never a feature's
    ]
    assert nearest([ONE, TWO, THREE], requests) == {1: 306, 2: 305, 3: 306}
    assert nearest([open_need(4, [1.0, 0.0, 0.0], "bug")], requests[:2]) == {}  # no bug request at all


def test_rene_routes_each_need_in_reading_order_join_new_or_later_with_his_why() -> None:
    routes = routes_of(placement(), near={1: 306, 2: 305, 3: 306}, positions={1: 0, 2: 1, 3: 2})
    assert [(r.need, r.n, r.near) for r in routes] == [(1, 1, 306), (2, 2, 305), (3, 3, 306)]
    assert routes[0].suggested == Route(to="request", request=306)
    assert routes[1].suggested == Route(to="later", why="flagged")  # rule 11: nothing written from its words
    assert routes[2].suggested == Route(to="new", kind="feature", title="Alerter avant le quota", draft=0)
    assert all(r.chosen is None and r.by_rene for r in routes)


def test_a_need_left_unwritten_waits_for_want_of_a_close_request() -> None:
    routes = routes_of(Placement(needs=(ONE,)), near={}, positions={1: 0})
    assert routes[0].suggested == Route(to="later", why="no_request") and routes[0].near is None


def routes() -> list[NeedRoute]:
    return routes_of(placement(), near={1: 306, 2: 305, 3: 306}, positions={1: 0, 2: 1, 3: 2})


def test_the_po_s_choice_is_kept_beside_rene_s_and_cleared_when_it_is_his_again() -> None:
    chosen = choose(routes(), RouteChoice(need=1, to="later"), WORDS)
    assert chosen[0].chosen == Route(to="later") and chosen[0].final == Route(to="later")
    assert chosen[0].suggested == Route(to="request", request=306)  # René's stays shown
    back = choose(chosen, RouteChoice(need=1, to="request", request=306), WORDS)
    assert back[0].chosen is None and back[0].by_rene


def test_another_request_found_with_the_mention_search_is_the_po_s() -> None:
    chosen = choose(routes(), RouteChoice(need=3, to="request", request=372), WORDS)
    assert chosen[2].final == Route(to="request", request=372) and not chosen[2].by_rene


def test_a_new_request_takes_rene_s_draft_or_the_need_s_own_words() -> None:
    joined = choose(routes(), RouteChoice(need=1, to="new"), WORDS)  # René wrote none for need 1
    assert joined[0].final == Route(to="new", kind="feature", title="besoin 1")
    typed = choose(
        routes(), RouteChoice(need=3, to="new", title="Alerter l'administrateur avant le quota"), WORDS
    )
    assert typed[2].final.draft == 0 and typed[2].final.title == "Alerter l'administrateur avant le quota"
    as_bug = choose(routes(), RouteChoice(need=3, to="new", kind="bug"), WORDS)
    assert as_bug[2].final.draft is None and as_bug[2].final.kind == "bug"  # it leaves René's feature draft


def test_rene_s_own_later_keeps_his_why_when_the_po_picks_it_back() -> None:
    moved = choose(routes(), RouteChoice(need=2, to="excluded"), WORDS)
    back = choose(moved, RouteChoice(need=2, to="later"), WORDS)
    assert back[1].chosen is None and back[1].final.why == "flagged"


def test_a_choice_for_a_need_the_card_does_not_route_is_refused() -> None:
    with pytest.raises(RouteRefused):
        choose(routes(), RouteChoice(need=9, to="later"), WORDS)


def test_a_choice_carries_only_what_its_destination_takes() -> None:
    with pytest.raises(ValidationError):
        RouteChoice(need=1, to="request")  # which request?
    with pytest.raises(ValidationError):
        RouteChoice(need=1, to="later", title="Un titre")
    with pytest.raises(ValidationError):
        Route(to="later", request=306)


def test_valider_creates_rene_s_drafts_for_the_needs_that_kept_them_then_the_po_s_own() -> None:
    drafted = [Drafted(kind="feature", title="Alerter avant le quota", description="d", needs=(3,))]
    plan = choose(routes(), RouteChoice(need=1, to="new", title="Voir la consommation", theme=156), WORDS)
    made = new_requests(plan, drafted)
    assert [(m.needs, m.title, m.draft, m.own, m.theme) for m in made] == [
        ((3,), "Alerter avant le quota", 0, None, None),
        ((1,), "Voir la consommation", None, None, 156),
    ]
    typed = choose(routes(), RouteChoice(need=3, to="new", title="Alerter l'administrateur"), WORDS)
    (made_one,) = new_requests(typed, drafted)
    assert (made_one.title, made_one.own) == ("Alerter avant le quota", "Alerter l'administrateur")
    assert new_requests(choose(routes(), RouteChoice(need=3, to="later"), WORDS), drafted) == []
