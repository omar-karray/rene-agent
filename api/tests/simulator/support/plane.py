"""Helpers other test files import, first written for `tests/simulator/test_simulate.py`."""

import itertools
import json
from typing import Any

import httpx
import respx

from app.connectors.plane import PlaneClient
from app.seed import load
from app.seed.scenario import default_seed_dir
from tests.support import paths

REPO = default_seed_dir().parent


FIXTURES = paths.FIXTURES / "plane"


WS = "http://plane.test/api/v1/workspaces/cadenza"


PID = "cf24222c-7621-4ac8-a78c-b8d17f758286"


class RecordedPlane:
    """Plane's intake API as recorded (`intake_page.json`), with state: what was created is listed after."""

    def __init__(self) -> None:
        self.router = respx.Router(assert_all_mocked=True, base_url=WS)
        self.intake: list[dict[str, Any]] = []
        self.template = json.loads((FIXTURES / "intake_page.json").read_text(encoding="utf-8"))["results"][0]
        projects = json.loads((FIXTURES / "projects.json").read_text(encoding="utf-8"))
        projects["results"][0]["identifier"] = load.PROJECT_IDENTIFIER
        self._ids = (f"00000000-0000-4000-8000-{n:012d}" for n in itertools.count(1))
        self.router.get("/projects/").respond(json=projects)
        self.router.get(f"/projects/{PID}/intake-issues/").mock(side_effect=self._list)
        self.router.post(f"/projects/{PID}/intake-issues/").mock(side_effect=self._create)
        self.router.patch(url__regex=rf"/projects/{PID}/work-items/(?P<item>[^/]+)/$").mock(
            side_effect=self._tag
        )

    def client(self) -> PlaneClient:
        return PlaneClient(
            "http://plane.test", "key", "cadenza", transport=httpx.MockTransport(self.router.handler)
        )

    def _list(self, request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"results": self.intake, "next_page_results": False})

    def _create(self, request: httpx.Request) -> httpx.Response:
        issue = json.loads(request.content)["issue"]
        detail = self.template["issue_detail"] | issue | {"id": next(self._ids), "external_source": None}
        created = self.template | {"id": next(self._ids), "issue": detail["id"], "issue_detail": detail}
        self.intake.append(created)
        return httpx.Response(201, json=created)

    def _tag(self, request: httpx.Request, item: str) -> httpx.Response:
        found = next(i for i in self.intake if i["issue"] == item)  # only the ticket just created
        found["issue_detail"] |= json.loads(request.content)
        return httpx.Response(200, json=found["issue_detail"])

    def calls(self) -> list[tuple[str, str]]:
        return [(c.request.method, c.request.url.path) for c in self.router.calls]
