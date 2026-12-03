"""System overview (T0.4): one probe per component of the stack, run concurrently, for the console.

Each probe has its own short timeout and turns any failure into a `down` card, so one slow service never
blocks the page. Probes read versions and counts only: no secret, no customer text, no write. Components not
built yet are listed as `planned` with the task that will add them, so the page is also a map of the plan.
"""

import asyncio
import time
from collections.abc import Awaitable, Callable
from typing import Annotated, Literal

import httpx
import psycopg
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app import __version__
from app.core.llm import CloudRedactionRequired, LLMRouter
from app.core.settings import Settings, get_settings
from app.llm_routes import get_llm_router
from app.webhooks import last_delivery

Layer = Literal["edge", "apps", "data", "integrations", "ai"]
Status = Literal["ok", "degraded", "down", "planned"]
PROBE_TIMEOUT_S = 4.0

router = APIRouter(tags=["system"])


class Component(BaseModel):
    id: str
    name: str
    layer: Layer
    role: str
    status: Status
    latency_ms: int | None = None
    version: str | None = None
    url: str | None = None
    details: dict[str, str] = {}


class Overview(BaseModel):
    components: list[Component]
    active_llm: str
    counts: dict[str, int]


PgProbe = Callable[[str], Awaitable[dict[str, str]]]


async def probe_postgres(dsn: str) -> dict[str, str]:
    """Server version, pgvector version and database size (read-only queries)."""
    url = dsn.replace("postgresql+psycopg://", "postgresql://", 1)
    async with await psycopg.AsyncConnection.connect(url, connect_timeout=3) as conn:
        cur = await conn.execute(
            "SELECT current_setting('server_version'),"
            " (SELECT extversion FROM pg_extension WHERE extname = 'vector'),"
            " pg_size_pretty(pg_database_size(current_database())), current_database()"
        )
        row = await cur.fetchone()
    if row is None:
        raise RuntimeError("no row")
    return {
        "version": str(row[0]),
        "pgvector": str(row[1] or "missing"),
        "size": str(row[2]),
        "db": str(row[3]),
    }


async def _timed[T](coro: Awaitable[T]) -> tuple[T, int]:
    t0 = time.monotonic()
    result = await asyncio.wait_for(coro, PROBE_TIMEOUT_S)
    return result, round((time.monotonic() - t0) * 1000)


def _down(base: Component, error: BaseException) -> Component:
    detail = f"{type(error).__name__}: {error}"[:200] if str(error) else type(error).__name__
    return base.model_copy(update={"status": "down", "details": {**base.details, "error": detail}})


async def _probe(base: Component, check: Callable[[], Awaitable[Component]]) -> Component:
    try:
        return await check()
    except Exception as e:  # any failure of one probe = that card is down, the page still renders
        return _down(base, e)


