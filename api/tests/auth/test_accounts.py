"""The accounts' command line (app/auth/accounts.py): Authelia's users file imported with its digests as they
are, the local stack's two accounts from `.env`, and the commands that end sessions."""

import argparse
import asyncio

import pytest

from app.auth.accounts import Refused, ensure_env, import_users, parser, run
from app.auth.gate import Refusal, SignedIn, sign_in
from app.auth.gate import Refused as SignInRefused
from app.auth.passwords import Passwords
from app.auth.store import AuthStore
from app.db.models import AuthGroup
from tests.auth.memory import CHEAP, FakeClock, MemoryAuthStore, gate_on, seeded
from tests.auth.test_passwords import authelia_digest

REVIEWER_PASS = "an-invented-reviewer-pass"


def users_file() -> str:
    """Authelia's format (`users: {name: {displayname, email, password, groups, disabled}}`), invented people,
    digests made in the test."""
    digest = authelia_digest(REVIEWER_PASS)
    return f"""
users:
  owner.example:
    displayname: "Owner Example"
    email: Owner@rene.example.invalid
    password: "{digest}"
    groups: [admins, reviewers]
  reviewer-1:
    displayname: "Relecteur Un"
    email: reviewer-1@example.invalid
    password: "{digest}"
    groups: [reviewers]
  gone:
    displayname: "Parti"
    password: "{digest}"
    groups: [reviewers]
    disabled: true
  bcrypt-user:
    password: "$2y$10$abcdefghijklmnopqrstuv"
    groups: [reviewers]
  guest:
    password: "{digest}"
    groups: [guests]
  "with, comma":
    password: "{digest}"
    groups: [reviewers]
"""


def test_the_users_file_imports_with_its_digests_groups_and_disabled_flags() -> None:
    store = MemoryAuthStore()
    report = asyncio.run(import_users(store, users_file()))
    assert report.added == ["owner.example", "reviewer-1", "gone"]
    assert dict(report.skipped) == {
        "bcrypt-user": "its password is not an argon2id digest",
        "guest": "in neither admins nor reviewers",
        "with, comma": "a name René refuses (A-Z a-z 0-9 . _ @ -, at most 64)",
    }
    owner = store.accounts_by_name["owner.example"]
    assert (owner.group, owner.email, owner.display_name) == (
        AuthGroup.ADMINS,
        "owner@rene.example.invalid",
        "Owner Example",
    )
    assert store.accounts_by_name["reviewer-1"].group is AuthGroup.REVIEWERS
    assert store.accounts_by_name["gone"].disabled
    # the reviewer keeps their password: Authelia's digest verifies at René's sign-in
    gate = gate_on(store, FakeClock(), passwords=Passwords())
    assert isinstance(asyncio.run(sign_in(gate, "reviewer-1", REVIEWER_PASS, False, "192.0.2.1")), SignedIn)
    assert asyncio.run(sign_in(gate, "gone", REVIEWER_PASS, False, "192.0.2.1")) == SignInRefused(
        Refusal.INVALID
    )


def test_a_second_import_keeps_what_rene_has_and_never_rolls_a_password_back() -> None:
    store = MemoryAuthStore()
    asyncio.run(import_users(store, users_file()))
    asyncio.run(store.set_password("reviewer-1", "changed-here"))
    again = asyncio.run(import_users(store, users_file()))
    assert again.added == [] and again.kept == ["owner.example", "reviewer-1", "gone"]
    assert store.accounts_by_name["reviewer-1"].password_hash == "changed-here"


def test_not_a_users_file_is_refused() -> None:
    with pytest.raises(Refused):
        asyncio.run(import_users(MemoryAuthStore(), "users: [a, b]"))


ENV = {
    "AUTH_ADMIN_USERNAME": "admin",
    "AUTH_ADMIN_PASSWORD": "a-generated-admin-password",
    "AUTH_REVIEWER_USERNAME": "reviewer",
    "AUTH_REVIEWER_PASSWORD": "a-generated-reviewer-pass",
}


def test_the_local_accounts_come_from_env_once_and_are_never_changed_after() -> None:
    store = MemoryAuthStore()
    assert asyncio.run(ensure_env(store, CHEAP, ENV)) == ["admin", "reviewer"]
    assert store.accounts_by_name["admin"].group is AuthGroup.ADMINS
    assert store.accounts_by_name["reviewer"].display_name == "Reviewer (local)"
    asyncio.run(store.set_password("admin", "set-with-passwd"))
    assert asyncio.run(ensure_env(store, CHEAP, ENV)) == []
    assert store.accounts_by_name["admin"].password_hash == "set-with-passwd"
    assert (
        asyncio.run(ensure_env(MemoryAuthStore(), CHEAP, {"AUTH_ADMIN_USERNAME": "admin"})) == []
    )  # no password


def command(store: AuthStore, *argv: str, env: dict[str, str] | None = None) -> str:
    args: argparse.Namespace = parser().parse_args(list(argv))
    with pytest.MonkeyPatch.context() as patch:
        for key, value in (env or {}).items():
            patch.setenv(key, value)
        return asyncio.run(run(args, store, CHEAP))


def test_passwd_and_disable_end_every_session_and_list_never_shows_a_hash() -> None:
    store = asyncio.run(seeded(MemoryAuthStore()))
    gate = gate_on(store, FakeClock())
    for _ in range(2):
        asyncio.run(sign_in(gate, "reviewer", "an-invented-reviewer-pass", False, "192.0.2.1"))
    assert len(store.sessions) == 2
    out = command(
        store, "passwd", "reviewer", "--password-env", "NEW_PASS", env={"NEW_PASS": "a-brand-new-password"}
    )
    assert out == "password changed for reviewer; sessions ended: 2" and not store.sessions
    asyncio.run(sign_in(gate, "reviewer", "a-brand-new-password", False, "192.0.2.1"))
    assert command(store, "disable", "reviewer") == "disabled reviewer; sessions ended: 1"
    listing = command(store, "list")
    assert "reviewer" in listing and "disabled" in listing and "$argon2" not in listing
    assert command(store, "enable", "reviewer") == "enabled reviewer"


def test_add_refuses_a_short_password_a_bad_name_and_a_twin() -> None:
    store = asyncio.run(seeded(MemoryAuthStore()))
    env = {"P": "a-long-enough-password"}
    with pytest.raises(Refused, match="at least 14"):
        command(store, "add", "new.one", "--group", "reviewers", "--password-env", "S", env={"S": "short"})
    with pytest.raises(Refused, match="username"):
        command(store, "add", "two words", "--group", "reviewers", "--password-env", "P", env=env)
    with pytest.raises(Refused, match="exists"):
        command(store, "add", "admin", "--group", "admins", "--password-env", "P", env=env)
    assert command(store, "add", "new.one", "--group", "reviewers", "--password-env", "P", env=env) == (
        "added new.one (reviewers)"
    )


def test_check_wants_one_enabled_admin() -> None:
    store = asyncio.run(seeded(MemoryAuthStore()))
    assert command(store, "check") == "an enabled admin account exists"
    asyncio.run(store.set_disabled("admin", True))
    with pytest.raises(Refused, match="no enabled admin"):
        command(store, "check")
