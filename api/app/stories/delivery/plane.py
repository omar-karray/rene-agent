"""The Plane work item of an approved story, built by code (S2; review D5, D6, D11, owner decisions 11 and
14).

- **Payload** (`plane_payload`): the title; the description rendered by `render.to_html` with a « Pourquoi »
  section (the problem, the needs' statements, the FB keys linking back to René; no customer quote, decision
  14); labels `rené` and the story's module (the cited needs' majority module, a canon id such as `gantt`,
  as the backlog's own labels are written); priority from the request's MoSCoW category (`PRIORITY_OF`);
  `external_source = po-copilot`, `external_id = story-<id>`; the parent work item when the request matched
  one (D5). The PO sees exactly this before approving (`preview`).
- **Push** (`push`), idempotent as in v1: the item is looked up by its external id first, and Plane's 409 to a
  racing create is answered by looking it up again, so one story is one work item, even when a retry runs the
  node again. Labels are found or created by name. Every failure is a `PlaneError`, the caller's to record as
  `push_error` (D6): a missing project too, since `make seed` creates it and a retry then succeeds.
"""

from collections.abc import Mapping, Sequence
from typing import Protocol
from urllib.parse import quote

from app.connectors.plane import Label, NewWorkItem, PlaneConflict, PlaneError, Priority, Project, WorkItem
from app.domain.keys import format_key
from app.prioritization.rules.scoring import MoSCoW
from app.stories.basis.model import BacklogLink
from app.stories.delivery.render import FeedbackLink, Why, to_html
from app.stories.estimation.scale import Estimate
from app.stories.model import UserStory
from app.stories.views import PlanePreview

EXTERNAL_SOURCE = "po-copilot"
RENE_LABEL = "rené"
# Colours of the labels the push creates when Plane has none of that name: René's violet, a neutral grey.
RENE_COLOR, MODULE_COLOR = "#9f8fef", "#8590a2"
# Decision 14: a Must is high, a Should medium, a Could low; Won't, or no plan yet, sets none.
PRIORITY_OF: Mapping[MoSCoW, Priority] = {"must": "high", "should": "medium", "could": "low", "wont": "none"}
FEEDBACK_PAGE = "{web}/demandes?feedback={id}"  # the feedback panel over Demandes (`feedback-sheet.tsx`)


class PlanePort(Protocol):
    """What the push needs from `PlaneClient` (faked in the tests)."""

    async def projects(self) -> list[Project]: ...

    async def labels(self, project_id: str) -> list[Label]: ...

    async def create_label(self, project_id: str, name: str, color: str) -> Label: ...

    async def find_work_item(
        self, project_id: str, external_source: str, external_id: str
    ) -> WorkItem | None: ...

    async def create_work_item(self, project_id: str, item: NewWorkItem) -> WorkItem: ...


def external_id(story_id: int) -> str:
    return f"story-{story_id}"


def feedback_url(web: str | None, feedback_id: int) -> str | None:
    """A feedback's page in René, on the product's public address; None when none is configured."""
    if not web:
        return None
    return FEEDBACK_PAGE.format(web=web.rstrip("/"), id=quote(str(feedback_id), safe=""))


def feedback_links(story: UserStory, web: str | None) -> dict[str, str]:
    """FB key → its page in René, for each feedback the story rests on."""
    links = {format_key("feedback", int(i)): feedback_url(web, int(i)) for i in story.evidence_ids}
    return {key: url for key, url in links.items() if url is not None}


def plane_payload(
    story_id: int,
    story: UserStory,
    estimate: Estimate | None,
    *,
    category: MoSCoW | None,
    parent: BacklogLink | None,
    feedback_links: dict[str, str],
    statements: Sequence[str] = (),
    points: int | None = None,
) -> NewWorkItem:
    """The work item as code builds it (labels as names: `push` resolves them to Plane ids).
    `feedback_links`: FB key → its page in René, for the « Pourquoi » section; `statements`: the cited
    needs, in René's words; `points`: the PO's (ADR-127), said before René's estimate."""
    keys = [format_key("feedback", int(i)) for i in story.evidence_ids]
    why = Why(
        problem=story.problem,
        statements=tuple(" ".join(s.split()) for s in statements if s.strip()),
        feedback=tuple(FeedbackLink(key=key, url=feedback_links.get(key)) for key in keys),
    )
    labels = [RENE_LABEL] + ([story.module] if story.module and story.module != RENE_LABEL else [])
    return NewWorkItem(
        name=story.title,
        description_html=to_html(story, estimate, why, points=points),
        priority=PRIORITY_OF[category] if category is not None else "none",
        labels=labels,
        parent=parent.work_item_id if parent is not None else None,
        external_source=EXTERNAL_SOURCE,
        external_id=external_id(story_id),
    )


def preview(item: NewWorkItem, parent: BacklogLink | None) -> PlanePreview:
    """What the PO sees before « Valider et envoyer dans Plane »: the payload itself, labels by name."""
    return PlanePreview(
        name=item.name,
        description_html=item.description_html,
        labels=list(item.labels),
        priority=item.priority,
        parent_ref=parent.ref if parent is not None else None,
        external_id=item.external_id or "",
    )


async def _project(plane: PlanePort, identifier: str) -> Project:
    project = next((p for p in await plane.projects() if p.identifier == identifier), None)
    if project is None:
        raise PlaneError(f"Plane project {identifier} not found (make seed creates it)")
    return project


async def _label_ids(plane: PlanePort, project_id: str, names: Sequence[str]) -> list[str]:
    """Plane's id of each label, created when Plane has none of that name."""
    ids = {label.name: label.id for label in await plane.labels(project_id)}
    for name in names:
        if name not in ids:
            color = RENE_COLOR if name == RENE_LABEL else MODULE_COLOR
            ids[name] = (await plane.create_label(project_id, name, color)).id
    return [ids[name] for name in names]


async def push(plane: PlanePort, project: str, story_id: int, item: NewWorkItem) -> WorkItem:
    """The story's work item, created once (lookup, then create, 409 → the existing one). `PlaneError` on
    any failure: nothing is half-done, since the create is the only write besides missing labels."""
    target = await _project(plane, project)
    source, ext_id = item.external_source or EXTERNAL_SOURCE, item.external_id or external_id(story_id)
    found = await plane.find_work_item(target.id, source, ext_id)
    if found is not None:
        return found
    resolved = item.model_copy(update={"labels": await _label_ids(plane, target.id, item.labels)})
    try:
        return await plane.create_work_item(target.id, resolved)
    except PlaneConflict as e:  # created meanwhile (a racing push): the existing item is ours
        raced = await plane.find_work_item(target.id, source, ext_id)
        if raced is None:  # Plane said it exists but does not show it yet: a retry will find it
            raise PlaneError(f"work item {ext_id} exists ({e.existing_id}) but cannot be read yet") from e
        return raced
