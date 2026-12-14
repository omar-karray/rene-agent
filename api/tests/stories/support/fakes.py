"""In-memory stand-ins for stories v2's stores and Plane (offline, hard rule 7): the SQL stores' semantics,
for the tests of every S phase. `tests/stories/test_packages_contract.py` checks they keep their Protocols'
signatures.

- `MemoryBasisStore`: the requests a test sets, as a draft reads them; `RequestNotFound` otherwise. The cited
  needs are read back from those requests' needs, each need's id `100 * feedback + position`, its account the
  one a test sets in `accounts` (by feedback id), else none.
- `MemoryStoriesStore`: story rows with their basis, runs (open until finished, of the graph they were opened
  for), push errors and soft deletes (a deleted row leaves the lists; `request_gone` stands for its request
  deleted after it); the activity it would stage is kept in `events` (type, story id).
- `FakePlane`: work items with Plane's 409 on a taken external id, labels found or created by name, and a
  switch that fails the next creates (`fail_next`), for the retried push (D6).
- `MemoryExports`: storage keys and bytes.
"""

from collections.abc import Collection, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from app.connectors.plane import Label, NewWorkItem, PlaneConflict, PlaneError, Project, WorkItem
from app.screens.provenance import RunRow
from app.stories.basis.model import CitedNeed, RequestForDraft
from app.stories.estimation.scale import Estimate
from app.stories.model import NeedRef, StoryBasis, UserStory
from app.stories.review.invest import InvestVerdict
from app.stories.store import GRAPH_NAME, RequestNotFound, Status, StepFailure, StoryRecord, StoryRow

NOW = datetime(2026, 12, 10, 18, 0, tzinfo=UTC)
PROJECT = Project(id="p-cad", identifier="CAD", name="Cadenza")


@dataclass
class MemoryBasisStore:
    requests: dict[int, RequestForDraft] = field(default_factory=dict)
    accounts: dict[int, tuple[str, str]] = field(default_factory=dict)  # feedback id → (account id, name)

    async def request_for_draft(self, request_id: int) -> RequestForDraft:
        if request_id not in self.requests:
            raise RequestNotFound(f"request {request_id} does not exist")
        return self.requests[request_id]

    async def cited_needs(self, refs: Sequence[NeedRef]) -> list[CitedNeed]:
        needs = {c.need.ref: c.need for r in self.requests.values() for c in r.needs}
        cited = []
        for ref in dict.fromkeys(refs):
            if (need := needs.get(ref)) is None:
                continue
            account = self.accounts.get(ref.feedback_id)
            cited.append(
                CitedNeed(
                    need_id=100 * ref.feedback_id + ref.position,
                    ref=ref,
                    statement=need.statement,
                    quotes=need.quotes,
                    module=need.module,
                    channel=need.channel,
                    account_id=None if account is None else account[0],
                    account_name=None if account is None else account[1],
                    segment=need.segment if account is not None else None,
                )
            )
        return cited


