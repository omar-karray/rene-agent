"""The gate's logic (ADR-122): signing in, the session behind a cookie, and the forward-auth's verdict.

Everything here reads and writes through an injected `Gate` (store, passwords, clock, policy, names), so the
tests drive it on an in-memory store and a fake clock; `routes.py` only turns its answers into HTTP.

**Signing in.** In this order: the address's throttle, the account's lock (both refuse before any password
work, and are not recorded: a flood of refusals writes nothing), then exactly one argon2 verification, whoever
the name belongs to (an unknown or disabled account is checked against a stand-in digest: same work, same
answer). Then a new random token: a new session on every sign-in, so a token planted before it is worth
nothing, and the session behind the cookie the browser presented ends.

**One at a time per account and per address** (the security review, 2026-12-12). The checks are made twice:
once at once (a locked account is refused without waiting), then again inside the sign-in's turn
(`regulation.Regulator.turn`: the account's and the address's locks, an argon2 slot) and the store's
`serialized` (Postgres advisory locks, for another process), which lasts until the outcome is recorded. So a
burst of fifty parallel tries runs exactly as fifty tries in a row would: five verifications, then « locked ».

**The lock, per address once known.** An address the account signed in from before (`known_good`, within the
attempts kept) counts only its own failures: a stranger's guesses lock the account for strangers, not for its
owner. `python -m app.auth.accounts unlock <username>` lifts a lock by hand.

**What an attempt records.** The account's username when one matched, else `<unknown>`: never what was
typed (a password typed in the name field must not land in a table). An unknown name still locks after five
failures, kept in memory by its hash (`regulation.UnknownNames`): the answers never tell which names exist.

**The forward.** Traefik's question, « may this request pass? », answered from the rules table and the cookie:
open → pass, unsigned; no rule or `denied` → refused; signed in and in an allowed group → pass, with the
person's `Remote-*` headers; otherwise a browser's page load is sent to the sign-in page (or to its « access
denied » view) and anything else gets 401 / 403, which the web turns into the « session expirée » view.
"""

import hashlib
import secrets
from dataclasses import dataclass, field
from datetime import datetime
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
from app.auth.regulation import Busy, Regulator, name_key
from app.auth.rules import SIGN_IN_PAGE, Access, Names, Rule, decide, host_of, table
from app.auth.store import Account, AuthStore
from app.db.models import AttemptOutcome

COOKIE = "rene_auth"  # over http (the local stack)
SECURE_COOKIE = f"__Secure-{COOKIE}"  # over https: a browser keeps it only from a secure origin
UNKNOWN = "<unknown>"  # an attempt's username when no account matched (the CHECK on accounts refuses < >)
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
    regulator: Regulator = field(default_factory=Regulator)  # the process's one (`routes.REGULATOR`)

    @property
    def rules(self) -> tuple[Rule, ...]:
        return table(self.names)


def cookie_name(scheme: str) -> str:
    """The session cookie's name: `__Secure-rene_auth` over https, `rene_auth` over http. Read everywhere the
    cookie is (the routes; the web reads none)."""
    return SECURE_COOKIE if scheme == "https" else COOKIE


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
    BUSY = "busy"  # too many sign-ins at once in the process: try again in a moment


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
    """What was typed, as the gate looks it up: printable, trimmed, at most 64 characters."""
    return "".join(c for c in login if c.isprintable()).strip()[:USERNAME_CHARS]


async def sign_in(
    gate: Gate, login: str, password: str, remember: bool, address: str, presented: str | None = None
) -> SignedIn | Refused:
    """One try; `presented`: the token of the cookie the browser sent, ended on success."""
    now, policy, store, regulator = gate.clock(), gate.policy, gate.store, gate.regulator
    typed = attempt_name(login)
    account = await store.find_account(typed) if typed else None
    if regulator.sweep_due(now, policy.sweep_every):
        await store.sweep(now, now - policy.inactivity, now - policy.attempts_kept)

    if refused := await regulated(gate, account, typed, address, now):
        return refused
    who = account.username if account else f"{UNKNOWN}{name_key(typed)}"  # never the typed text, even here
    keys = (f"account:{who}", f"address:{address}")
    try:
        async with regulator.turn(policy.busy_wait, *keys), store.serialized(*keys):
            now = gate.clock()
            if refused := await regulated(gate, account, typed, address, now):
                return refused  # someone else's failure, recorded while this one waited its turn
            usable = account is not None and not account.disabled
            digest = account.password_hash if usable and account else None
            matched = await regulator.run(lambda: gate.passwords.check(digest, password))
            if not (matched and usable and account):
                await failed(gate, account, typed, address, now)
                return Refused(Refusal.INVALID)
            await store.record(account.username, address, AttemptOutcome.OK, now)
    except Busy:
        return Refused(Refusal.BUSY, seconds_until(now + policy.busy_wait, now))

    if presented:
        await store.end_session(token_hash(presented))  # the browser's previous session, if it had one
    token = new_token()
    times = SessionTimes(
        created_at=now, last_seen_at=now, expires_at=now + policy.lifetime(remember), remember=remember
    )
    await store.create_session(token_hash(token), account.id, times)
    return SignedIn(token, account, times)


async def regulated(
    gate: Gate, account: Account | None, typed: str, address: str, now: datetime
) -> Refused | None:
    """The address's throttle, then the account's lock (an unknown name's from memory): a refusal, or None."""
    policy, store = gate.policy, gate.store
    throttled = address_throttled_until(
        await store.address_failures(address, now - policy.address_window, policy.address_max_failures),
        now,
        policy,
    )
    if throttled:
        return Refused(Refusal.THROTTLED, seconds_until(throttled, now))
    if account is None:
        failures = gate.regulator.unknown.failures(typed)
    else:
        known = await store.known_good(account.username, address, now - policy.attempts_kept)
        failures = await store.account_failures(
            account.username, now - policy.lock_horizon, policy.max_failures, address if known else None
        )
    locked = account_locked_until(failures, policy)
    if locked and locked > now:
        return Refused(Refusal.LOCKED, seconds_until(locked, now))
    return None


async def failed(gate: Gate, account: Account | None, typed: str, address: str, now: datetime) -> None:
    """A wrong password, an unknown or a disabled name: one `invalid` attempt (an unknown name's as
    `<unknown>`, and in memory under its hash, so it locks like a real one)."""
    if account is None:
        gate.regulator.unknown.fail(typed, now, gate.policy.lock_horizon, gate.policy.max_failures)
    await gate.store.record(account.username if account else UNKNOWN, address, AttemptOutcome.INVALID, now)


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