async def collect(
    settings: Settings,
    client: httpx.AsyncClient,
    llm: LLMRouter,
    *,
    api_version: str,
    pg_probe: PgProbe = probe_postgres,
) -> Overview:
    s = settings

    async def traefik() -> Component:
        base = COMPONENTS["traefik"]
        host = {"Host": "traefik.localhost"}
        (version, overview), ms = await _timed(
            asyncio.gather(
                client.get(f"{s.traefik_url}/api/version", headers=host),
                client.get(f"{s.traefik_url}/api/overview", headers=host),
            )
        )
        routers = overview.json()["http"]["routers"]
        errors = int(routers.get("errors", 0)) + int(routers.get("warnings", 0))
        return base.model_copy(
            update={
                "status": "ok" if errors == 0 else "degraded",
                "latency_ms": ms,
                "version": version.json().get("Version"),
                "details": {"http routers": str(routers.get("total")), "errors + warnings": str(errors)},
            }
        )

    async def web() -> Component:
        response, ms = await _timed(client.get(f"{s.web_url}/"))
        response.raise_for_status()
        return COMPONENTS["web"].model_copy(update={"status": "ok", "latency_ms": ms})

    async def postgres() -> Component:
        info, ms = await _timed(pg_probe(s.database_url.get_secret_value()))
        status: Status = "ok" if info.get("pgvector") not in (None, "missing") else "degraded"
        version = (info.pop("version", "") or "").split(" ")[0] or None  # "16.16 (Debian …)" → "16.16"
        return COMPONENTS["postgres"].model_copy(
            update={"status": status, "latency_ms": ms, "version": version, "details": info}
        )

    async def silo() -> Component:
        response, ms = await _timed(client.get(f"{s.s3_endpoint_url}/minio/health/live"))
        response.raise_for_status()
        return COMPONENTS["silo"].model_copy(
            update={
                "status": "ok",
                "latency_ms": ms,
                "version": response.headers.get("server"),
                "details": {
                    "buckets": f"uploads (Plane), {s.s3_bucket} (ours)",
                    "our client": "S2, not built",
                },
            }
        )

    async def mailpit() -> Component:
        response, ms = await _timed(client.get(f"{s.mailpit_url}/api/v1/info"))
        response.raise_for_status()
        info = response.json()
        tags = info.get("Tags") or {}
        return COMPONENTS["mailpit"].model_copy(
            update={
                "status": "ok",
                "latency_ms": ms,
                "version": info.get("Version"),
                "details": {
                    "messages": str(info.get("Messages", 0)),
                    "unread": str(info.get("Unread", 0)),
                    "tagged plane": str(tags.get("plane", 0)),
                },
            }
        )

    async def plane() -> Component:
        key = {"X-API-Key": s.plane_api_key.get_secret_value()}
        (instance, me, projects), ms = await _timed(
            asyncio.gather(
                client.get(f"{s.plane_base_url}/api/instances/"),
                client.get(f"{s.plane_base_url}/api/v1/users/me/", headers=key),
                client.get(
                    f"{s.plane_base_url}/api/v1/workspaces/{s.plane_workspace_slug}/projects/", headers=key
                ),
            )
        )
        info = instance.json().get("instance") or {}
        body = projects.json() if projects.status_code == 200 else {}
        rows = body.get("results", body) if isinstance(body, dict) else body
        hook = last_delivery()
        key_ok = me.status_code == 200
        return COMPONENTS["plane"].model_copy(
            update={
                "status": "ok" if key_ok and info.get("is_setup_done", True) else "degraded",
                "latency_ms": ms,
                "version": info.get("current_version"),
                "details": {
                    "workspace": s.plane_workspace_slug,
                    "api key": "valid" if key_ok else f"refused (HTTP {me.status_code})",
                    "projects": str(len(rows)) if isinstance(rows, list) else "?",
                    "last webhook": f"{hook['event']}/{hook['action']} at {hook['received_at']}"
                    if hook
                    else "none since API start",
                },
            }
        )

    async def llm_cards() -> list[Component]:
        report = await llm.health()
        cards = []
        for h in report["providers"]:
            card = COMPONENTS[f"llm-{h['provider']}"]
            status: Status = (
                "ok" if h["status"] == "ok" else "down" if h["status"] == "unreachable" else "degraded"
            )
            details = {
                "model": h["model"],
                "health": h["status"],
                **({"detail": h["detail"]} if h["detail"] else {}),
            }
            if h["provider"] == "mistral":
                try:
                    llm.client("mistral")
                except CloudRedactionRequired:
                    details["in the app"] = "locked until PII redaction (TT.1)"
            if h["provider"] == report["active"]:
                details["active"] = "yes"
            cards.append(
                card.model_copy(update={"status": status, "latency_ms": h["latency_ms"], "details": details})
            )
        replay = report["replay"]
        cards.append(
            COMPONENTS["llm-replay"].model_copy(
                update={
                    "status": "ok",
                    "details": {
                        "recordings": str(replay["recordings"]),
                        "recording": "on" if replay["recording"] else "off",
                        **({"active": "yes"} if report["active"] == "replay" else {}),
                    },
                }
            )
        )
        return cards

    probes = {
        "traefik": traefik,
        "web": web,
        "postgres": postgres,
        "silo": silo,
        "mailpit": mailpit,
        "plane": plane,
    }
    results = await asyncio.gather(*(_probe(COMPONENTS[k], f) for k, f in probes.items()))
    try:
        ai = await asyncio.wait_for(llm_cards(), PROBE_TIMEOUT_S + 6)
    except Exception as e:
        ai = [_down(COMPONENTS[k], e) for k in ("llm-local", "llm-mistral", "llm-replay")]
    api = COMPONENTS["api"].model_copy(update={"status": "ok", "version": api_version})
    components = [*results[:2], api, *results[2:], *ai, *PLANNED]
    counts = {
        status: sum(1 for c in components if c.status == status)
        for status in ("ok", "degraded", "down", "planned")
    }
    return Overview(components=components, active_llm=llm.active, counts=counts)


def _c(id: str, name: str, layer: Layer, role: str, url: str | None = None, **details: str) -> Component:
    return Component(id=id, name=name, layer=layer, role=role, status="planned", url=url, details=details)


COMPONENTS: dict[str, Component] = {
    c.id: c
    for c in (
        _c(
            "traefik",
            "Traefik",
            "edge",
            "Only HTTP entry point, routes *.localhost",
            "http://traefik.localhost",
        ),
        _c(
            "web",
            "copilot-web",
            "apps",
            "Next.js UI (product screens + this console)",
            "http://copilot.localhost",
        ),
        _c(
            "api",
            "copilot-api",
            "apps",
            "FastAPI + LangGraph: graphs, LLM layer, webhooks",
            "http://copilot.localhost/api/docs",
        ),
        _c("postgres", "Postgres + pgvector", "data", "Our data, embeddings, LangGraph checkpoints"),
        _c("silo", "silo (S3)", "data", "Object storage shared with Plane", "http://storage.localhost"),
        _c(
            "mailpit",
            "Mailpit",
            "integrations",
            "Customer inbox (SMTP + API) and Plane's mail",
            "http://mail.localhost",
        ),
        _c(
            "plane",
            "Plane",
            "integrations",
            "Backlog: work items, intake, comments, webhooks",
            "http://plane.localhost",
        ),
        _c("llm-local", "Mac mini · LM Studio", "ai", "Self-hosted model (OpenAI-compatible API)"),
        _c("llm-mistral", "Mistral API", "ai", "Cloud model, behind PII redaction"),
        _c("llm-replay", "Replay", "ai", "Recorded LLM answers: offline demo fallback"),
    )
}

PLANNED = [
    _c("embeddings", "Embeddings", "ai", "In-process fastembed, google/embeddinggemma-300m", task="T1.2"),
    _c("storage-client", "Storage client", "data", "Our s3/local backends on silo", task="S2"),
    _c("docs-site", "Docs site", "edge", "Starlight on Cloudflare Pages (public)", task="S4"),
    _c("prefect", "Prefect", "apps", "Scheduled flows (digest, re-ingest)", task="TS.1"),
    _c("bookstack", "BookStack", "integrations", "Product wiki (Cadenza docs)", task="TS.1"),
]


@router.get("/system/overview")
async def system_overview(
    settings: Annotated[Settings, Depends(get_settings)],
    llm: Annotated[LLMRouter, Depends(get_llm_router)],
) -> Overview:
    async with httpx.AsyncClient(timeout=httpx.Timeout(PROBE_TIMEOUT_S, connect=2.0)) as client:
        return await collect(settings, client, llm, api_version=__version__)
