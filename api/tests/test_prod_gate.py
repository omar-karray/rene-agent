"""The production gate (ADR-071): who the API believes acted, and the configuration that makes it true.

`current_user` trusts `Remote-User` (app/activity/scope.py). That trust holds only if (1) the API refuses a
header that is visibly ambiguous, and (2) in production nothing reaches the API from outside without Traefik
first deleting every `Remote-*` header the client sent, then letting the gate (Authelia) set its own. (1) is
tested on the dependency; (2) on the files the server runs: infra/prod/compose.prod.yml merged over
docker-compose.yml the way compose merges them, infra/prod/traefik/dynamic.yml and
infra/prod/authelia/configuration.yml. Offline: the YAML is read, nothing is started.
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

ROOT = Path(__file__).resolve().parents[2]
PROD = ROOT / "infra" / "prod"
PUBLIC, LOOPBACK = "websecure", "ops"
REMOTE_HEADERS = {"Remote-User", "Remote-Groups", "Remote-Name", "Remote-Email"}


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
    assert public[:2] == ["remote-strip@file", "authelia@file"]  # order matters: strip, then the gate
    assert flags[f"entrypoints.{LOOPBACK}.http.middlewares"].split(",")[0] == "remote-strip@file"

    middlewares = load(PROD / "traefik" / "dynamic.yml")["http"]["middlewares"]
    stripped = middlewares["remote-strip"]["headers"]["customRequestHeaders"]
    assert stripped == dict.fromkeys(REMOTE_HEADERS, "")  # an empty value deletes the header in Traefik
    gate = middlewares["authelia"]["forwardAuth"]
    assert gate["address"].startswith("http://authelia:9091/")
    assert set(gate["authResponseHeaders"]) == REMOTE_HEADERS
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
    # the account menu's sign-out: Authelia's portal, back to René (inside the session cookie's domain)
    assert api["AUTH_PUBLIC_URL"] == "https://auth.${PUBLIC_DOMAIN}"
    assert api["WEB_PUBLIC_URL"] == "https://app.${PUBLIC_DOMAIN}"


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


def test_authelia_denies_by_default_and_opens_only_the_listed_routes() -> None:
    config = load(PROD / "authelia" / "configuration.yml")
    rules = config["access_control"]["rules"]
    assert config["access_control"]["default_policy"] == "deny"
    bypass = [(r["domain"], tuple(r.get("resources", []))) for r in rules if r["policy"] == "bypass"]
    assert bypass == [
        ('auth.{{ env "PUBLIC_DOMAIN" }}', ()),  # the portal
        ('{{ env "PUBLIC_DOMAIN" }}', ()),  # the parent: a redirect only
        ('app.{{ env "PUBLIC_DOMAIN" }}', ("^/api/health/live$",)),  # the uptime probe
    ]
    # every other rule names a group, never « anyone signed in »
    assert all(r.get("subject") for r in rules if r["policy"] != "bypass")


def test_the_sign_in_page_wears_renes_logo_and_favicon(services: Services) -> None:
    # Authelia's asset overrides (4.39: `server.asset_path`, `logo.png` and `favicon.ico`), mounted read-only
    config = load(PROD / "authelia" / "configuration.yml")
    target = config["server"]["asset_path"].rstrip("/")
    assert f"./infra/prod/authelia/assets:{target}:ro" in services["authelia"]["volumes"]
    assets = PROD / "authelia" / "assets"
    assert (assets / "logo.png").read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    assert (assets / "favicon.ico").read_bytes().startswith(b"\x00\x00\x01\x00")  # an icon resource
    assert config["theme"] == "auto"  # light or dark as the system says, like René's own « Système »


def test_the_example_users_file_holds_no_usable_hash() -> None:
    users = load(PROD / "authelia" / "users.example.yml")["users"]
    for user in users.values():
        assert not user["password"].startswith("$argon2")
        assert user["email"].endswith(".invalid")


IMAGES = {".png", ".ico"}  # the sign-in page's logo and favicon (infra/prod/authelia/assets/)


def test_no_address_or_secret_is_written_in_the_production_files() -> None:
    ipv4 = re.compile(r"\b(?!127\.0\.0\.1\b)(?:\d{1,3}\.){3}\d{1,3}\b")
    for path in sorted(PROD.rglob("*")):
        if path.is_file() and path.suffix not in IMAGES:
            text = path.read_text()
            assert not ipv4.search(text), path
            assert "BEGIN OPENSSH PRIVATE KEY" not in text and "$argon2id$v=" not in text, path
