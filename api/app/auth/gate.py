"""The gate's logic (ADR-122): signing in, the session behind a cookie, and the forward-auth's verdict.

Everything here reads and writes through an injected `Gate` (store, passwords, clock, policy, names), so the
tests drive it on an in-memory store and a fake clock; `routes.py` only turns its answers into HTTP.

**Signing in.** In this order: the address's throttle, the account's lock (both refuse before any password
work, and are recorded as such, not as failures), then exactly one argon2 verification, whoever the name
belongs to (an unknown or disabled account is checked against a stand-in digest: same work, same answer).
Then a new random token: a new session on every sign-in, so a token planted before it is worth nothing.

**The forward.** Traefik's question, « may this request pass? », answered from the rules table and the cookie:
open → pass, unsigned; no rule or `denied` → refused; signed in and in an allowed group → pass, with the
person's `Remote-*` headers; otherwise a browser's page load is sent to the sign-in page (or to its « access
denied » view) and anything else gets 401 / 403, which the web turns into the « session expirée » view.
"""

import hashlib
import secrets
from dataclasses import dataclass
from enum import StrEnum
from urllib.parse import quote, urlencode, urlsplit

from app.activity.scope import REMOTE_EMAIL, REMOTE_GROUPS, REMOTE_NAME, REMOTE_USER, USERNAME_CHARS
from app.auth.passwords import Passwords
from app.auth.policy import (
    Clock,
    Policy,
    SessionTimes,
    account_locked_until,
    address_throttled_until,
    due_for_touch,
    seconds_until,
    session_alive,
)
from app.auth.rules import SIGN_IN_PAGE, Access, Names, Rule, decide, host_of, table
from app.auth.store import Account, AuthStore
from app.db.models import AttemptOutcome

COOKIE = "rene_auth"
TOKEN_BYTES = 32  # 256 bits
RETURN_CHARS = 2048
TEXT_SAFE = " ,.'@-_()"  # left as they are in a name or an e-mail header


@dataclass(frozen=True)
class Gate:
    store: AuthStore
    passwords: Passwords
    clock: Clock
    policy: Policy
    names: Names
    on: bool = True  # AUTH_GATE: off, the forward lets everything through unsigned (the ungated stack)

    @property
    def rules(self) -> tuple[Rule, ...]:
        return table(self.names)


def new_token() -> str:
    return secrets.token_urlsafe(TOKEN_BYTES)


def token_hash(token: str) -> str:
    """What the database keeps of a token: its SHA-256 (a stolen table opens no session)."""
    return hashlib.sha256(token.encode()).hexdigest()


# ── Signing in ───────────────────────────────────────────────────────────────────────────────────────────


class Refusal(StrEnum):
    """The sign-in's machine-readable refusals; the web words them (no customer-facing text from the API)."""

    INVALID = "invalid"  # wrong name or password: which one is never said
    LOCKED = "locked"  # this account: too many failures, wait
    THROTTLED = "throttled"  # this address: too many failures, wait


@dataclass(frozen=True)
class Refused:
    code: Refusal
    retry_after: int | None = None  # seconds


@dataclass(frozen=True)
class SignedIn:
    token: str
    account: Account
    times: SessionTimes


def attempt_name(login: str) -> str:
    """What was typed, as an attempt records it: printable, trimmed, at most 64 characters."""
    return "".join(c for c in login if c.isprintable()).strip()[:USERNAME_CHARS]


async def sign_in(gate: Gate, login: str, password: str, remember: bool, address: str) -> SignedIn | Refused:
    now, policy, store = gate.clock(), gate.policy, gate.store
    typed = attempt_name(login)
    account = await store.find_account(typed) if typed else None
    key = account.username if account else typed  # one lock per account, whether named or e-mailed
    await store.sweep(now, now - policy.inactivity, now - policy.attempts_kept)

    throttled = address_throttled_until(
        await store.address_failures(address, now - policy.address_window, policy.address_max_failures),
        now,
        policy,
    )
    if throttled:
        await store.record(key, address, AttemptOutcome.THROTTLED, now)
        return Refused(Refusal.THROTTLED, seconds_until(throttled, now))
    locked = account_locked_until(
        await store.account_failures(key, now - policy.lock_horizon, policy.max_failures), policy
    )
    if locked and locked > now:
        await store.record(key, address, AttemptOutcome.LOCKED, now)
        return Refused(Refusal.LOCKED, seconds_until(locked, now))

    usable = account is not None and not account.disabled
    matched = await gate.passwords.verify(account.password_hash if usable and account else None, password)
    if not (matched and usable and account):
        await store.record(key, address, AttemptOutcome.INVALID, now)
        return Refused(Refusal.INVALID)

    token = new_token()
    times = SessionTimes(
        created_at=now, last_seen_at=now, expires_at=now + policy.lifetime(remember), remember=remember
    )
    await store.create_session(token_hash(token), account.id, times)
    await store.record(key, address, AttemptOutcome.OK, now)
    return SignedIn(token, account, times)