@dataclass
class MemoryStoriesStore:
    records: dict[int, StoryRecord] = field(default_factory=dict)
    runs: dict[int, RunRow] = field(default_factory=dict)
    stats: dict[int, dict[str, Any]] = field(default_factory=dict)
    events: list[tuple[str, int]] = field(default_factory=list)
    request_titles: dict[int, str] = field(default_factory=dict)  # the shown titles `list_stories` joins

    async def create_story(
        self,
        request_id: int,
        thread_id: str,
        story: UserStory,
        basis: StoryBasis,
        *,
        drafted_run_id: int,
        batch_run_id: int | None = None,
    ) -> int:
        story_id = len(self.records) + 1
        self.records[story_id] = StoryRecord(
            id=story_id,
            request_id=request_id,
            thread_id=thread_id,
            status="draft",
            story=story,
            basis=basis,
            drafted_run_id=drafted_run_id,
            batch_run_id=batch_run_id,
        )
        self.events.append(("story.drafted", story_id))
        return story_id

    async def update_story(
        self,
        story_id: int,
        *,
        story: UserStory | None = None,
        basis: StoryBasis | None = None,
        drafted_run_id: int | None = None,
        status: Status | None = None,
        plane_issue_id: str | None = None,
        plane_ref: str | None = None,
        push_error: str | None = None,
        clear_push_error: bool = False,
        invest: InvestVerdict | StepFailure | None = None,
        estimate: Estimate | StepFailure | None = None,
        points: int | None = None,
        clear_assessment: bool = False,
        redrafted: bool = False,
    ) -> None:
        record = self.records[story_id]
        update: dict[str, Any] = {}
        if clear_assessment:
            update |= {"invest": None, "estimate": None, "points": None}
        if clear_push_error:
            update["push_error"] = None
        given = {
            "story": story,
            "basis": basis,
            "drafted_run_id": drafted_run_id,
            "status": status,
            "plane_issue_id": plane_issue_id,
            "push_error": push_error,
            "invest": invest,
            "estimate": estimate,
            "points": points,
        }
        update |= {k: v for k, v in given.items() if v is not None}
        self.records[story_id] = record.model_copy(update=update)
        if status in ("approved", "pushed", "set_aside") and status != record.status:
            self.events.append((f"story.{status}", story_id))
        if push_error is not None:
            self.events.append(("story.push_failed", story_id))
        if redrafted:
            self.events.append(("story.drafted", story_id))

    async def edit_story(
        self,
        story_id: int,
        story: UserStory,
        *,
        invest: InvestVerdict | None = None,
        estimate: Estimate | None = None,
        points: int | None = None,
    ) -> None:
        update: dict[str, Any] = {"story": story}
        if invest is not None:
            update["invest"] = invest
        if estimate is not None:
            update["estimate"] = estimate
        if points is not None:
            update["points"] = points
        self.records[story_id] = self.records[story_id].model_copy(update=update)
        self.events.append(("story.edited", story_id))

    async def take_back(self, story_id: int) -> None:
        record = self.records[story_id]
        if record.status == "set_aside":
            self.records[story_id] = record.model_copy(update={"status": "draft"})
            self.events.append(("story.taken_back", story_id))

    async def delete_story(self, story_id: int) -> bool:
        record = self.records.get(story_id)
        if record is None or record.deleted_at is not None or record.status not in ("draft", "set_aside"):
            return False
        self.records[story_id] = record.model_copy(update={"deleted_at": NOW})
        self.events.append(("story.deleted", story_id))
        return True

    async def restore_story(self, story_id: int) -> bool:
        record = self.records.get(story_id)
        if record is None or record.deleted_at is None or record.request_id is None:
            return False
        self.records[story_id] = record.model_copy(update={"deleted_at": None})
        self.events.append(("story.restored", story_id))
        return True

    def request_gone(self, request_id: int) -> None:
        """Its request deleted (`ON DELETE SET NULL`): only its deleted stories may lose it (the CHECK)."""
        for story_id, record in self.records.items():
            if record.request_id == request_id:
                assert record.deleted_at is not None, "a live story holds its request (`removable`)"
                self.records[story_id] = record.model_copy(update={"request_id": None})

    async def get_story(self, story_id: int) -> StoryRecord | None:
        return self.records.get(story_id)

    def _live(self) -> list[StoryRecord]:
        live = [r for r in self.records.values() if r.deleted_at is None and r.request_id is not None]
        return sorted(live, key=lambda r: r.id)

    async def list_stories(
        self, status: Status | None = None, request_id: int | None = None
    ) -> list[StoryRow]:
        rows = [
            StoryRow(
                id=r.id,
                request_id=r.request_id,
                thread_id=r.thread_id,
                title=r.story.title,
                status=r.status,
                points=r.points,
                invest_passed=r.invest.passed if isinstance(r.invest, InvestVerdict) else None,
                plane_issue_id=r.plane_issue_id,
                push_error=r.push_error,
                batch_run_id=r.batch_run_id,
                drafted_at=None if (run := self.runs.get(r.drafted_run_id or 0)) is None else run.started_at,
                request_title=self.request_titles.get(r.request_id),
            )
            for r in reversed(self._live())
            if r.request_id is not None  # a live story has one (`_live`): told to the type checker
        ]
        return [
            row
            for row in rows
            if (status is None or row.status == status)
            and (request_id is None or row.request_id == request_id)
        ]

    async def set_aside_request_ids(self) -> set[int]:
        latest: dict[int | None, StoryRecord] = {}
        for record in self._live():
            latest[record.request_id] = record
        return {rid for rid, r in latest.items() if r.status == "set_aside" and rid is not None}

    async def start_run(self, provider: str, model: str, graph: str = GRAPH_NAME) -> int:
        run_id = len(self.runs) + 1
        self.runs[run_id] = RunRow(
            id=run_id, graph=graph, provider=provider, model=model, started_at=NOW, finished_at=None
        )
        return run_id

    async def finish_run(self, run_id: int, stats: dict[str, Any]) -> None:
        self.stats[run_id] = stats
        self.runs[run_id] = self.runs[run_id].model_copy(update={"finished_at": NOW, "stats": stats})

    async def run_row(self, run_id: int) -> RunRow | None:
        return self.runs.get(run_id)

    async def open_runs(self, graphs: Collection[str]) -> list[str]:
        return [
            f"{r.graph} #{r.id}" for r in self.runs.values() if r.finished_at is None and r.graph in graphs
        ]

    async def last_run(self, graph: str) -> RunRow | None:
        return next((r for r in sorted(self.runs.values(), key=lambda r: -r.id) if r.graph == graph), None)


class FakePlane:
    """Plane's work items and labels, with its 409 on a taken external id."""

    def __init__(self, *, fail_next: int = 0) -> None:
        self.items: list[WorkItem] = []
        self.created: list[NewWorkItem] = []
        self.label_rows: list[Label] = []
        self.fail_next = fail_next  # creates that answer a PlaneError before one succeeds

    async def projects(self) -> list[Project]:
        return [PROJECT]

    async def labels(self, project_id: str) -> list[Label]:
        return list(self.label_rows)

    async def create_label(self, project_id: str, name: str, color: str) -> Label:
        label = Label(id=f"lb-{len(self.label_rows) + 1}", name=name)
        self.label_rows.append(label)
        return label

    async def find_work_item(
        self, project_id: str, external_source: str, external_id: str
    ) -> WorkItem | None:
        return next(
            (i for i in self.items if (i.external_source, i.external_id) == (external_source, external_id)),
            None,
        )

    async def create_work_item(self, project_id: str, item: NewWorkItem) -> WorkItem:
        if self.fail_next > 0:
            self.fail_next -= 1
            raise PlaneError("Plane answered 502")
        taken = next((i for i in self.items if i.external_id == item.external_id), None)
        if taken is not None:
            raise PlaneConflict("external id taken", existing_id=taken.id)
        self.created.append(item)
        created = WorkItem(
            id=f"wi-{len(self.items) + 1}",
            project=PROJECT.id,
            sequence_id=30 + len(self.items) + 1,
            name=item.name,
            description_html=item.description_html,
            labels=item.labels,
            external_source=item.external_source,
            external_id=item.external_id,
            created_at=NOW,
        )
        self.items.append(created)
        return created


class MemoryExports:
    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}

    async def put_best_effort(self, key: str, data: bytes, content_type: str = "") -> bool:
        self.files[key] = data
        return True
