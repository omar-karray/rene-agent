"""In-memory stand-ins for the Plane client, shared by the seed and ingest tests (offline)."""

import itertools
from datetime import UTC, datetime
from typing import Any

from app.connectors.plane import (
    Comment,
    IntakeItem,
    Label,
    NewWorkItem,
    PlaneClient,
    Project,
    State,
    WorkItem,
)


class FakePlane(PlaneClient):
    """Plane in memory, keeping the behaviours T3.1 measured: pending intake is not in the work-item list."""

    def __init__(self) -> None:
        super().__init__("http://plane.test", "key", "cadenza")
        self._ids = (f"id-{n}" for n in itertools.count(1))
        self.project: Project | None = None
        self.state_list = [
            State(id=f"st-{name}", name=name, group="backlog")
            for name in ("Backlog", "Todo", "In Progress", "Done", "Cancelled")
        ]
        self.label_list: list[Label] = []
        self.items: list[WorkItem] = []
        self.intake: list[IntakeItem] = []
        self.comment_list: list[Comment] = []
        self.calls = 0

    def _work_item(self, name: str, html: str, **fields: Any) -> WorkItem:
        return WorkItem(
            id=next(self._ids),
            project="p",
            sequence_id=len(self.items) + len(self.intake) + 1,
            name=name,
            description_html=html,
            created_at=datetime(2026, 12, 10, tzinfo=UTC),
            **fields,
        )

    async def projects(self) -> list[Project]:
        return [self.project] if self.project else []

    async def create_project(self, name: str, identifier: str) -> Project:
        self.project = Project(id="p", identifier=identifier, name=name)
        return self.project

    async def enable_intake(self, project_id: str) -> Project:
        assert self.project
        self.project = self.project.model_copy(update={"intake_view": True})
        return self.project

    async def states(self, project_id: str) -> list[State]:
        return self.state_list

    async def labels(self, project_id: str) -> list[Label]:
        return list(self.label_list)

    async def create_label(self, project_id: str, name: str, color: str) -> Label:
        self.label_list.append(Label(id=next(self._ids), name=name))
        return self.label_list[-1]

    async def work_items(self, project_id: str) -> list[WorkItem]:
        return list(self.items)

    async def create_work_item(self, project_id: str, item: NewWorkItem) -> WorkItem:
        self.calls += 1
        fields = item.model_dump(exclude={"name", "description_html"})
        self.items.append(self._work_item(item.name, item.description_html, **fields))
        return self.items[-1]

    async def intake_items(self, project_id: str) -> list[IntakeItem]:
        return list(self.intake)

    async def create_intake_item(
        self,
        project_id: str,
        name: str,
        description_html: str,
        *,
        external_source: str | None = None,
        external_id: str | None = None,
    ) -> IntakeItem:
        self.calls += 1
        detail = self._work_item(
            name, description_html, external_source=external_source, external_id=external_id
        )
        self.intake.append(
            IntakeItem(
                id=next(self._ids),
                issue=detail.id,
                status=-2,
                issue_detail=detail,
                created_at=detail.created_at,
            )
        )
        return self.intake[-1]

    async def comments(self, project_id: str, item_id: str) -> list[Comment]:
        return [c for c in self.comment_list if c.issue == item_id]

    async def create_comment(
        self,
        project_id: str,
        item_id: str,
        comment_html: str,
        *,
        external_source: str | None = None,
        external_id: str | None = None,
    ) -> Comment:
        self.calls += 1
        self.comment_list.append(
            Comment(
                id=next(self._ids),
                issue=item_id,
                comment_html=comment_html,
                external_source=external_source,
                external_id=external_id,
                created_at=datetime(2026, 12, 10, tzinfo=UTC),
            )
        )
        return self.comment_list[-1]
