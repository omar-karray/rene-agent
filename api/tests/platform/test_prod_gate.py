"""The production gate (ADR-071, ADR-122): who the API believes acted, and the configuration that makes it
true.

`current_user` trusts `Remote-User` (app/activity/scope.py). That trust holds only if (1) the API refuses a
header that is visibly ambiguous, and (2) nothing reaches the API from outside without Traefik first deleting
every `Remote-*` header the client sent, then letting the gate (René's own, app/auth/) set its own. (1) is
tested on the dependency; (2) on the files the server runs: infra/prod/compose.prod.yml merged over
docker-compose.yml the way compose merges them, infra/prod/traefik/dynamic.yml, and the gate's open routes
(app/auth/rules.py); the local stack's twin (infra/traefik/dynamic.yml) too. Offline: the YAML is read,
nothing is started. What the gate answers, route by route: tests/auth/test_forward.py.
"""

import re
from pathlib import Path
from typing import Any

import pytest
import yaml
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.activity.scope import (
    LOCAL,
    REMOTE_EMAIL,
    REMOTE_GROUPS,
    REMOTE_NAME,
    REMOTE_USER,
    acting_user,
    current_user,
)
from app.auth.rules import Access, Names, table
from tests.support import paths

ROOT = paths.REPO
PROD = ROOT / "infra" / "prod"
PUBLIC, LOOPBACK = "websecure", "ops"
REMOTE_HEADERS = {"Remote-User", "Remote-Groups", "Remote-Name", "Remote-Email"}
GATE = "rene-gate@file"


# ── (1) the dependency ───────────────────────────────────────────────────────────────────────────────────


@pytest.fixture
def who() -> TestClient:
    probe = FastAPI(dependencies=[Depends(current_user)])

    @probe.get("/who")
    async def endpoint() -> dict[str, str]:
        return {"user": acting_user()}

    return TestClient(probe)


def test_the_gates_header_names_the_person_and_none_means_local(who: TestClient) -> None:
    assert who.get("/who", headers={"Remote-User": "reviewer-1"}).json() == {"user": "reviewer-1"}
    assert who.get("/who", headers={"remote-user": "reviewer-1"}).json() == {"user": "reviewer-1"}  # any case
    assert who.get("/who").json() == {"user": LOCAL}


def test_a_lookalike_header_is_not_the_gates(who: TestClient) -> None:
    # Traefik strips `Remote-User`; a client's `Remote_User` survives it, so the API must not read it either
    assert who.get("/who", headers={"Remote_User": "mallory"}).json() == {"user": LOCAL}
    assert who.get("/who", headers={"X-Remote-User": "mallory"}).json() == {"user": LOCAL}


def test_two_values_mean_a_clients_header_got_through_and_are_refused(who: TestClient) -> None:
    twice = who.get("/who", headers=[("Remote-User", "mallory"), ("Remote-User", "reviewer-1")])
    # a proxy folds repeated headers into one, comma-separated
    folded = who.get("/who", headers={"Remote-User": "mallory, reviewer-1"})
    assert (twice.status_code, folded.status_code) == (400, 400)


# ── (2) the production configuration ─────────────────────────────────────────────────────────────────────


class Reset:
    """compose's `!reset`: the key is removed from the merged result."""


class Override:
    """compose's `!override`: the value replaces the base's instead of merging with it."""

    def __init__(self, value: Any) -> None:
        self.value = value


class ComposeLoader(yaml.SafeLoader):
    pass


def _reset(loader: yaml.SafeLoader, node: yaml.Node) -> Reset:
    return Reset()


def _override(loader: yaml.SafeLoader, node: yaml.Node) -> Override:
    if isinstance(node, yaml.MappingNode):
        return Override(loader.construct_mapping(node, deep=True))
    if isinstance(node, yaml.SequenceNode):
        return Override(loader.construct_sequence(node, deep=True))
    return Override(loader.construct_scalar(node))  # type: ignore[arg-type]


ComposeLoader.add_constructor("!reset", _reset)
ComposeLoader.add_constructor("!override", _override)


def load(path: Path) -> Any:
    return yaml.load(path.read_text(), Loader=ComposeLoader)  # SafeLoader + two tags


def as_map(value: Any) -> dict[str, Any]:
    """Labels and environment: compose accepts a list of `key=value` or a mapping, and merges them by key."""
    if isinstance(value, dict):
        return dict(value)
    return dict(item.split("=", 1) for item in value or [])


MERGED_BY_KEY = {"labels", "environment"}


