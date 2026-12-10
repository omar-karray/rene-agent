"""`GET /me` (app/activity/me.py): the signed-in person as the gate names them, for the account menu.

The headers are the ones Traefik strips from clients and Authelia sets (tests/platform/test_prod_gate.py
checks both lists); here, what the API makes of them, through the API's own app (the global `current_user`
dependency included).
"""

from fastapi.testclient import TestClient

from app.core.settings import Settings, get_settings
from app.main import app

GATED = Settings(
    auth_public_url="https://auth.rene.example.invalid/", web_public_url="https://app.rene.example.invalid"
)
PERSON = {
    "Remote-User": "reviewer-1",
    "Remote-Name": "Reviewer One",
    "Remote-Email": "reviewer-1@example.invalid",
    "Remote-Groups": "reviewers,admins",
}


def client(settings: Settings) -> TestClient:
    app.dependency_overrides[get_settings] = lambda: settings
    return TestClient(app)


def teardown_function() -> None:
    app.dependency_overrides.pop(get_settings, None)


def test_without_a_gate_the_person_is_local_with_no_sign_out() -> None:
    # the other headers mean nothing without the gate's `Remote-User` (inside the stack's network)
    body = client(GATED).get("/me", headers={"Remote-Name": "someone"}).json()
    assert body == {
        "username": "local",
        "name": None,
        "email": None,
        "groups": [],
        "gated": False,
        "logout_url": None,
        "can_act": True,  # the local person keeps every right (ADR-107)
    }


def test_the_gates_headers_name_the_person_and_the_sign_out_comes_back_to_rene() -> None:
    body = client(GATED).get("/me", headers=PERSON).json()
    assert body == {
        "username": "reviewer-1",
        "name": "Reviewer One",
        "email": "reviewer-1@example.invalid",
        "groups": ["reviewers", "admins"],
        "gated": True,
        # Authelia's portal page `/logout`, `rd` back to René (inside the session cookie's domain)
        "logout_url": "https://auth.rene.example.invalid/logout?rd=https%3A%2F%2Fapp.rene.example.invalid%2F",
        "can_act": True,  # in `admins`
    }


def test_groups_are_trimmed_deduplicated_and_may_be_absent() -> None:
    with_spaces = client(GATED).get("/me", headers={"Remote-User": "r", "Remote-Groups": " admins , ,admins"})
    assert with_spaces.json()["groups"] == ["admins"]
    bare = client(GATED).get("/me", headers={"Remote-User": "r"}).json()
    assert (bare["groups"], bare["name"], bare["email"]) == ([], None, None)


def test_only_an_admin_may_act_from_the_console() -> None:
    # ADR-107: a reviewer reads; a person in no group, or another one, is not an admin either (fails closed)
    gated = client(GATED)
    cases = [("reviewers", False), ("guests", False), ("", False), ("admins", True), ("guests, admins", True)]
    for groups, can_act in cases:
        body = gated.get("/me", headers={"Remote-User": "r", "Remote-Groups": groups}).json()
        assert body["can_act"] is can_act, groups
    assert gated.get("/me", headers={"Remote-User": "r"}).json()["can_act"] is False


def test_a_name_may_hold_a_comma() -> None:
    body = client(GATED).get("/me", headers={**PERSON, "Remote-Name": "One, Reviewer"}).json()
    assert body["name"] == "One, Reviewer"


def test_no_portal_configured_means_no_sign_out_link() -> None:
    body = client(Settings(auth_public_url="")).get("/me", headers=PERSON).json()
    assert body["gated"] is True and body["logout_url"] is None


def test_a_header_sent_twice_is_refused() -> None:
    gated = client(GATED)
    for header in ("Remote-User", "Remote-Name", "Remote-Email", "Remote-Groups"):
        others = [(k, v) for k, v in PERSON.items() if k != header]
        twice = gated.get("/me", headers=[*others, (header, "a"), (header, "b")])
        assert twice.status_code == 400, header
    # a comma where none belongs: two headers folded into one
    assert gated.get("/me", headers={**PERSON, "Remote-User": "mallory, reviewer-1"}).status_code == 400
    two_emails = {**PERSON, "Remote-Email": "a@example.invalid, b@example.invalid"}
    assert gated.get("/me", headers=two_emails).status_code == 400


def test_the_gates_headers_are_not_offered_in_the_openapi_schema() -> None:
    operation = client(GATED).get("/openapi.json").json()["paths"]["/me"]["get"]
    assert not operation.get("parameters")
