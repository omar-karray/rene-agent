"""Signing in and out (app/auth/routes.py, gate.py), through the API's own app on an in-memory store and a
fake clock: the cookie, a new token each time, expiry and inactivity, the lock, the throttle, the same work
for an unknown name, where the browser goes next, the Origin check, `AUTH_GATE=off`."""

import asyncio

import pytest

from app.auth.gate import COOKIE, token_hash
from app.auth.passwords import Passwords
from app.db.models import AttemptOutcome
from tests.auth.memory import ADMIN_PASSWORD, REVIEWER_PASSWORD
from tests.auth.support import stand


def flags(set_cookie: str) -> set[str]:
    return {part.strip().lower() for part in set_cookie.split(";")[1:]}


def test_the_local_cookie_is_host_only_http_only_lax_and_ends_with_the_browser() -> None:
    with stand() as s:
        answer = s.sign_in("admin", ADMIN_PASSWORD)
    assert answer.status_code == 200 and answer.json() == {"redirect": "/"}
    cookie = answer.headers["set-cookie"]
    assert cookie.startswith(f"{COOKIE}=")
    assert flags(cookie) == {"httponly", "path=/", "samesite=lax"}  # no Domain, no Secure (http), no Max-Age


def test_in_production_the_cookie_is_secure_prefixed_on_the_parent_remember_keeps_it_30_days() -> None:
    with stand(production=True) as s:
        plain = s.sign_in("admin", ADMIN_PASSWORD).headers["set-cookie"]
        kept = s.sign_in("admin", ADMIN_PASSWORD, remember=True).headers["set-cookie"]
    assert plain.startswith("__Secure-rene_auth=") and kept.startswith("__Secure-rene_auth=")
    assert {"secure", "httponly", "samesite=lax", "domain=rene.example.invalid"} <= flags(plain)
    assert not any(f.startswith("max-age") for f in flags(plain))
    assert f"max-age={30 * 24 * 3600}" in flags(kept)


def test_every_sign_in_makes_a_new_token_and_only_its_hash_is_kept() -> None:
    with stand() as s:
        first, second = s.token("admin", ADMIN_PASSWORD), s.token("admin", ADMIN_PASSWORD)
        assert first != second and len(first) >= 43  # 256 bits, url-safe
        assert set(s.store.sessions) == {token_hash(first), token_hash(second)}
        assert first not in s.store.sessions


def test_a_session_expires_after_twelve_hours_and_two_idle_ones() -> None:
    with stand() as s:
        token = s.token("reviewer", REVIEWER_PASSWORD)
        for _ in range(11):  # busy all day: a request every hour
            s.clock.advance(hours=1)
            assert s.forward("copilot.localhost", "/", token).status_code == 200
        s.clock.advance(hours=1)
        assert s.forward("copilot.localhost", "/api/home", token).status_code == 401  # twelve hours
        assert not s.store.sessions  # the ended session is deleted on the way

        idle = s.token("reviewer", REVIEWER_PASSWORD)
        s.clock.advance(minutes=119)
        assert s.forward("copilot.localhost", "/", idle).status_code == 200
        s.clock.advance(minutes=119)  # the request above reset the inactivity clock
        assert s.forward("copilot.localhost", "/", idle).status_code == 200
        s.clock.advance(minutes=120)
        assert s.forward("copilot.localhost", "/api/home", idle).status_code == 401


def test_remember_lasts_thirty_days_with_no_inactivity_limit() -> None:
    with stand() as s:
        token = s.token("reviewer", REVIEWER_PASSWORD, remember=True)
        s.clock.advance(days=29)
        assert s.forward("copilot.localhost", "/", token).status_code == 200
        s.clock.advance(days=1)
        assert s.forward("copilot.localhost", "/api/home", token).status_code == 401


def test_the_forward_writes_last_seen_at_most_once_a_minute() -> None:
    with stand() as s:
        token = s.token("admin", ADMIN_PASSWORD)
        for _ in range(5):
            s.clock.advance(seconds=10)
            s.forward("copilot.localhost", "/", token)
        assert s.store.touches == 0
        s.clock.advance(seconds=20)
        s.forward("copilot.localhost", "/", token)
        assert s.store.touches == 1


