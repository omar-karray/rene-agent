"""System overview (T0.4): one probe per component of the stack, run concurrently, for the console.

Each probe has its own short timeout and turns any failure into a `down` card, so one slow service never
blocks the page. Probes read versions and counts only: no secret, no customer text, no write (the ones
`/health` also needs live in `app/probes.py`). Components not built yet are listed as `planned` with the task
that will add them, so the page is also a map of the plan.
"""

import asyncio
from collections.abc import Awaitable, Callable
from typing import Annotated, Literal

import httpx
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app import __version__
from app.core import brand
from app.core.embeddings import (
    EMBEDDING_DIM,
    EMBEDDING_MODEL,
    cached_model_bytes,
    get_embedder,
    own_server,
    server_config,
)
from app.core.links import ToolLinks, tool_links
from app.core.llm import LLMRouter
from app.core.settings import Settings, get_settings
from app.core.storage import Storage
from app.llm_routes import get_llm_router
from app.probes import PgProbe, probe_mailpit, probe_plane, probe_postgres, timed
from app.storage_routes import get_storage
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


async def _timed[T](coro: Awaitable[T]) -> tuple[T, int]:
    return await timed(coro, PROBE_TIMEOUT_S)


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
    storage: Storage,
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
        version = info.pop("version", "") or None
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
                },
            }
        )

    async def mailpit() -> Component:
        info, ms = await _timed(probe_mailpit(client, s.mailpit_url))
        return COMPONENTS["mailpit"].model_copy(
            update={
                "status": "ok",
                "latency_ms": ms,
                "version": info.version,
                "details": {
                    "messages": str(info.messages),
                    "unread": str(info.unread),
                    "tagged plane": str(info.tagged_plane),
                },
            }
        )

    async def plane() -> Component:
        info, ms = await _timed(probe_plane(client, s))
        hook = last_delivery()
        return COMPONENTS["plane"].model_copy(
            update={
                "status": "ok" if info.key_ok and info.setup_done else "degraded",
                "latency_ms": ms,
                "version": info.version,
                "details": {
                    "workspace": s.plane_workspace_slug,
                    "api key": "valid" if info.key_ok else f"refused (HTTP {info.key_status})",
                    "projects": "?" if info.projects is None else str(info.projects),
                    "last webhook": f"{hook['event']}/{hook['action']} at {hook['received_at']}"
                    if hook
                    else "none since API start",
                },
            }
        )

    async def storage_client() -> Component:
        report, ms = await _timed(storage.health())
        backends = {b["backend"]: b for b in report["backends"]}
        details = {"active": report["active"]}
        for name, b in backends.items():
            details[name] = b["status"] if not b["error"] else f"{b['status']}: {b['error']}"
        active_ok = backends[report["active"]]["status"] == "ok"
        return COMPONENTS["storage-client"].model_copy(
            update={"status": "ok" if active_ok else "down", "latency_ms": ms, "details": details}
        )

    async def embeddings() -> Component:
        """The configured runtime (ADR-055): the model server serving the embedding model, or the model's
        files in the volume for the in-process fallback."""
        base = COMPONENTS["embeddings"]
        if s.embeddings_backend == "server":
            h = await llm.server_health(server_config(s, llm.env))
            status: Status = "ok" if h.status == "ok" else "down" if h.status == "unreachable" else "degraded"
            details = {"backend": "model server", "model": h.model, "dimension": str(EMBEDDING_DIM)}
            details["server"] = "its own (EMBEDDINGS_URL)" if own_server(llm.env) else "the self-hosted LLM's"
            details["health"] = h.status if not h.detail else f"{h.status}: {h.detail}"
            return base.model_copy(update={"status": status, "latency_ms": h.latency_ms, "details": details})
        size = await asyncio.to_thread(cached_model_bytes, s.embeddings_cache_dir)
        if not size:
            return base.model_copy(
                update={
                    "status": "down",
                    "details": {
                        "backend": "in process",
                        "model": EMBEDDING_MODEL,
                        "fix": "make embeddings-pull",
                    },
                }
            )
        loaded = get_embedder.cache_info().currsize > 0
        return base.model_copy(
            update={
                "status": "ok",
                "details": {
                    "backend": "in process",
                    "model": EMBEDDING_MODEL,
                    "dimension": str(EMBEDDING_DIM),
                    "files": f"{size / 1e9:.1f} GB in the volume",
                    "in this process": "loaded" if loaded else "loads on first use",
                },
            }
        )

    def published(card_id: str, url: str) -> Callable[[], Awaitable[Component]]:
        """A public site: 200 = open to all, a redirect to Cloudflare Access = behind its login."""

        async def check() -> Component:
            response, ms = await _timed(client.get(url, follow_redirects=False))
            if response.status_code == 200:
                status, access = "ok", "public"
            elif response.is_redirect and ".cloudflareaccess.com/" in response.headers.get("location", ""):
                status, access = "ok", "Cloudflare Access (login)"
            else:
                status, access = "degraded", f"HTTP {response.status_code}"
            base = COMPONENTS[card_id]
            return base.model_copy(
                update={"status": status, "latency_ms": ms, "details": {"access": access, **base.details}}
            )

        return check

    def llm_card(provider: str) -> Component:
        """A provider's card; the self-hosted one named after where it runs (`LOCAL_LLM_LABEL`, TC.21), never
        after the server product, which can change without René noticing."""
        card = COMPONENTS[f"llm-{provider}"]
        if provider != "local":
            return card
        return card.model_copy(update={"name": f"{llm.configs['local'].label} · self-hosted"})

    async def llm_cards() -> list[Component]:
        report = await llm.health()
        cards = []
        for h in report["providers"]:
            card = llm_card(h["provider"])
            status: Status = (
                "ok" if h["status"] == "ok" else "down" if h["status"] == "unreachable" else "degraded"
            )
            details = {
                "model": h["model"],
                "health": h["status"],
                **({"detail": h["detail"]} if h["detail"] else {}),
            }
            if llm.locked(h["provider"]):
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
        "storage-client": storage_client,
        "embeddings": embeddings,
        "docs-site": published("docs-site", s.docs_site_url),
        "cadenza-wiki": published("cadenza-wiki", s.cadenza_wiki_url),
    }
    cards = dict(
        zip(probes, await asyncio.gather(*(_probe(COMPONENTS[k], f) for k, f in probes.items())), strict=True)
    )
    try:
        ai = await asyncio.wait_for(llm_cards(), PROBE_TIMEOUT_S + 6)
    except Exception as e:
        ai = [_down(llm_card(p), e) for p in ("local", "mistral", "replay")]
    api = COMPONENTS["api"].model_copy(update={"status": "ok", "version": api_version})
    for card_id, url in (("docs-site", s.docs_site_url), ("cadenza-wiki", s.cadenza_wiki_url)):
        cards[card_id] = cards[card_id].model_copy(update={"url": url})  # from settings, down or not
    components = [cards["traefik"], cards["web"], api, *(cards[k] for k in list(probes)[2:]), *ai, *PLANNED]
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
        _c(
            "storage-client",
            "Storage client",
            "data",
            "Our s3 / local backends, switchable at runtime (PUT /storage/active)",
        ),
        _c(
            "docs-site",
            "Thiga docs site",
            "edge",
            f"How {brand.NAME} is built, in English and French (the brief's Documentation deliverable)",
            source="docs/site",
            deploy="Workers Builds on main; make docs-deploy for a quick fix",
        ),
        _c(
            "cadenza-wiki",
            "Cadenza wiki",
            "edge",
            "The fictional company's internal wiki (seed/docs), read by the agent",
            source="seed/site",
            deploy="make cadenza-deploy",
        ),
        _c(
            "embeddings",
            "Embeddings",
            "ai",
            "EmbeddingGemma 768-d, on the self-hosted model server (or in process), never a cloud API",
        ),
        # named at probe time from LOCAL_LLM_LABEL (`llm_card`): « Mac mini · self-hosted » today
        _c("llm-local", "Self-hosted model", "ai", "Self-hosted model (any OpenAI-compatible server)"),
        _c("llm-mistral", "Mistral API", "ai", "Cloud model, behind PII redaction"),
        _c("llm-replay", "Replay", "ai", "Recorded LLM answers: offline demo fallback"),
    )
}

PLANNED = [
    _c("prefect", "Prefect", "apps", "Scheduled flows (digest, re-ingest)", task="TS.1"),
    _c("bookstack", "BookStack", "integrations", "Product wiki (Cadenza docs)", task="TS.1"),
]


@router.get("/system/overview")
async def system_overview(
    settings: Annotated[Settings, Depends(get_settings)],
    llm: Annotated[LLMRouter, Depends(get_llm_router)],
    storage: Annotated[Storage, Depends(get_storage)],
) -> Overview:
    async with httpx.AsyncClient(timeout=httpx.Timeout(PROBE_TIMEOUT_S, connect=2.0)) as client:
        return await collect(settings, client, llm, storage, api_version=__version__)


@router.get("/system/links")
async def system_links(settings: Annotated[Settings, Depends(get_settings)]) -> ToolLinks:
    """The two tools Flux opens in a new tab (TU.10): read from the settings, no service is reached."""
    return tool_links(settings)
