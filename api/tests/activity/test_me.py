"""`GET /me` (app/activity/me.py): the signed-in person as the gate names them, for the account menu.

The headers are the ones Traefik strips from clients and René's gate sets (tests/platform/test_prod_gate.py
checks both lists, tests/auth/test_forward.py what the gate sends); here, what the API makes of them,
through the API's own app (the global `current_user` dependency included).
"""

from fastapi.testclient import TestClient

from app.core.settings import Settings, get_settings
from app.main import app

GATED = Settings(web_public_url="https://app.rene.example.invalid", auth_cookie_domain="rene.example.invalid")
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


def test_without_a_gate_the_person_is_local() -> None:
    # the other headers mean nothing without the gate's `Remote-User` (inside the stack's network)
    body = client(GATED).get("/me", headers={"Remote-Name": "someone"}).json()
    assert body == {
        "username": "local",
        "name": None,
        "email": None,
        "groups": [],
        "gated": False,
        "can_act": True,  # the local person keeps every right (ADR-107)
    }


def test_the_gates_headers_name_the_person() -> None:
    body = client(GATED).get("/me", headers=PERSON).json()
    assert body == {
        "username": "reviewer-1",
        "name": "Reviewer One",
        "email": "reviewer-1@example.invalid",
        "groups": ["reviewers", "admins"],
        "gated": True,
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


def test_the_name_and_e_mail_arrive_percent_encoded_in_utf8() -> None:
    # app/auth/gate.py::remote_headers: ASCII on the way, decoded here
    headers = {
        **PERSON,
        "Remote-Name": "H%C3%A9l%C3%A8ne Exemple",
        "Remote-Email": "h%C3%A9l%C3%A8ne@example.invalid",
    }
    body = client(GATED).get("/me", headers=headers).json()
    assert (body["name"], body["email"]) == ("Hélène Exemple", "hélène@example.invalid")