def test_five_wrong_passwords_lock_the_account_fifteen_minutes_even_for_the_right_one() -> None:
    with stand() as s:
        for _ in range(5):
            assert s.sign_in("admin", "a-wrong-password-here").json() == {"code": "invalid"}
        locked = s.sign_in("admin", ADMIN_PASSWORD)
        assert locked.status_code == 429 and locked.json() == {"code": "locked", "retry_after": 900}
        assert locked.headers["retry-after"] == "900"
        # refused unchecked, and not recorded: a flood of refusals writes nothing (the five failures only)
        assert [a.outcome for a in s.store.attempts] == [AttemptOutcome.INVALID] * 5
        s.clock.advance(minutes=14, seconds=59)
        assert s.sign_in("admin", ADMIN_PASSWORD).json()["code"] == "locked"
        s.clock.advance(seconds=1)
        assert s.sign_in("admin", ADMIN_PASSWORD).status_code == 200  # the lock is over
        # by e-mail it is the same account, and the same lock
        s.clock.advance(seconds=1)
        for _ in range(5):
            s.sign_in("ADMIN@cadenza.invalid", "a-wrong-password-here")
        assert s.sign_in("admin", ADMIN_PASSWORD).json()["code"] == "locked"


def test_a_success_clears_the_count_of_failures() -> None:
    with stand() as s:
        for _ in range(4):
            s.sign_in("admin", "a-wrong-password-here")
        assert s.sign_in("admin", ADMIN_PASSWORD).status_code == 200
        s.clock.advance(seconds=1)
        for _ in range(4):
            s.sign_in("admin", "a-wrong-password-here")
        assert s.sign_in("admin", ADMIN_PASSWORD).status_code == 200


def test_one_address_failing_on_many_names_is_throttled() -> None:
    with stand() as s:
        for i in range(20):  # four tries on five names: no account locked
            assert s.sign_in(f"guess-{i % 5}", "a-wrong-password-here").status_code == 401
        throttled = s.sign_in("admin", ADMIN_PASSWORD)
        assert throttled.status_code == 429 and throttled.json()["code"] == "throttled"
        s.clock.advance(minutes=10)
        assert s.sign_in("admin", ADMIN_PASSWORD).status_code == 200


class Counting(Passwords):
    def __init__(self, inner: Passwords) -> None:
        super().__init__(inner.hasher)
        self.checked: list[str | None] = []

    def check(self, digest: str | None, password: str) -> bool:
        self.checked.append(digest)
        return super().check(digest, password)


def test_an_unknown_or_disabled_name_costs_the_same_argon2_work_and_gets_the_same_answer() -> None:
    with stand() as s:
        counting = Counting(s.gate.passwords)
        object.__setattr__(s.gate, "passwords", counting)
        known = s.sign_in("admin", "a-wrong-password-here")
        unknown = s.sign_in("nobody-here", "a-wrong-password-here")
        asyncio.run(s.store.set_disabled("reviewer", True))
        disabled = s.sign_in("reviewer", REVIEWER_PASSWORD)  # the right password, a disabled account
        assert [a.json() for a in (known, unknown, disabled)] == [{"code": "invalid"}] * 3
        assert len(counting.checked) == 3  # one verification each
        # the unknown and the disabled are checked with no digest: against the stand-in (test_passwords.py)
        assert counting.checked[0] is not None and counting.checked[1:] == [None, None]


