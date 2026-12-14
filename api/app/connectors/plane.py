"""Plane REST client (T3.1): projects, work items, comments and intake, for ingestion, seeding and the push.

Facts this client is built on, checked against the running v1.5.1 (docs/PLANE.md, spike S1, T3.1):
- Base `/api/v1/workspaces/{slug}/`, header `X-API-Key`; "work-items" and "intake-issues" (the old names
  moved).
- Lists are cursor-paginated (`per_page`, `cursor`, `next_page_results`, `next_cursor`).
- `external_source` + `external_id` on a work-item list returns that one item (404 if none): our idempotency
  handle. Creating a duplicate answers 409 with the existing item's id, surfaced as `PlaneConflict`.
- Intake ignores external ids on create: `create_intake_item` writes them on the intake's work item
  afterwards.
- API keys are rate-limited (`X-RateLimit-Reset`, epoch seconds): a 429 waits for the reset and retries.
- `created_at` cannot be set (Plane overwrites it): seeded dates live in our database (owner decision, T2.3).
"""

import asyncio
import html
import re
import time
from collections.abc import Awaitable, Callable
from datetime import datetime
from typing import Any, Literal, Self

import httpx
from pydantic import BaseModel, ConfigDict, field_validator

from app.core.settings import Settings

Priority = Literal["urgent", "high", "medium", "low", "none"]

PAGE_SIZE = 100
TIMEOUT = httpx.Timeout(10.0, connect=3.0)
RATE_LIMIT_ATTEMPTS = 3  # first try + two waits for the window to reset
MAX_RATE_LIMIT_WAIT_S = 60.0  # Plane's window is one minute
ERROR_DETAIL_CHARS = 300
EMPTY_HTML = "<p></p>"
_TAG = re.compile(r"<[^>]+>")


def html_text(fragment: str | None) -> str:
    """Plane's HTML (a description, a comment) as plain text: tags dropped, entities decoded, whitespace
    collapsed. The one place it is stripped: the backlog check and the backlog snapshot read it alike."""
    return " ".join(html.unescape(_TAG.sub(" ", fragment or "")).split())


# ── Errors ──────────────────────────────────────────────────────────────────────────────────────────


class PlaneError(Exception):
    """Plane refused or failed the call. `status` is the HTTP status (0: no response)."""

    def __init__(self, message: str, status: int = 0) -> None:
        super().__init__(message)
        self.status = status


class PlaneNotFound(PlaneError):
    pass


class PlaneConflict(PlaneError):
    """An item with the same external source and id exists already: `existing_id` is Plane's id for it."""

    def __init__(self, message: str, existing_id: str) -> None:
        super().__init__(message, status=409)
        self.existing_id = existing_id


# ── Values (only the fields we use; Plane sends many more) ──────────────────────────────────────────


class _Model(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)


class Project(_Model):
    id: str
    identifier: str
    name: str
    intake_view: bool = False


class State(_Model):
    id: str
    name: str
    group: str  # backlog | unstarted | started | completed | cancelled


class Label(_Model):
    id: str
    name: str


class WorkItem(_Model):
    id: str
    project: str
    sequence_id: int
    name: str
    description_html: str | None = None
    description_stripped: str | None = None  # present in intake details, not in work-item lists
    state: str | None = None
    priority: Priority = "none"
    labels: list[str] = []
    parent: str | None = None  # the parent work item's id (a story drafted under a matched item, TV.1)
    external_source: str | None = None
    external_id: str | None = None
    created_at: datetime
    completed_at: datetime | None = None  # set by Plane when the item enters a `completed` state (LB.4)

    @field_validator("state", mode="before")
    @classmethod
    def _state_id(cls, value: object) -> object:
        """Lists send the state's id; intake details send the whole state (`{"id", "group": "triage"…}`)."""
        return value["id"] if isinstance(value, dict) else value


class Comment(_Model):
    id: str
    issue: str  # the work item it sits under
    comment_html: str
    actor: str | None = None
    external_source: str | None = None
    external_id: str | None = None
    created_at: datetime


class IntakeItem(_Model):
    id: str
    issue: str
    status: int  # -2 pending, -1 declined, 0 snoozed, 1 accepted, 2 duplicate
    issue_detail: WorkItem
    created_at: datetime


