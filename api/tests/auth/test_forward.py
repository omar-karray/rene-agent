"""The forward-auth Traefik asks (`GET /auth/forward`, app/auth/rules.py and gate.py): every row of the rules
table, open and closed, for nobody, a reviewer and an admin; where a refused browser goes; the `Remote-*`
headers it hands Traefik, and that a client's own never come back."""

import asyncio
from urllib.parse import parse_qs, urlsplit

import pytest

from app.auth.rules import Access, table
from tests.auth.memory import ADMIN_PASSWORD, LOCAL, PRODUCTION, REVIEWER_PASSWORD
from tests.auth.support import Stand, stand

PAGE = {"Sec-Fetch-Mode": "navigate", "Accept": "text/html"}  # a browser loading a page
CALL = {"Sec-Fetch-Mode": "cors", "Accept": "application/json"}  # a script's fetch
PASSWORDS = {"reviewer": REVIEWER_PASSWORD, "admin": ADMIN_PASSWORD}


def ask(s: Stand, who: str | None, host: str, uri: str, method: str = "GET", page: bool = False) -> int:
    token = s.token(who, PASSWORDS[who]) if who else None
    headers = {"X-Forwarded-Method": method, **(PAGE if page else CALL)}
    return s.forward(host, uri, token, **headers).status_code


APP = "copilot.localhost"
# (host, uri, method, page) → status for (nobody, reviewer, admin)
LOCAL_TABLE = [
    (
        APP,
        "/api/auth/forward",
        "GET",
        False,
        (403, 403, 403),
    ),  # Traefik's own question: never through the gate
    (APP, "/connexion", "GET", True, (200, 200, 200)),  # the sign-in page …
    (APP, "/connexion?rd=%2Fstories", "GET", True, (200, 200, 200)),
    (APP, "/_next/static/chunks/app.js", "GET", False, (200, 200, 200)),  # … and its assets
    (APP, "/icon.svg", "GET", False, (200, 200, 200)),
    (APP, "/connexion", "POST", False, (401, 200, 200)),  # a page's form post is not the sign-in
    (APP, "/api/auth/sign-in", "POST", False, (200, 200, 200)),
    (APP, "/api/auth/sign-out", "POST", False, (200, 200, 200)),
    (APP, "/api/auth/sign-in", "GET", False, (401, 200, 200)),
    (APP, "/api/auth/session", "GET", False, (200, 200, 200)),
    (APP, "/api/health/live", "GET", False, (200, 200, 200)),  # the uptime probe
    (APP, "/api/health/live", "POST", False, (401, 200, 200)),
    (APP, "/api/health", "GET", False, (401, 200, 200)),  # the full report is not the probe
    (APP, "/", "GET", True, (302, 200, 200)),  # René: every signed-in person
    (APP, "/console/reset", "GET", True, (302, 200, 200)),  # the console reads for reviewers (ADR-107)
    (APP, "/api/console/reset", "POST", False, (401, 200, 200)),  # and the API refuses their writes itself
    (APP, "/_next/static/../../console", "GET", True, (302, 200, 200)),  # dressed as an asset: not open
    (APP, "/_next/static/%2e%2e/console", "GET", True, (302, 200, 200)),
    (APP, "/connexion/../console", "GET", True, (302, 200, 200)),
    ("plane.localhost", "/", "GET", True, (403, 403, 403)),  # not gated locally: no rule, no entry
]


@pytest.mark.parametrize(("host", "uri", "method", "page", "expected"), LOCAL_TABLE)
def test_the_local_table_row_by_row(
    host: str, uri: str, method: str, page: bool, expected: tuple[int, ...]
) -> None:
    with stand() as s:
        assert tuple(ask(s, who, host, uri, method, page) for who in (None, "reviewer", "admin")) == expected


P = "rene.example.invalid"
PRODUCTION_TABLE = [
    (P, "/anything", "GET", True, (200, 200, 200)),  # the parent only redirects
    (f"app.{P}", "/connexion", "GET", True, (200, 200, 200)),
    (f"app.{P}", "/api/health/live", "GET", False, (200, 200, 200)),
    (f"app.{P}", "/api/auth/forward", "GET", False, (403, 403, 403)),
    (f"app.{P}", "/", "GET", True, (302, 200, 200)),
    (f"app.{P}", "/api/home", "GET", False, (401, 200, 200)),
    (f"plane.{P}", "/", "GET", True, (302, 200, 200)),
    (f"plane.{P}", "/api/v1/issues/", "GET", False, (401, 200, 200)),
    (f"mail.{P}", "/", "GET", True, (302, 200, 200)),
    (f"traefik.{P}", "/dashboard/", "GET", True, (302, 302, 200)),  # admins only: a reviewer sees « denied »
    (f"traefik.{P}", "/api/rawdata", "GET", False, (401, 403, 200)),
    (f"auth.{P}", "/", "GET", True, (403, 403, 403)),  # Authelia's old name: nothing there now
    ("evil.example.invalid", "/", "GET", True, (403, 403, 403)),
]