@pytest.mark.parametrize(
    ("asked", "redirect"),
    [
        ("/stories?story=3", "/stories?story=3"),
        ("https://evil.example.invalid/", "/"),
        ("//evil.example.invalid/", "/"),
        ("/\\evil.example.invalid", "/"),
        ("javascript:alert(1)", "/"),
        ("http://copilot.localhost.evil.example.invalid/", "/"),
        ("http://user@copilot.localhost/", "/"),
        ("http://copilot.localhost/console", "http://copilot.localhost/console"),
        ("http://plane.localhost/", "/"),  # not gated locally: not ours to send back to
        ("/x\nSet-Cookie: a=b", "/"),
        ("", "/"),
    ],
)
def test_the_way_back_stays_on_our_own_names(asked: str, redirect: str) -> None:
    with stand() as s:
        assert s.sign_in("admin", ADMIN_PASSWORD, returnTo=asked).json() == {"redirect": redirect}


def test_in_production_the_way_back_may_be_another_gated_name_never_another_scheme() -> None:
    with stand(production=True) as s:
        to_plane = s.sign_in("admin", ADMIN_PASSWORD, returnTo="https://plane.rene.example.invalid/w/1")
        downgraded = s.sign_in("admin", ADMIN_PASSWORD, returnTo="http://plane.rene.example.invalid/")
        elsewhere = s.sign_in("admin", ADMIN_PASSWORD, returnTo="https://rene.example.invalid.evil.invalid/")
    assert to_plane.json() == {"redirect": "https://plane.rene.example.invalid/w/1"}
    assert downgraded.json() == elsewhere.json() == {"redirect": "/"}


@pytest.mark.parametrize(
    "origin", [None, "https://evil.example.invalid", "http://copilot.localhost:8081", "null"]
)
def test_signing_in_and_out_from_another_origin_is_refused(origin: str | None) -> None:
    with stand() as s:
        headers = {"Origin": origin} if origin else {}
        body = {"username": "admin", "password": ADMIN_PASSWORD}
        refused_in = s.client.post("/auth/sign-in", json=body, headers=headers)
        refused_out = s.client.post("/auth/sign-out", headers=headers)
        assert (refused_in.status_code, refused_in.json()) == (403, {"code": "origin"})
        assert (refused_out.status_code, refused_out.json()) == (403, {"code": "origin"})
        assert not s.store.attempts and "set-cookie" not in refused_in.headers


def test_signing_out_deletes_the_session_and_clears_the_cookie() -> None:
    with stand() as s:
        token = s.token("admin", ADMIN_PASSWORD)
        out = s.client.post("/auth/sign-out", headers={**s.origin, "Cookie": f"{COOKIE}={token}"})
        assert out.json() == {"signed_out": True}
        assert not s.store.sessions
        assert 'rene_auth=""' in out.headers["set-cookie"] and "max-age=0" in flags(out.headers["set-cookie"])
        assert s.forward("copilot.localhost", "/api/home", token).status_code == 401  # the token is dead


def test_the_session_route_says_who_the_cookie_signs_in() -> None:
    with stand() as s:
        token = s.token("reviewer", REVIEWER_PASSWORD)
        mine = s.client.get("/auth/session", headers={"Cookie": f"{COOKIE}={token}"}).json()
        nobody = s.client.get("/auth/session").json()
    assert mine == {
        "gate": True,
        "signed_in": True,
        "username": "reviewer",
        "name": "Hélène Relecture",
        "group": "reviewers",
    }
    assert nobody == {"gate": True, "signed_in": False, "username": None, "name": None, "group": None}


def test_with_the_gate_off_everything_passes_unsigned_and_everyone_is_local() -> None:
    with stand(on=False) as s:
        passed = s.forward("copilot.localhost", "/console/reset", Accept="text/html")
        assert passed.status_code == 200 and not any(h.startswith("remote-") for h in passed.headers)
        assert s.sign_in("admin", ADMIN_PASSWORD).json() == {"code": "gate_off"}
        assert s.client.get("/me").json()["username"] == "local"
        assert s.client.get("/auth/session").json()["gate"] is False


def test_an_invented_token_opens_nothing() -> None:
    with stand() as s:
        s.token("admin", ADMIN_PASSWORD)
        assert s.forward("copilot.localhost", "/api/home", "not-a-real-token").status_code == 401
        assert s.forward("copilot.localhost", "/api/home").status_code == 401  # no cookie at all
