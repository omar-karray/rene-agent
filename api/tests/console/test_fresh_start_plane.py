"""The fresh start in Plane (`app/console/fresh_start/plane.py`): which items go, on the recorded Plane v1.5.1
shapes (`tests/fixtures/plane`), each given the external reference of the case."""

import json
from typing import Any

import pytest

from app.connectors.plane import Comment, IntakeItem, Project, WorkItem
from app.console.fresh_start import Refused
from app.console.fresh_start.plane import (
    MADE_IN_PLANE,
    PlaneState,
    SeedRefs,
    clear,
    kept_issue_ids,
    read_state,
    select,
)
from app.seed.load import EXTERNAL_SOURCE as SEED
from app.simulator.simulate import EXTERNAL_SOURCE as SIMULATION
from app.stories.delivery.plane import EXTERNAL_SOURCE as RENE
from tests.support import paths

pytestmark = pytest.mark.anyio

FIXTURES = paths.FIXTURES / "plane"
REFS = SeedRefs(
    backlog=frozenset({"BL-01", "BL-02"}),
    intake=frozenset({"FB-0101", "FB-0102"}),
    comments=frozenset({"FB-0201"}),
)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def recorded(name: str) -> dict[str, Any]:
    first: dict[str, Any] = json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))["results"][0]
    return first


def item(ident: str, source: str | None, external: str | None, parent: str | None = None) -> WorkItem:
    return WorkItem.model_validate(recorded("work_items_page")).model_copy(
        update={"id": ident, "external_source": source, "external_id": external, "parent": parent}
    )


def ticket(issue: str, source: str | None, external: str | None, status: int = -2) -> IntakeItem:
    base = IntakeItem.model_validate(recorded("intake_page"))
    detail = base.issue_detail.model_copy(
        update={"id": issue, "external_source": source, "external_id": external}
    )
    return base.model_copy(
        update={"id": f"row-{issue}", "issue": issue, "status": status, "issue_detail": detail}
    )


def comment(ident: str, on: str, source: str | None, external: str | None) -> Comment:
    return Comment.model_validate(recorded("comments_page")).model_copy(
        update={"id": ident, "issue": on, "external_source": source, "external_id": external}
    )


BACKLOG = item("w-bl01", SEED, "BL-01")
ACCEPTED_SEED = item("w-fb0102", SEED, "FB-0102")  # a seed ticket someone accepted: a work item now
STORY = item("w-story", RENE, "story-12", parent="w-bl01")
BUG = item("w-bug", RENE, "bug-3")
SAMPLE = item("w-sim", SIMULATION, "SIM-GANTT-01")
BY_HAND = item("w-hand", None, None)
OLD_SEED = item("w-bl99", SEED, "BL-99")  # the seed's handle, but no id of this dataset

WORK_ITEMS = [BACKLOG, ACCEPTED_SEED, STORY, BUG, SAMPLE, BY_HAND, OLD_SEED]
TICKETS = [
    ticket("w-fb0101", SEED, "FB-0101"),
    ticket("w-fb0102", SEED, "FB-0102", status=1),
    ticket("w-simt", SIMULATION, "SIM-EXPORT-02"),
    ticket("w-handt", None, None, status=-1),
]
COMMENTS = {
    "w-bl01": [
        comment("c-seed", "w-bl01", SEED, "FB-0201"),
        comment("c-rene", "w-bl01", RENE, "story-12"),
        comment("c-hand", "w-bl01", None, None),
    ],
    "w-fb0101": [comment("c-on-ticket", "w-fb0101", None, None)],
}


def state(**changes: Any) -> PlaneState:
    return PlaneState(
        project_id="p1",
        work_items=changes.get("work_items", WORK_ITEMS),
        intake=changes.get("intake", TICKETS),
        comments=changes.get("comments", COMMENTS),
    )


def test_the_seeds_items_stay_and_everything_else_goes() -> None:
    chosen = select(state(), REFS)
    assert [w.id for w in chosen.kept_items] == ["w-bl01", "w-fb0102"]
    assert [w.id for w in chosen.deleted_items] == ["w-story", "w-bug", "w-sim", "w-hand", "w-bl99"]
    assert [t.issue for t in chosen.kept_tickets] == ["w-fb0101", "w-fb0102"]
    assert [t.issue for t in chosen.deleted_tickets] == ["w-simt", "w-handt"]
    assert chosen.kept_comments == 1
    assert [c.id for c in chosen.deleted_comments] == ["c-rene", "c-hand", "c-on-ticket"]
    assert chosen.blocked == ()


def test_the_deleted_items_are_counted_by_who_made_them() -> None:
    assert select(state(), REFS).deleted_by_source() == {RENE: 2, SEED: 1, SIMULATION: 1, MADE_IN_PLANE: 1}


def test_comments_are_read_under_the_kept_items_and_tickets_once_each() -> None:
    assert kept_issue_ids(WORK_ITEMS, TICKETS, REFS) == ["w-bl01", "w-fb0102", "w-fb0101"]


def test_a_deleted_parent_of_a_seed_item_blocks_the_fresh_start() -> None:
    """Plane deletes the children with their parent: the seed's item would go too."""
    child = item("w-bl02", SEED, "BL-02", parent="w-hand")
    chosen = select(state(work_items=[*WORK_ITEMS, child]), REFS)
    assert len(chosen.blocked) == 1
    assert "BL-02" in chosen.blocked[0] and MADE_IN_PLANE in chosen.blocked[0]


class FakePlane:
    """Records the deletions in order; answers what Plane would (404: already gone)."""

    def __init__(self, gone: set[str] | None = None, project: Project | None = None) -> None:
        self.calls: list[str] = []
        self.gone = gone or set()
        self.project = project

    async def delete_intake_item(self, project_id: str, issue_id: str) -> bool:
        self.calls.append(f"intake {issue_id}")
        self.gone.add(issue_id)
        return True

    async def delete_work_item(self, project_id: str, item_id: str) -> bool:
        self.calls.append(f"work item {item_id}")
        return item_id not in self.gone

    async def delete_comment(self, project_id: str, item_id: str, comment_id: str) -> bool:
        self.calls.append(f"comment {comment_id}")
        return True

    async def projects(self) -> list[Project]:
        return [self.project] if self.project else []


async def test_tickets_go_first_then_work_items_then_comments() -> None:
    """A deleted ticket takes its work item with it unless it was accepted: the work items come after, and
    one already gone answers 404 (not counted)."""
    plane = FakePlane()
    chosen = select(state(work_items=[*WORK_ITEMS, item("w-simt", SIMULATION, "SIM-EXPORT-02")]), REFS)
    done = await clear(plane, chosen)  # type: ignore[arg-type]  # the fake has the calls clear makes
    kinds = [c.split(" ")[0] for c in plane.calls]
    assert kinds == sorted(kinds, key=["intake", "work", "comment"].index)
    assert (done.tickets, done.work_items, done.comments) == (2, 5, 3)  # w-simt went with its ticket


async def test_a_blocked_selection_writes_nothing() -> None:
    plane = FakePlane()
    chosen = select(state(work_items=[*WORK_ITEMS, item("w-bl02", SEED, "BL-02", parent="w-bug")]), REFS)
    with pytest.raises(Refused):
        await clear(plane, chosen)  # type: ignore[arg-type]
    assert plane.calls == []


async def test_no_project_yet_is_nothing_to_delete() -> None:
    assert await read_state(FakePlane(), "CAD", REFS) is None  # type: ignore[arg-type]
