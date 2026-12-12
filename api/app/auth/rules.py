"""The forward-auth's table (ADR-122): per host, path and method, who may pass. Deny by default.

Ported from Authelia's `access_control` (its `configuration.yml` in v2.0.0-beta.1), with René's
own sign-in in place of Authelia's portal. Read top to bottom, the first matching rule decides; no rule, no
entry. In production (a cookie domain, the parent name) the table covers every public name:

    <parent>                        open      it only redirects to app.<parent>
    app.  /api/auth/forward…        denied    Traefik asks it on the stack's network, never through the gate
    app.  /api/auth/… not clean     denied    `%66orward` is `forward` once the API decodes it
    app.  /connexion, /_next/static/…, /icon.svg   GET   open   the sign-in page and its assets
    app.  /api/auth/sign-in, /api/auth/sign-out    POST  open   signing in and out
    app.  /api/auth/session         GET       open      the sign-in page asks who is signed in
    app.  /api/health/live          GET       open      an uptime probe: « alive », no data, no person
    traefik.                        admins              the Traefik dashboard
    app., plane., mail.             admins and reviewers

Locally there is no parent: a browser refuses a cookie on `localhost` itself (a reserved top-level name), so
the cookie is host-only and the table covers René's own name only (`copilot.localhost`); Plane and Mailpit
stay ungated, as before (docker-compose.yml routes only René through the gate).

An open rule matches only a clean path (no `..`, `//`, `%`, `;`, backslash): what is open is a fixed list of
names, and a path dressed to look like one of them while reaching another route is never let through
unsigned. `/_next/static/` stays open by prefix: the sign-in page needs its scripts and styles before anyone
is signed in, and they are the build's public files (no data, no person).
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from urllib.parse import urlsplit

from app.core.settings import Settings
from app.db.models import AuthGroup

READS = frozenset({"GET", "HEAD"})
SIGN_IN_PAGE = "/connexion"
AUTH = "/api/auth/"
FORWARD = "/api/auth/forward"


class Access(StrEnum):
    OPEN = "open"  # no session needed; the request reaches the app with no `Remote-*` header
    MEMBERS = "members"  # admins and reviewers
    ADMINS = "admins"
    DENIED = "denied"  # nobody, signed in or not


ALLOWED: dict[Access, frozenset[AuthGroup]] = {
    Access.MEMBERS: frozenset({AuthGroup.ADMINS, AuthGroup.REVIEWERS}),
    Access.ADMINS: frozenset({AuthGroup.ADMINS}),
}


@dataclass(frozen=True)
class Rule:
    hosts: frozenset[str]
    access: Access
    why: str
    paths: frozenset[str] = frozenset()  # exact paths; with `prefixes` empty too: every path
    prefixes: tuple[str, ...] = ()
    methods: frozenset[str] = frozenset()  # empty: every method
    dressed: bool = False  # matches only a path that is not clean (`%`, `..`, `;`, …)

    def matches(self, host: str, path: str, method: str) -> bool:
        if host not in self.hosts or (self.methods and method not in self.methods):
            return False
        if (self.access is Access.OPEN or self.dressed) and clean(path) == self.dressed:
            return False
        if not self.paths and not self.prefixes:
            return True
        return path in self.paths or path.startswith(self.prefixes)

    def admits(self, group: AuthGroup) -> bool:
        return group in ALLOWED.get(self.access, frozenset())


@dataclass(frozen=True)
class Names:
    """The names the gate covers. `parent`: the cookie's domain in production (one sign-in for every name
    under it); None locally, where the cookie is host-only and only `app` is gated."""

    app: str
    parent: str | None = None
    scheme: str = "http"

    def under(self, label: str) -> frozenset[str]:
        return frozenset({f"{label}.{self.parent}"}) if self.parent else frozenset()

    @property
    def members(self) -> frozenset[str]:
        return frozenset({self.app}) | self.under("plane") | self.under("mail")

    @property
    def admins(self) -> frozenset[str]:
        return self.under("traefik")

    @property
    def gated(self) -> frozenset[str]:
        """Every name a sign-in may send the browser back to."""
        return self.members | self.admins | (frozenset({self.parent}) if self.parent else frozenset())


def names_of(settings: Settings) -> Names:
    web = urlsplit(settings.web_public_url.strip())
    parent = host_of(settings.auth_cookie_domain.lstrip(".")) or None
    return Names(app=host_of(web.netloc), parent=parent, scheme=web.scheme or "http")


def table(names: Names) -> tuple[Rule, ...]:
    app = frozenset({names.app})

    def opened(why: str, *paths: str, prefix: str | None = None, methods: frozenset[str] = READS) -> Rule:
        return Rule(app, Access.OPEN, why, frozenset(paths), (prefix,) if prefix else (), methods)

    rules = [
        Rule(app, Access.DENIED, "Traefik asks it on the stack's network, not the gate", prefixes=(FORWARD,)),
        Rule(app, Access.DENIED, "a dressed path under the sign-in's routes", prefixes=(AUTH,), dressed=True),
        opened("the sign-in page and its assets", SIGN_IN_PAGE, "/icon.svg", prefix="/_next/static/"),
        opened("signing in and out", "/api/auth/sign-in", "/api/auth/sign-out", methods=frozenset({"POST"})),
        opened("the sign-in page asks who is signed in", "/api/auth/session"),
        opened("an uptime probe: « alive », no data, no person", "/api/health/live"),
        Rule(names.admins, Access.ADMINS, "the Traefik dashboard"),
        Rule(names.members, Access.MEMBERS, "René, Plane and Mailpit: every signed-in person"),
    ]
    if names.parent:
        rules.insert(0, Rule(frozenset({names.parent}), Access.OPEN, "the parent only redirects to app."))
    return tuple(rule for rule in rules if rule.hosts)


def decide(rules: Iterable[Rule], host: str, path: str, method: str) -> Rule | None:
    """The first rule matching the request, or None: refused (deny by default)."""
    host, method = host_of(host), method.upper()
    return next((rule for rule in rules if rule.matches(host, path, method)), None)


def host_of(netloc: str) -> str:
    """`App.Example.invalid:443.` → `app.example.invalid`: lower case, no port, no trailing dot, no user."""
    host = netloc.rpartition("@")[2].strip().lower()
    if not host.startswith("["):
        host = host.partition(":")[0]
    return host.rstrip(".")


UNCLEAN = re.compile(r"//|/\.\.?(/|$)|[%;\\]|[\x00-\x1f\x7f]")


def clean(path: str) -> bool:
    """An absolute path with no dot segment, empty segment, escape, `;` (a path parameter: `..;/` is a dot
    segment to some servers) or control character."""
    return path.startswith("/") and not UNCLEAN.search(path)