@pytest.mark.parametrize(("host", "uri", "method", "page", "expected"), PRODUCTION_TABLE)
def test_the_production_table_row_by_row(
    host: str, uri: str, method: str, page: bool, expected: tuple[int, ...]
) -> None:
    with stand(production=True) as s:
        assert tuple(ask(s, who, host, uri, method, page) for who in (None, "reviewer", "admin")) == expected


def test_the_tables_deny_by_default_and_every_closed_rule_names_a_group() -> None:
    for names in (LOCAL, PRODUCTION):
        rules = table(names)
        assert rules[-1].access is Access.MEMBERS
        assert all(rule.why for rule in rules)
        assert {rule.access for rule in rules} <= set(Access)
    hosts = {host for rule in table(PRODUCTION) for host in rule.hosts}
    assert hosts == {P, f"app.{P}", f"plane.{P}", f"mail.{P}", f"traefik.{P}"}
    assert {host for rule in table(LOCAL) for host in rule.hosts} == {APP}


def test_a_refused_page_goes_to_the_sign_in_with_the_way_back() -> None:
    with stand() as s:
        here = s.forward(APP, "/stories?story=3", **PAGE)
    assert here.status_code == 302 and here.headers["cache-control"] == "no-store"
    where = urlsplit(here.headers["location"])
    assert (where.scheme, where.netloc, where.path) == ("http", APP, "/connexion")
    assert parse_qs(where.query) == {"rd": ["/stories?story=3"]}
    with stand(production=True) as s:
        plane = s.forward(f"plane.{P}", "/w/cadenza/", **PAGE)
        denied = s.forward(f"traefik.{P}", "/dashboard/", s.token("reviewer", REVIEWER_PASSWORD), **PAGE)
    assert plane.headers["location"] == (
        f"https://app.{P}/connexion?rd=https%3A%2F%2Fplane.{P}%2Fw%2Fcadenza%2F"  # back to Plane after
    )
    assert denied.headers["location"] == f"https://app.{P}/connexion?state=denied"


def test_a_scripts_call_gets_401_with_a_code_never_a_redirect() -> None:
    with stand() as s:
        called = s.forward(APP, "/api/home", **CALL)
        old_browser = s.forward(APP, "/", Accept="application/json")  # no Sec-Fetch-Mode: by Accept
        form = s.forward(APP, "/", **PAGE, **{"X-Forwarded-Method": "POST"})
    assert (called.status_code, called.json()) == (401, {"code": "session_required"})
    assert old_browser.status_code == form.status_code == 401


def test_a_pass_carries_the_person_and_the_app_reads_them_back() -> None:
    with stand() as s:
        passed = s.forward(APP, "/", s.token("reviewer", REVIEWER_PASSWORD))
        remote = {k: v for k, v in passed.headers.items() if k.startswith("remote-")}
        assert remote == {
            "remote-user": "reviewer",
            "remote-groups": "reviewers",
            "remote-name": "H%C3%A9l%C3%A8ne Relecture",  # UTF-8, percent-encoded: ASCII on the way
        }
        me = s.client.get("/me", headers=remote).json()
        admin = s.forward(APP, "/", s.token("admin", ADMIN_PASSWORD)).headers
    assert (me["username"], me["name"], me["groups"], me["can_act"]) == (
        "reviewer",
        "Hélène Relecture",
        ["reviewers"],
        False,
    )
    assert admin["remote-email"] == "admin@cadenza.invalid" and admin["remote-groups"] == "admins"


def test_a_clients_own_remote_headers_never_come_back_from_the_gate() -> None:
    forged = {"Remote-User": "admin", "Remote-Groups": "admins", "Remote-Name": "Mallory"}
    with stand() as s:
        refused = s.forward(APP, "/api/home", **forged)
        open_route = s.forward(APP, "/api/health/live", **forged)
        mine = s.forward(APP, "/", s.token("reviewer", REVIEWER_PASSWORD), **forged)
    assert refused.status_code == 401
    for answer in (refused, open_route):
        assert not any(k.startswith("remote-") for k in answer.headers)  # Traefik copies only what we answer
    assert mine.headers["remote-user"] == "reviewer" and mine.headers["remote-groups"] == "reviewers"


def test_a_disabled_account_loses_its_sessions_at_the_next_request() -> None:
    with stand() as s:
        token = s.token("reviewer", REVIEWER_PASSWORD)
        asyncio.run(s.store.set_disabled("reviewer", True))
        assert s.forward(APP, "/api/home", token).status_code == 401
        assert not s.store.sessions
