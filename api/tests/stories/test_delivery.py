"""How an approved story leaves René (TV.1 S2, review D5, D11, owner decisions 11 and 14): the Plane payload
built by code (labels, priority, parent, « Pourquoi », no customer quote), the idempotent push, the export,
offline (`tests/stories_fakes.FakePlane`)."""

import asyncio
from typing import Any

import pytest

from app.connectors.plane import NewWorkItem, PlaneConflict, PlaneError, Project, WorkItem
from app.prioritization.rules.scoring import MoSCoW
from app.stories.basis.model import BacklogLink
from app.stories.delivery.export import export_story
from app.stories.delivery.plane import feedback_links, feedback_url, plane_payload, preview, push
from app.stories.delivery.render import to_html, to_markdown
from app.stories.model import NeedRef
from tests.stories.support.fakes import NOW, PROJECT, FakePlane, MemoryExports
from tests.stories.support.review import story

STATEMENT = "Exporter le Gantt complet en PDF A3 pour le point client"
QUOTE = "Il nous faut le Gantt complet en PDF, en A3"
PROBLEM = "Les cheffes de projet refont le planning à la main."
TARGET = story(
    evidence_ids=["12", "11"],
    evidence_needs=[NeedRef(feedback_id=12, position=0), NeedRef(feedback_id=11, position=1)],
    problem=PROBLEM,
    module="gantt",
)


def payload(
    category: MoSCoW | None = "should", parent: BacklogLink | None = None, **changes: Any
) -> NewWorkItem:
    return plane_payload(
        5,
        TARGET.model_copy(update=changes),
        None,
        category=category,
        parent=parent,
        feedback_links=feedback_links(TARGET, "http://rene.test/"),
        statements=[STATEMENT],
    )


@pytest.mark.parametrize(
    ("category", "priority"),
    [("must", "high"), ("should", "medium"), ("could", "low"), ("wont", "none"), (None, "none")],
)
def test_the_priority_comes_from_the_moscow_category(category: MoSCoW | None, priority: str) -> None:
    assert payload(category).priority == priority


def test_the_labels_are_rene_and_the_module_and_no_module_leaves_rene_alone() -> None:
    assert payload().labels == ["rené", "gantt"]
    assert payload(module=None).labels == ["rené"]


def test_a_matched_request_gives_the_work_item_as_parent() -> None:
    item = payload(parent=BacklogLink(work_item_id="wi-7", ref="CAD-7"))
    assert item.parent == "wi-7"
    assert preview(item, BacklogLink(work_item_id="wi-7", ref="CAD-7")).parent_ref == "CAD-7"
    assert payload().parent is None


def test_the_description_says_why_with_links_and_never_a_quote() -> None:
    item = payload()
    html = item.description_html
    assert (item.external_source, item.external_id, item.name) == ("po-copilot", "story-5", TARGET.title)
    assert "<h3>Pourquoi</h3>" in html and f"Problème traité : {PROBLEM}" in html
    assert f"<li>{STATEMENT}</li>" in html
    assert '<a href="http://rene.test/demandes?feedback=12">FB-12</a>' in html
    assert "Preuves : 2 retours clients" in html
    assert QUOTE not in html


def test_model_text_and_links_are_escaped() -> None:
    sneaky = TARGET.model_copy(update={"problem": "<script>x</script>"})
    html = to_html(sneaky, None, None)
    assert "<script>" not in html
    item = plane_payload(
        1, sneaky, None, category=None, parent=None, feedback_links={"FB-12": 'x" onclick="y'}, statements=[]
    )
    assert "<script>" not in item.description_html and 'onclick="y"' not in item.description_html


def test_without_a_public_address_the_keys_have_no_link() -> None:
    assert feedback_url(None, 12) is None and feedback_links(TARGET, None) == {}
    html = plane_payload(
        1, TARGET, None, category=None, parent=None, feedback_links={}, statements=[]
    ).description_html
    assert "FB-12, FB-11" in html and "<a " not in html


def test_the_export_keeps_the_evidence_line_and_the_plane_reference() -> None:
    exports = MemoryExports()
    key = asyncio.run(export_story(exports, 5, TARGET, None, "CAD-31"))
    assert key == "exports/stories/story-5.md"
    text = exports.files[key].decode()
    assert text == to_markdown(TARGET) + "\nPlane : CAD-31\n"


# ── The push ────────────────────────────────────────────────────────────────────────────────────────


def test_a_push_creates_the_labels_once_and_sends_their_ids() -> None:
    plane = FakePlane()

    async def go() -> None:
        await push(plane, "CAD", 5, payload())
        await push(plane, "CAD", 6, payload().model_copy(update={"external_id": "story-6"}))

    asyncio.run(go())
    assert [(label.id, label.name) for label in plane.label_rows] == [("lb-1", "rené"), ("lb-2", "gantt")]
    assert [item.labels for item in plane.created] == [["lb-1", "lb-2"], ["lb-1", "lb-2"]]


def test_a_push_finds_an_item_already_created_rather_than_creating_another() -> None:
    plane = FakePlane()
    first = asyncio.run(push(plane, "CAD", 5, payload()))
    again = asyncio.run(push(plane, "CAD", 5, payload()))
    assert again.id == first.id and len(plane.created) == 1


class Racing(FakePlane):
    """Another push created the item between our lookup and our create: Plane answers 409."""

    async def find_work_item(self, project_id: str, source: str, external_id: str) -> WorkItem | None:
        if not self.items:
            self.items.append(
                WorkItem(
                    id="wi-raced",
                    project=PROJECT.id,
                    sequence_id=40,
                    name="raced",
                    external_source=source,
                    external_id=external_id,
                    created_at=NOW,
                )
            )
            return None
        return await super().find_work_item(project_id, source, external_id)


def test_a_409_answers_the_existing_item() -> None:
    plane = Racing()
    item = asyncio.run(push(plane, "CAD", 5, payload()))
    assert item.id == "wi-raced" and plane.created == []


class Unreadable(FakePlane):
    async def find_work_item(self, project_id: str, source: str, external_id: str) -> WorkItem | None:
        return None

    async def create_work_item(self, project_id: str, item: NewWorkItem) -> WorkItem:
        raise PlaneConflict("external id taken", existing_id="wi-x")


def test_a_409_whose_item_cannot_be_read_yet_is_a_retryable_failure() -> None:
    with pytest.raises(PlaneError, match="cannot be read yet"):
        asyncio.run(push(Unreadable(), "CAD", 5, payload()))


class NoProject(FakePlane):
    async def projects(self) -> list[Project]:
        return []


def test_a_missing_project_is_a_plane_error_a_retry_can_get_past() -> None:
    with pytest.raises(PlaneError, match="make seed"):
        asyncio.run(push(NoProject(), "CAD", 5, payload()))