async def signed_in(gate: Gate, token: str | None) -> Account | None:
    """The account behind a cookie's token, while its session lives and the account is enabled; None
    otherwise (an ended session is deleted on the way). The forward's fast path: one indexed lookup, and a
    write at most once a minute."""
    if not token:
        return None
    digest = token_hash(token)
    found = await gate.store.session(digest)
    if found is None:
        return None
    now = gate.clock()
    if found.account.disabled or not session_alive(found.times, now, gate.policy):
        await gate.store.end_session(digest)
        return None
    if due_for_touch(found.times, now, gate.policy):
        await gate.store.touch(digest, now)
    return found.account


async def sign_out(gate: Gate, token: str | None) -> None:
    if token:
        await gate.store.end_session(token_hash(token))


# ── Where to go after signing in ─────────────────────────────────────────────────────────────────────────


def safe_return(value: str | None, names: Names) -> str:
    """`returnTo`, when it stays on our own names: a path of René (`/stories?story=3`), or an address on a
    name the gate covers (`https://plane.<parent>/…`). Anything else (another site, `//host`, a backslash, a
    scheme other than the site's, a control character) is the home page: never an open redirect."""
    if not value or len(value) > RETURN_CHARS or any(not c.isprintable() for c in value) or "\\" in value:
        return "/"
    if value.startswith("/"):
        return value if not value.startswith("//") else "/"
    parts = urlsplit(value)
    if parts.scheme != names.scheme or not parts.netloc or "@" in parts.netloc:
        return "/"
    return value if host_of(parts.netloc) in names.gated else "/"


def sign_in_address(names: Names, query: dict[str, str]) -> str:
    """René's sign-in page with its query: on the app's own name, whatever name asked."""
    return f"{names.scheme}://{names.app}{SIGN_IN_PAGE}?{urlencode(query)}"


# ── The forward ──────────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Asked:
    """What Traefik asks about: the original request, as its `X-Forwarded-*` headers and cookie say."""

    host: str
    uri: str  # path and query, as sent
    method: str
    token: str | None
    navigation: bool  # a browser loading a page (not a script's call)


@dataclass(frozen=True)
class Verdict:
    status: int  # 200 pass, 302 to the sign-in page, 401 sign in first, 403 refused
    code: str | None = None  # why, for 401 / 403 (`session_required`, `denied`)
    location: str | None = None
    person: Account | None = None  # the `Remote-*` headers' source, on 200


async def forward(gate: Gate, asked: Asked) -> Verdict:
    if not gate.on:
        return Verdict(200)
    path = urlsplit(asked.uri).path or "/"
    rule = decide(gate.rules, asked.host, path, asked.method)
    if rule is None or rule.access is Access.DENIED:
        return Verdict(403, "denied")
    if rule.access is Access.OPEN:
        return Verdict(200)
    account = await signed_in(gate, asked.token)
    if account is None:
        if not asked.navigation:
            return Verdict(401, "session_required")
        return Verdict(302, location=sign_in_address(gate.names, {"rd": back_to(gate.names, asked)}))
    if not rule.admits(account.group):
        if not asked.navigation:
            return Verdict(403, "denied")
        return Verdict(302, location=sign_in_address(gate.names, {"state": "denied"}))
    return Verdict(200, person=account)


def back_to(names: Names, asked: Asked) -> str:
    """Where the sign-in sends the browser back: the path on René's own name, the whole address elsewhere."""
    uri = asked.uri if asked.uri.startswith("/") else "/"
    if host_of(asked.host) == names.app:
        return uri
    return f"{names.scheme}://{host_of(asked.host)}{uri}"


def remote_headers(account: Account) -> list[tuple[str, str]]:
    """The person as the app reads them (`app/activity/scope.py`, `me.py`): `Remote-User` and `Remote-Groups`
    always, the name and e-mail when the account has them, percent-encoded in UTF-8 (« H%C3%A9l%C3%A8ne »):
    a header is ASCII on the way, and only the gate writes these (Traefik deletes a client's), so `me.py`
    decodes them without doubt. The username needs nothing: its characters are ASCII by the column's CHECK."""
    headers = [(REMOTE_USER, account.username), (REMOTE_GROUPS, account.group.value)]
    if account.display_name:
        headers.append((REMOTE_NAME, quote(account.display_name, safe=TEXT_SAFE)))
    if account.email:
        headers.append((REMOTE_EMAIL, quote(account.email, safe=TEXT_SAFE)))
    return headers
