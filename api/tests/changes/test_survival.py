"""The PO's decisions survive « Reset analysis » and the next analysis (ADR-065), offline: the real analysis
graph (`pipeline.GRAPH`, requests then themes) on the in-memory stores and a scripted model, the real
`Changes` service on the same rows.

The world, needs as points on a circle (`at(degrees)`, as in `tests/analysis/themes/test_graph.py`):
- 0°: two feature needs (1, 2) and a bug (3), one theme of two requests;
- 120°: two feature needs (4, 5) and a bug (6), a second theme;
- 240°: two feature needs (7, 8), a lone request; 300°: two more (9, 10), a lone request nobody touches.

The PO renames the 120° request, merges the 240° one into the 0° one, moves the 120° bug into the 0° theme,
says the 0° bug is « Pas une demande », and places need 4 into the 0° request. A reset at the default level,
then an analysis: each decision holds. With « Also forget the PO's decisions » ticked, they are gone.
"""

from typing import Any

import pytest

from app.analysis.graphs import pipeline
from app.analysis.graphs.runner import run_analysis
from app.analysis.requests.model import OpenNeed
from app.changes.ops.delete import DeleteArgs
from app.changes.ops.merge import MergeArgs
from app.changes.ops.move import MoveArgs
from app.changes.ops.place import PlaceArgs
from app.changes.service import Changes
from app.domain.changes import Target
from tests.analysis.support.fakes import MemoryRequestStore, MemoryThemeStore
from tests.analysis.support.themes import Namer, context, feedback_vectors, need
from tests.changes.support.fakes import MemoryChangeStore

pytestmark = pytest.mark.anyio

PO_TITLE = "Jours fériés dans le planning"


def needs() -> list[OpenNeed]:
    return [
        need(1, 10, 0, None),
        need(2, 11, 2, None),
        need(3, 12, 3, None, kind="bug"),
        need(4, 13, 120, None),
        need(5, 14, 122, None),
        need(6, 15, 123, None, kind="bug"),
        need(7, 16, 240, None),
        need(8, 17, 242, None),
        need(9, 18, 300, None),
        need(10, 19, 302, None),
    ]


class World:
    """The rows both the analysis and the PO's changes write, and the run that writes them."""

    def __init__(self) -> None:
        self.requests = MemoryRequestStore(needs=needs())
        self.themes = MemoryThemeStore(self.requests, feedback_vectors(self.requests))
        self.store = MemoryChangeStore(requests=self.requests, themes=self.themes)
        self.changes = Changes(self.store)

    async def analyse(self) -> None:
        report = await run_analysis(context(self.requests, Namer(), themes=self.themes), pipeline.GRAPH)
        assert report.stopped is None

    def holding(self, need_id: int) -> int | None:
        """The request that holds the need now."""
        return next(n.request_id for n in self.requests.needs if n.id == need_id)

    def ids(self) -> set[int]:
        return {r.id for r in self.requests.rows}


async def decided() -> tuple[World, dict[str, Any]]:
    """The first analysis, then the PO's five decisions; returns the ids they name."""
    world = World()
    await world.analyse()
    at = {name: world.holding(n) for name, n in (("pdf", 1), ("pdf bug", 3), ("holiday", 4))}
    at |= {name: world.holding(n) for name, n in (("holiday bug", 6), ("lone", 7), ("untouched", 9))}
    assert len(set(at.values())) == 6 and None not in at.values()  # six requests, one per group
    themes = world.themes.theme_of
    assert themes[at["pdf"]] == themes[at["pdf bug"]] != themes[at["holiday"]] == themes[at["holiday bug"]]
    at["pdf theme"] = themes[at["pdf"]]

    changes = world.changes
    await changes.rename_now(Target("request", at["holiday"]), PO_TITLE)
    await changes.apply_now(MergeArgs(absorbed=at["lone"], into=at["pdf"]))
    await changes.apply_now(MoveArgs(request=at["holiday bug"], theme=at["pdf theme"]))
    await changes.apply_now(DeleteArgs(request=at["pdf bug"]))
    await changes.apply_now(PlaceArgs(need=4, request=at["pdf"]))
    assert len(world.store.entries) == 5
    return world, at


async def test_every_decision_holds_after_a_reset_and_the_next_analysis() -> None:
    world, at = await decided()
    world.store.reset()
    await world.analyse()

    rows = {r.id: r for r in world.requests.rows}
    assert rows[at["holiday"]].po_title == PO_TITLE  # rename: the request and her title stay
    assert at["lone"] not in rows  # merge: the absorbed request never comes back…
    assert world.holding(7) == world.holding(8) == at["pdf"]  # …its needs stay in the survivor
    assert world.themes.theme_of[at["holiday bug"]] == at["pdf theme"]  # move: in the theme she chose
    assert world.themes.row(at["pdf theme"]).label  # which stays
    assert at["pdf bug"] not in rows and world.holding(3) is None  # « Pas une demande »: set aside…
    assert 3 in world.requests.excluded  # …and never grouped again
    assert world.holding(4) == at["pdf"]  # place: the need stays where she put it
    assert world.holding(5) == at["holiday"]
    # What she never touched is the analysis's again: deleted, then written anew with a new id.
    assert at["untouched"] not in rows
    assert world.holding(9) == world.holding(10) and world.holding(9) in rows
    # Her history is still there to read.
    assert [h.operation for h in await world.changes.history(Target("request", at["pdf"]))] == [
        "place",
        "merge",
    ]


async def test_a_reset_that_forgets_the_pos_decisions_lets_the_analysis_regroup_everything() -> None:
    world, at = await decided()
    world.store.reset(forget_po=True)
    assert world.ids() == set() and world.themes.rows == [] and world.requests.excluded == set()
    await world.analyse()

    assert all(r.po_title is None and r.po_kept_at is None for r in world.requests.rows)
    assert world.ids().isdisjoint(at.values())  # new rows, new ids
    assert world.holding(3) is not None  # the bug is a request again
    assert world.holding(7) == world.holding(8) != world.holding(1)  # the 240° needs apart again
    assert world.holding(4) == world.holding(5) != world.holding(1)  # need 4 back with its neighbours
