"""Every write the API takes (app/auth/guard.py) and who is an admin (app/activity/roles.py, `GET /me`) when
the gate is on and a request carries no person, from a sibling site, or from the loopback `ops` entry point
(the security review of 2026-12-12). With the gate off, nothing changes."""

from collections.abc import Iterator

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.activity.roles import AdminOnly
from app.activity.scope import current_user
from app.auth.guard import SELF_CHECKED, guard_writes
from app.core.settings import Settings, get_settings
from app.main import app
from tests.console.test_read_only import operations  # every (method, path) the app serves

APP_ORIGIN = "https://app.rene.example.invalid"
ON = Settings(web_public_url=APP_ORIGIN, auth_gate="on")
OFF = Settings(web_public_url=APP_ORIGIN, auth_gate="off")
REVIEWER = {"Remote-User": "reviewer", "Remote-Groups": "reviewers"}
OPS = {"Remote-User": "ops", "Remote-Groups": "admins"}  # what Traefik's `ops-identity` sets


def probe(settings: Settings) -> TestClient:
    """A small app with the API's two app-wide dependencies, a write, an admin's write, and the routes that
    check their callers themselves."""
    site = FastAPI(dependencies=[Depends(current_user), Depends(guard_writes)])

    @site.get("/read")
    async def read() -> dict[str, bool]:
        return {"ok": True}

    @site.post("/write")
    async def write() -> dict[str, bool]:
        return {"ok": True}

    @site.post("/console/act", dependencies=[AdminOnly])
    async def act() -> dict[str, bool]:
        return {"ok": True}

    for path in SELF_CHECKED:
        site.add_api_route(path, write, methods=["POST"])
    site.dependency_overrides[get_settings] = lambda: settings
    return TestClient(site)


@pytest.fixture
def gated() -> TestClient:
    return probe(ON)


def test_the_guard_is_on_every_route_of_the_api_and_its_exceptions_exist() -> None:
    assert any(d.dependency is guard_writes for d in app.router.dependencies)
    posts = {path for method, path, _ in operations() if method == "POST"}
    assert set(SELF_CHECKED) <= posts  # each exception names a real route


def test_on_the_api_itself_plane_webhook_passes_and_an_anonymous_write_does_not() -> None:
    app.dependency_overrides[get_settings] = lambda: ON
    try:
        client = TestClient(app, root_path="/api")
        webhook = client.post("/webhooks/plane", content=b"{}")
        storage = client.put("/storage/active", json={"backend": "local"})
    finally:
        app.dependency_overrides.pop(get_settings, None)
    assert webhook.status_code == 202
    assert (storage.status_code, storage.json()) == (403, {"detail": {"code": "session_required"}})


def test_with_the_gate_on_a_write_without_a_person_is_refused_and_a_read_is_not(gated: TestClient) -> None:
    assert gated.get("/read").status_code == 200
    refused = gated.post("/write")
    assert (refused.status_code, refused.json()) == (403, {"detail": {"code": "session_required"}})
    assert gated.post("/console/act").status_code == 403
    for path in SELF_CHECKED:  # the sign-in, the sign-out and Plane's webhook check their callers themselves
        assert gated.post(path).status_code == 200, path


def test_with_the_gate_on_nobody_is_an_admin_by_default() -> None:
    app.dependency_overrides[get_settings] = lambda: ON
    try:
        client = TestClient(app)
        anonymous = client.get("/me").json()
        ops = client.get("/me", headers=OPS).json()
        reviewer = client.get("/me", headers=REVIEWER).json()
    finally:
        app.dependency_overrides.pop(get_settings, None)
    assert (anonymous["username"], anonymous["can_act"], anonymous["gated"]) == ("local", False, False)
    assert (ops["username"], ops["can_act"], ops["gated"]) == ("ops", True, False)  # an admin, no session
    assert (reviewer["can_act"], reviewer["gated"]) == (False, True)


def test_the_loopback_ops_identity_may_write_and_act(gated: TestClient) -> None:
    assert gated.post("/write", headers=OPS).status_code == 200  # a script through :8081 (no Origin)
    assert gated.post("/console/act", headers=OPS).status_code == 200
    # the console in a browser on :8081: its own origin, not WEB_PUBLIC_URL, but the browser says same-origin
    on_8081 = {**OPS, "Origin": "http://copilot.localhost:8081", "Sec-Fetch-Site": "same-origin"}
    assert gated.post("/console/act", headers=on_8081).status_code == 200
    assert gated.post("/console/act", headers=REVIEWER).status_code == 403  # a reviewer reads only (ADR-107)


@pytest.mark.parametrize(
    ("headers", "status"),
    [
        ({"Origin": APP_ORIGIN}, 200),  # René's own page
        ({"Origin": APP_ORIGIN.upper()}, 200),
        ({"Sec-Fetch-Site": "same-origin"}, 200),
        ({"Origin": APP_ORIGIN, "Sec-Fetch-Site": "same-origin"}, 200),
        ({}, 200),  # no browser: a script, rule 1 vouched for the person
        ({"Origin": "https://plane.rene.example.invalid", "Sec-Fetch-Site": "same-site"}, 403),  # a sibling
        ({"Origin": "https://mail.rene.example.invalid"}, 403),
        ({"Sec-Fetch-Site": "same-site"}, 403),
        ({"Sec-Fetch-Site": "cross-site"}, 403),
        ({"Origin": "null"}, 403),
        ({"Origin": "https://app.rene.example.invalid.evil.invalid"}, 403),
        ({"Origin": "http://app.rene.example.invalid"}, 403),  # the scheme counts
    ],
)
def test_a_write_from_another_origin_is_refused_even_signed_in(
    gated: TestClient, headers: dict[str, str], status: int
) -> None:
    answer = gated.post("/write", headers={**REVIEWER, **headers})
    assert answer.status_code == status
    if status == 403:
        assert answer.json() == {"detail": {"code": "origin"}}
    assert gated.get("/read", headers={**REVIEWER, **headers}).status_code == 200  # reads are never refused


@pytest.fixture
def ungated() -> Iterator[TestClient]:
    yield probe(OFF)


def test_with_the_gate_off_nothing_changes_for_scripts_and_the_tests(ungated: TestClient) -> None:
    assert ungated.post("/write").status_code == 200
    assert ungated.post("/console/act").status_code == 200  # `local`, an admin, as before
    assert ungated.post("/write", headers={"Origin": APP_ORIGIN}).status_code == 200
    # a sibling's page is refused all the same: the browser would carry the cookie
    assert ungated.post("/write", headers={"Origin": "https://plane.rene.example.invalid"}).status_code == 403