class NewWorkItem(_Model):
    name: str
    description_html: str = EMPTY_HTML
    state: str | None = None
    priority: Priority = "none"
    labels: list[str] = []  # label ids (a story's payload names them; the push resolves the names)
    parent: str | None = None  # the parent work item's id; omitted when None (`exclude_none`)
    external_source: str | None = None
    external_id: str | None = None

    @field_validator("description_html")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        """Plane answers 400 to a blank description (found seeding T2.3); `<p></p>` is its own empty value."""
        return value or EMPTY_HTML


# ── Client ──────────────────────────────────────────────────────────────────────────────────────────


class PlaneClient:
    """One workspace. Use as `async with PlaneClient.from_settings(settings) as plane:`."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        workspace: str,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._http = httpx.AsyncClient(
            base_url=f"{base_url.rstrip('/')}/api/v1/workspaces/{workspace}",
            headers={"X-API-Key": api_key},
            timeout=TIMEOUT,
            transport=transport,
        )
        self._sleep = sleep
        self._clock = clock

    @classmethod
    def from_settings(cls, settings: Settings, **kwargs: Any) -> Self:
        return cls(
            settings.plane_base_url,
            settings.plane_api_key.get_secret_value(),
            settings.plane_workspace_slug,
            **kwargs,
        )

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *_: object) -> None:
        await self._http.aclose()

    # projects, states, labels

    async def projects(self) -> list[Project]:
        return [Project.model_validate(p) for p in await self._all("/projects/")]

    async def create_project(self, name: str, identifier: str) -> Project:
        body = await self._json("POST", "/projects/", json={"name": name, "identifier": identifier})
        return Project.model_validate(body)

    async def enable_intake(self, project_id: str) -> Project:
        body = await self._json("PATCH", f"/projects/{project_id}/", json={"intake_view": True})
        return Project.model_validate(body)

    async def states(self, project_id: str) -> list[State]:
        return [State.model_validate(s) for s in await self._all(f"/projects/{project_id}/states/")]

    async def labels(self, project_id: str) -> list[Label]:
        return [Label.model_validate(label) for label in await self._all(f"/projects/{project_id}/labels/")]

    async def create_label(self, project_id: str, name: str, color: str) -> Label:
        body = await self._json(
            "POST", f"/projects/{project_id}/labels/", json={"name": name, "color": color}
        )
        return Label.model_validate(body)

    # work items

    async def work_items(self, project_id: str) -> list[WorkItem]:
        return [WorkItem.model_validate(w) for w in await self._all(f"/projects/{project_id}/work-items/")]

    async def find_work_item(
        self, project_id: str, external_source: str, external_id: str
    ) -> WorkItem | None:
        try:
            body = await self._json(
                "GET",
                f"/projects/{project_id}/work-items/",
                params={"external_source": external_source, "external_id": external_id},
            )
        except PlaneNotFound:
            return None
        return WorkItem.model_validate(body)

    async def create_work_item(self, project_id: str, item: NewWorkItem) -> WorkItem:
        """Raises `PlaneConflict` (with the existing id) when the external id is taken."""
        body = await self._json(
            "POST", f"/projects/{project_id}/work-items/", json=item.model_dump(exclude_none=True)
        )
        return WorkItem.model_validate(body)

    async def delete_work_item(self, project_id: str, item_id: str) -> bool:
        """Delete one work item (Plane answers 204); False when it does not exist. Operators' tools only
        (the e2e run, « Reset analysis », the fresh start): nothing in the product deletes from the
        backlog. Plane soft-deletes it, its comments with it; a deleted item's external id is free again."""
        try:
            await self._call("DELETE", f"/projects/{project_id}/work-items/{item_id}/")
        except PlaneNotFound:
            return False
        return True

    async def set_external_ref(
        self, project_id: str, item_id: str, external_source: str, external_id: str
    ) -> WorkItem:
        body = await self._json(
            "PATCH",
            f"/projects/{project_id}/work-items/{item_id}/",
            json={"external_source": external_source, "external_id": external_id},
        )
        return WorkItem.model_validate(body)

    # comments

    async def comments(self, project_id: str, item_id: str) -> list[Comment]:
        path = f"/projects/{project_id}/work-items/{item_id}/comments/"
        return [Comment.model_validate(c) for c in await self._all(path)]

    async def create_comment(
        self,
        project_id: str,
        item_id: str,
        comment_html: str,
        *,
        external_source: str | None = None,
        external_id: str | None = None,
    ) -> Comment:
        payload = {
            "comment_html": comment_html,
            "external_source": external_source,
            "external_id": external_id,
        }
        body = await self._json(
            "POST",
            f"/projects/{project_id}/work-items/{item_id}/comments/",
            json={k: v for k, v in payload.items() if v is not None},
        )
        return Comment.model_validate(body)

    async def delete_comment(self, project_id: str, item_id: str, comment_id: str) -> bool:
        """Delete one comment (204); False when it does not exist. The fresh start only."""
        try:
            await self._call("DELETE", f"/projects/{project_id}/work-items/{item_id}/comments/{comment_id}/")
        except PlaneNotFound:
            return False
        return True

    # intake

    async def intake_items(self, project_id: str) -> list[IntakeItem]:
        return [
            IntakeItem.model_validate(i) for i in await self._all(f"/projects/{project_id}/intake-issues/")
        ]

    async def create_intake_item(
        self,
        project_id: str,
        name: str,
        description_html: str,
        *,
        external_source: str | None = None,
        external_id: str | None = None,
    ) -> IntakeItem:
        """Two calls when an external id is given.

        Plane ignores external ids on intake create, so they go on the intake's work item afterwards, where
        `find_work_item` finds them.
        """
        body = await self._json(
            "POST",
            f"/projects/{project_id}/intake-issues/",
            json={"issue": {"name": name, "description_html": description_html}},
        )
        intake = IntakeItem.model_validate(body)
        if external_source and external_id:
            detail = await self.set_external_ref(project_id, intake.issue, external_source, external_id)
            intake = intake.model_copy(update={"issue_detail": detail})
        return intake

    async def delete_intake_item(self, project_id: str, issue_id: str) -> bool:
        """Delete one intake ticket (204), addressed by its work item's id (`IntakeItem.issue`), not the
        intake row's; False when it does not exist. Plane deletes the work item with it unless the ticket
        was accepted (status 1): an accepted one's work item stays, a work item like any other. The fresh
        start only."""
        try:
            await self._call("DELETE", f"/projects/{project_id}/intake-issues/{issue_id}/")
        except PlaneNotFound:
            return False
        return True

    # transport: one place for errors, rate limits and pagination

    async def _all(self, path: str) -> list[dict[str, Any]]:
        """Every row of a paginated list, following Plane's cursors."""
        rows: list[dict[str, Any]] = []
        params: dict[str, str | int] = {"per_page": PAGE_SIZE}
        while True:
            page = await self._json("GET", path, params=params)
            rows.extend(page["results"])
            if not page.get("next_page_results"):
                return rows
            params = {"per_page": PAGE_SIZE, "cursor": page["next_cursor"]}

    async def _json(self, method: str, path: str, **kwargs: Any) -> Any:
        return (await self._call(method, path, **kwargs)).json()

    async def _call(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        """The response of a call that succeeded; Plane's errors as typed exceptions."""
        response = await self._send(method, path, **kwargs)
        if response.status_code == 404:
            raise PlaneNotFound(f"{method} {path}: not found", 404)
        if response.status_code == 409:
            body = response.json()
            raise PlaneConflict(str(body.get("error", "conflict")), existing_id=str(body.get("id", "")))
        if response.is_client_error:  # Plane says which field it refused; never secrets
            reason = response.text[:ERROR_DETAIL_CHARS]
            raise PlaneError(f"{method} {path}: HTTP {response.status_code}: {reason}", response.status_code)
        if response.is_error:
            raise PlaneError(f"{method} {path}: HTTP {response.status_code}", response.status_code)
        return response

    async def _send(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        """The response, after waiting out up to `RATE_LIMIT_ATTEMPTS - 1` rate limits (seeding bursts)."""
        attempt = 1
        while True:
            try:
                response = await self._http.request(method, path, **kwargs)
            except httpx.HTTPError as e:
                raise PlaneError(f"{method} {path}: {type(e).__name__}") from e
            if response.status_code != 429 or attempt == RATE_LIMIT_ATTEMPTS:
                return response
            await self._sleep(self._rate_limit_wait(response))
            attempt += 1

    def _rate_limit_wait(self, response: httpx.Response) -> float:
        """Seconds until the window resets: `Retry-After` if sent, else `X-RateLimit-Reset` (epoch)."""
        if retry_after := response.headers.get("Retry-After"):
            wait = float(retry_after)
        elif reset := response.headers.get("X-RateLimit-Reset"):
            wait = float(reset) - self._clock()
        else:
            wait = MAX_RATE_LIMIT_WAIT_S
        return min(max(wait, 1.0), MAX_RATE_LIMIT_WAIT_S)
