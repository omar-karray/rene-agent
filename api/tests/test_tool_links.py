"""`GET /system/links` (TU.10): the two tools the Flux page opens in a new tab, from the public URLs only."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.core.links import tool_links
from app.core.settings import Settings, get_settings
from app.main import app


def test_each_tool_opens_on_its_public_host() -> None:
    settings = Settings(plane_public_url="http://plane.test/", mailpit_public_url="http://mail.test/")
    links = tool_links(settings)
    assert links.mailpit == "http://mail.test/"
    # the workspace's projects: the backlog is one click away
    assert links.plane == "http://plane.test/cadenza/projects/"


def test_a_tool_with_no_public_url_has_no_link() -> None:
    # production may run without Mailpit: the button is hidden, never pointed at a docker-internal host
    links = tool_links(Settings(plane_public_url="https://plane.example.test", mailpit_public_url=" "))
    assert links.mailpit is None
    assert links.plane == "https://plane.example.test/cadenza/projects/"
    assert tool_links(Settings(plane_public_url="", mailpit_public_url="")).model_dump() == {
        "mailpit": None,
        "plane": None,
    }


@pytest.fixture
def client() -> Iterator[TestClient]:
    app.dependency_overrides[get_settings] = lambda: Settings(
        plane_public_url="http://plane.test", mailpit_public_url=""
    )
    yield TestClient(app)
    app.dependency_overrides.pop(get_settings, None)


def test_the_route_answers_from_the_settings_without_reaching_a_service(client: TestClient) -> None:
    response = client.get("/system/links")
    assert response.status_code == 200, response.text
    assert response.json() == {"mailpit": None, "plane": "http://plane.test/cadenza/projects/"}