def merge_service(base: dict[str, Any], over: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in over.items():
        if isinstance(value, Reset):
            merged.pop(key, None)
        elif isinstance(value, Override):
            merged[key] = value.value
        elif key in MERGED_BY_KEY:
            merged[key] = {**as_map(base.get(key)), **as_map(value)}
        elif key == "volumes":  # merged by target path
            targets = {v.split(":")[1]: v for v in base.get(key, [])}
            targets.update({v.split(":")[1]: v for v in value})
            merged[key] = list(targets.values())
        else:
            merged[key] = value
    return merged


@pytest.fixture(scope="module")
def services() -> dict[str, dict[str, Any]]:
    base = load(ROOT / "docker-compose.yml")["services"]
    over = load(PROD / "compose.prod.yml")["services"]
    merged = dict(base)
    for name, value in over.items():
        if isinstance(value, Reset):
            merged.pop(name)
        else:
            merged[name] = merge_service(base.get(name, {}), value)
    return merged


def traefik_flags(services: dict[str, dict[str, Any]]) -> dict[str, str]:
    command = services["traefik"]["command"]
    return dict(flag.removeprefix("--").split("=", 1) for flag in command if "=" in flag)


def routers(services: dict[str, dict[str, Any]]) -> dict[str, dict[str, str]]:
    found: dict[str, dict[str, str]] = {}
    for service in services.values():
        for key, value in as_map(service.get("labels")).items():
            match = re.fullmatch(r"traefik\.http\.routers\.([^.]+)\.(\w+)", key)
            if match:
                found.setdefault(match[1], {})[match[2]] = value
    return found


def test_every_public_request_loses_its_remote_headers_before_the_gate_sets_them(
    services: dict[str, dict[str, Any]],
) -> None:
    flags = traefik_flags(services)
    public = flags[f"entrypoints.{PUBLIC}.http.middlewares"].split(",")
    assert public[:2] == ["remote-strip@file", GATE]  # order matters: strip, then the gate
    assert flags[f"entrypoints.{LOOPBACK}.http.middlewares"].split(",")[0] == "remote-strip@file"

    for dynamic in (PROD / "traefik" / "dynamic.yml", ROOT / "infra" / "traefik" / "dynamic.yml"):
        middlewares = load(dynamic)["http"]["middlewares"]
        stripped = middlewares["remote-strip"]["headers"]["customRequestHeaders"]
        assert stripped == dict.fromkeys(REMOTE_HEADERS, ""), dynamic  # an empty value deletes the header
        gate = middlewares["rene-gate"]["forwardAuth"]
        assert gate["address"] == "http://copilot-api:8000/auth/forward", dynamic  # the stack's network
        assert set(gate["authResponseHeaders"]) == REMOTE_HEADERS, dynamic
    # every header the API reads as the gate's (`current_user`, `GET /me`) is one the strip deletes first
    assert {REMOTE_USER, REMOTE_NAME, REMOTE_EMAIL, REMOTE_GROUPS} == REMOTE_HEADERS


Services = dict[str, dict[str, Any]]


def test_no_router_listens_on_plain_http_and_none_on_all_entry_points(services: Services) -> None:
    flags = traefik_flags(services)
    assert flags["entrypoints.web.http.redirections.entrypoint.to"] == PUBLIC
    for name, router in routers(services).items():
        # a router without `entrypoints` would listen on every entry point, port 80 included
        assert router.get("entrypoints") in {PUBLIC, LOOPBACK}, name
        if router["entrypoints"] == LOOPBACK:
            assert "localhost" in router["rule"], name  # the loopback routers keep the local names


def test_only_traefik_publishes_and_only_80_and_443_beyond_loopback(services: Services) -> None:
    # Docker's published ports bypass ufw: this list is the containers' firewall
    published = {name: s["ports"] for name, s in services.items() if s.get("ports")}
    assert set(published) == {"traefik"}
    public = [p for p in published["traefik"] if not str(p).startswith("127.0.0.1:")]
    assert sorted(public) == ["443:443", "80:80"]


def test_every_service_has_a_pulled_image_a_restart_policy_a_health_check_and_a_memory_limit(
    services: dict[str, dict[str, Any]],
) -> None:
    for name, service in services.items():
        assert "build" not in service and service.get("image"), name  # nothing built on the server
        assert service.get("mem_limit"), name
        assert service.get("restart") in {"unless-stopped", "no"}, name
        if service["restart"] != "no":  # one-shot jobs (Plane's migrator) have no health to check
            assert service.get("healthcheck", {}).get("test"), name


def test_silo_holds_both_apps_files_and_stays_private(services: Services) -> None:
    # silo, not R2, in production (owner, 2026-12-07): Plane's browser uploads need a presigned POST
    silo = services["silo"]
    assert not silo.get("ports") and silo["mem_limit"] and silo["restart"] == "unless-stopped"
    assert services["silo-init"]["restart"] == "no"  # creates our bucket at first start, as locally
    silo_routers = {
        key.split(".")[3]: value
        for key, value in as_map(silo["labels"]).items()
        if key.startswith("traefik.http.routers.") and key.endswith(".entrypoints")
    }
    assert silo_routers and set(silo_routers.values()) == {LOOPBACK}  # its console: never public
    assert as_map(services["copilot-api"]["environment"])["S3_ENDPOINT_URL"] == "http://silo:9000"
    plane = as_map(services["plane-api"]["environment"])
    assert plane["USE_MINIO"] == "1" and plane["AWS_S3_ENDPOINT_URL"] == "http://plane-minio:9000"
    assert plane["MINIO_ENDPOINT_SSL"] == "1"  # presigned URLs in https on the public name


def test_the_links_rene_gives_open_on_the_public_names(services: Services) -> None:
    # A work item's link or the inbox's opens in the reader's browser: never the local `*.localhost` default
    api = as_map(services["copilot-api"]["environment"])
    assert api["PLANE_PUBLIC_URL"] == "https://plane.${PUBLIC_DOMAIN}"
    assert api["MAILPIT_PUBLIC_URL"] == "https://mail.${PUBLIC_DOMAIN}"
    # René's sign-in page and its Origin check; the gate on whatever the .env says; one cookie for every name
    assert api["WEB_PUBLIC_URL"] == "https://app.${PUBLIC_DOMAIN}"
    assert (api["AUTH_GATE"], api["AUTH_COOKIE_DOMAIN"]) == ("on", "${PUBLIC_DOMAIN}")


def test_a_first_visit_to_plane_fits_its_own_rate_limit(services: Services) -> None:
    # Plane's frontend loads ~340 script files on a cold start; its image's 300 a minute per visitor sent the
    # page itself a 429 on a reviewer's first visit (2026-12-09): our copy of its Caddyfile raises the limit
    mounts = services["plane-web"]["volumes"]
    assert "./infra/plane/plane-web.Caddyfile:/etc/caddy/Caddyfile:ro" in mounts
    caddyfile = (ROOT / "infra" / "plane" / "plane-web.Caddyfile").read_text()
    assert int(re.search(r"events (\d+)", caddyfile)[1]) >= 1000  # type: ignore[index]
    # and the browser keeps those files (hashed names), on both the local and the public asset routes
    assets = routers(services)
    assert assets["plane-assets"]["middlewares"] == "plane-assets-cache"
    assert assets["plane-assets-pub"]["middlewares"] == "plane-assets-cache"
    labels = as_map(services["plane-proxy"]["labels"])
    cache = "traefik.http.middlewares.plane-assets-cache.headers.customresponseheaders.Cache-Control"
    assert labels[cache] == "public, max-age=86400"


def test_the_gate_denies_by_default_and_opens_only_the_listed_routes() -> None:
    # ported from Authelia's `bypass` rules (beta.1), plus René's own sign-in page and its two POSTs
    names = Names(app="app.p.invalid", parent="p.invalid", scheme="https")
    opened = sorted(
        (sorted(r.hosts), sorted(r.paths), r.prefixes, sorted(r.methods))
        for r in table(names)
        if r.access is Access.OPEN
    )
    assert opened == [
        (["app.p.invalid"], ["/api/auth/session"], (), ["GET", "HEAD"]),  # who is signed in, read by the API
        (["app.p.invalid"], ["/api/auth/sign-in", "/api/auth/sign-out"], (), ["POST"]),
        (["app.p.invalid"], ["/api/health/live"], (), ["GET", "HEAD"]),  # the uptime probe
        (["app.p.invalid"], ["/connexion", "/icon.svg"], ("/_next/static/",), ["GET", "HEAD"]),  # the page
        (["p.invalid"], [], (), []),  # the parent: a redirect only
    ]
    # every other rule names a group (never « anyone signed in »), or refuses everyone
    assert all(
        r.access in {Access.MEMBERS, Access.ADMINS, Access.DENIED}
        for r in table(names)
        if r.access is not Access.OPEN
    )


def test_authelia_is_gone_and_no_public_router_asks_the_gate_twice(services: Services) -> None:
    assert "authelia" not in services
    for name, router in routers(services).items():
        assert GATE not in router.get("middlewares", "").split(","), name  # the entry point asks, once


def test_locally_renes_routers_are_gated_and_the_loopback_entry_point_is_not() -> None:
    local = load(ROOT / "docker-compose.yml")["services"]
    found = routers(local)
    for name in ("copilot-web-pub", "copilot-api-pub"):
        assert found[name]["entrypoints"] == "web" and found[name]["middlewares"].split(",")[0] == GATE, name
    for name in ("copilot-web", "copilot-api"):
        assert found[name]["entrypoints"] == LOOPBACK and GATE not in found[name].get("middlewares", ""), name
    flags = traefik_flags(local)
    assert flags["entrypoints.web.http.middlewares"] == "remote-strip@file"
    assert flags[f"entrypoints.{LOOPBACK}.http.middlewares"] == OPS_CHAIN
    assert "127.0.0.1:8081:8081" in local["traefik"]["ports"]  # loopback only


# ── The security review's fixes (2026-12-12) ─────────────────────────────────────────────────────────────

DYNAMICS = (PROD / "traefik" / "dynamic.yml", ROOT / "infra" / "traefik" / "dynamic.yml")
OPS_CHAIN = "remote-strip@file,ops-identity@file"
RATE = "sign-in-rate@file"


def test_the_gate_judges_by_traefiks_own_forwarded_headers_never_a_clients(services: Services) -> None:
    for dynamic in DYNAMICS:
        assert load(dynamic)["http"]["middlewares"]["rene-gate"]["forwardAuth"]["trustForwardHeader"] is False
    # and no entry point trusts a client's X-Forwarded-* either, in production or locally
    for flags in (traefik_flags(services), traefik_flags(load(ROOT / "docker-compose.yml")["services"])):
        loose = [f for f in flags if "forwardedheaders" in f.lower() or "proxyprotocol" in f.lower()]
        assert loose == [], loose  # no forwardedHeaders.trustedIPs, no forwardedHeaders.insecure


def test_the_loopback_entry_point_names_its_requests_ops_after_the_strip(services: Services) -> None:
    local = load(ROOT / "docker-compose.yml")["services"]
    for flags, public in ((traefik_flags(services), PUBLIC), (traefik_flags(local), "web")):
        assert flags[f"entrypoints.{LOOPBACK}.http.middlewares"] == OPS_CHAIN  # the strip first, then `ops`
        assert "ops-identity" not in flags[f"entrypoints.{public}.http.middlewares"]  # never on a gated entry
    for dynamic in DYNAMICS:
        identity = load(dynamic)["http"]["middlewares"]["ops-identity"]["headers"]["customRequestHeaders"]
        assert identity == {"Remote-User": "ops", "Remote-Groups": "admins"}, dynamic


def test_the_sign_in_has_its_own_rate_limited_router_with_the_same_numbers_everywhere(
    services: Services,
) -> None:
    limits = [load(dynamic)["http"]["middlewares"]["sign-in-rate"]["rateLimit"] for dynamic in DYNAMICS]
    assert limits[0] == limits[1] and limits[0]["average"] > 0 and limits[0]["period"]
    public = routers(services)["copilot-sign-in-pub"]
    assert public["rule"] == "Host(`app.${PUBLIC_DOMAIN}`) && Path(`/api/auth/sign-in`)"
    assert public["entrypoints"] == PUBLIC and public["middlewares"].split(",")[0] == RATE
    local = routers(load(ROOT / "docker-compose.yml")["services"])["copilot-sign-in"]
    assert local["rule"] == "Host(`copilot.localhost`) && Path(`/api/auth/sign-in`)"
    assert local["middlewares"].split(",")[:2] == [RATE, GATE]  # the limit before the gate's forward call


def test_the_local_accounts_passwords_never_enter_the_api_container(services: Services) -> None:
    local = as_map(load(ROOT / "docker-compose.yml")["services"]["copilot-api"]["environment"])
    for env in (local, as_map(services["copilot-api"]["environment"])):
        # `env_file: .env` holds them; an empty `environment` value overrides it (make migrate pipes them)
        assert env["AUTH_ADMIN_PASSWORD"] == env["AUTH_REVIEWER_PASSWORD"] == ""
    makefile = (ROOT / "Makefile").read_text()
    assert "| $(COMPOSE) exec -T copilot-api python -m app.auth.accounts ensure-env" in makefile


def test_the_api_trusts_forwarded_headers_from_the_proxy_only() -> None:
    dockerfile = (ROOT / "api" / "Dockerfile").read_text()
    assert '"*"' not in dockerfile and "--forwarded-allow-ips" not in dockerfile
    assert "ENV FORWARDED_ALLOW_IPS=172.16.0.0/12,192.168.0.0/16" in dockerfile
    env = as_map(load(ROOT / "docker-compose.yml")["services"]["copilot-api"]["environment"])
    assert env["FORWARDED_ALLOW_IPS"] == "${FORWARDED_ALLOW_IPS:-172.16.0.0/12,192.168.0.0/16}"


def test_no_address_or_secret_is_written_in_the_production_files() -> None:
    ipv4 = re.compile(r"\b(?!127\.0\.0\.1\b)(?:\d{1,3}\.){3}\d{1,3}\b")
    for path in sorted(PROD.rglob("*")):
        if path.is_file():
            text = path.read_text()
            assert not ipv4.search(text), path
            assert "BEGIN OPENSSH PRIVATE KEY" not in text and "$argon2id$v=" not in text, path
