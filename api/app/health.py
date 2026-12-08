"""Liveness and readiness (T0.4).

`GET /health/live`: the process answers. Instant and checks nothing external: the Docker healthcheck and
`depends_on` use it, so a slow Plane or an unreachable Mac mini never marks the container unhealthy.

`GET /health`: can the product serve? One check per dependency, all concurrent, each bounded by
`CHECK_TIMEOUT_S`, so the answer comes in under ~4 s even with a dependency blackholed. 200 when the status
is `ok` or `degraded`, 503 when it is `down`; the JSON body is the same both ways.

Required: the database, the active storage backend and the active LLM provider. Mailpit, Plane and the
inactive providers are not: ingestion and the push degrade without them, the app still serves.
Details are short French text for the "État du système" page: never a secret, never an error message
(it may carry a host or a DSN), only the error's type.
"""

import asyncio
from collections.abc import Awaitable, Mapping, Sequence
from datetime import UTC, datetime
from typing import Annotated, Any, Literal, get_args

import httpx
from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel

from app import __version__
from app.core.llm import LLMRouter, ModelProvider, ProviderName
from app.core.settings import Settings, get_settings
from app.core.storage import Storage
from app.llm_routes import Router as LLMDep
from app.probes import MailpitInfo, PgProbe, PlaneInfo, probe_mailpit, probe_plane, probe_postgres, timed
from app.storage_routes import StorageDep

CheckId = Literal["database", "storage", "mailpit", "plane", "llm_local", "llm_mistral", "llm_replay"]
CheckStatus = Literal["ok", "degraded", "down", "disabled"]
OverallStatus = Literal["ok", "degraded", "down"]
Verdict = tuple[CheckStatus, str | None]  # a check's status and detail, before id, label and latency

CHECK_TIMEOUT_S = 3.5  # per check; they run concurrently, so it bounds the whole call
MODEL_PROVIDERS: tuple[ModelProvider, ...] = get_args(ModelProvider)
LLM_CHECKS: dict[ProviderName, CheckId] = {
    "local": "llm_local",
    "mistral": "llm_mistral",
    "replay": "llm_replay",
}
LABELS: dict[CheckId, str] = {
    "database": "Base de données",
    "storage": "Stockage",  # suffixed with the active backend, see STORAGE_LABELS
    "mailpit": "Messagerie (Mailpit)",
    "plane": "Backlog (Plane)",
    "llm_local": "Modèle local",
    "llm_mistral": "Mistral",
    "llm_replay": "Rejeu",
}
STORAGE_LABELS = {"s3": "Stockage (silo)", "local": "Stockage (local)"}
LOCKED = "verrouillé jusqu'à la pseudonymisation (TT.1)"
NOT_SET = "non configuré"

router = APIRouter(tags=["health"])


class Check(BaseModel):
    id: CheckId
    label: str
    status: CheckStatus
    required: bool
    latency_ms: int | None = None
    detail: str | None = None


class LLMState(BaseModel):
    active: ProviderName
    model: str | None


class Readiness(BaseModel):
    status: OverallStatus
    version: str
    checked_at: datetime
    llm: LLMState
    checks: list[Check]


# ── Status rules (pure) ─────────────────────────────────────────────────────────────────────────────


def required_checks(active_llm: ProviderName) -> frozenset[CheckId]:
    """What the app cannot serve without: its data, its files, and the model that answers right now."""
    return frozenset({"database", "storage", LLM_CHECKS[active_llm]})


def overall_status(checks: Sequence[Check]) -> OverallStatus:
    """`down` if a required check is down, else `degraded` if any check is down or degraded, else `ok`.

    `disabled` never counts: it is a choice (the cloud provider is locked), not a failure.
    """
    if any(c.required and c.status == "down" for c in checks):
        return "down"
    if any(c.status in ("down", "degraded") for c in checks):
        return "degraded"
    return "ok"


def http_status(status: OverallStatus) -> int:
    """503 only when the app cannot serve: load balancers and scripts read the code, the UI reads the body."""
    return 503 if status == "down" else 200


def failure_detail(error: BaseException, limit_s: float) -> str:
    if isinstance(error, TimeoutError):
        return f"pas de réponse en {limit_s:g} s".replace(".", ",")
    return f"injoignable ({type(error).__name__})"


def _count(n: int, singular: str, plural: str) -> str:
    return f"{n} {singular if n <= 1 else plural}"


def database_verdict(info: Mapping[str, str]) -> Verdict:
    if info["pgvector"] == "missing":
        return "degraded", f"PostgreSQL {info['version']}, extension pgvector absente"
    return "ok", f"PostgreSQL {info['version']}, pgvector {info['pgvector']}"


def storage_verdict(health: Mapping[str, Any]) -> Verdict:
    """The active backend's entry of `Storage.health()`: its `error` is a type and a key, no credential."""
    match health["status"]:
        case "ok":
            return "ok", None
        case "unreachable":
            return "down", f"injoignable ({health['error']})"
        case _:
            return "down", f"mal configuré ({health['error']})"


def mailpit_verdict(info: MailpitInfo) -> Verdict:
    messages = _count(info.messages, "message", "messages")
    return "ok", f"{messages}, {_count(info.unread, 'non lu', 'non lus')}"


def plane_verdict(info: PlaneInfo) -> Verdict:
    if not info.key_ok:
        return "degraded", f"clé d'API refusée (HTTP {info.key_status})"
    if not info.setup_done:
        return "degraded", "instance pas encore configurée"
    return "ok", _count(info.projects or 0, "projet", "projets")


def provider_verdict(
    health: Mapping[str, Any] | None, *, locked: bool, failure: str | None = None, unset: bool = False
) -> Verdict:
    """One model provider, from its entry of `LLMRouter.health()` (None when that call failed: `failure`).

    A locked provider is `disabled` whatever `/models` says: the app refuses it, at startup and at runtime,
    so it is never the active one. So is an inactive provider that is not set up (`unset`: no key, no URL in
    `.env`): a choice, not a failure (since TT.1 Mistral is never locked, only possibly not configured).
    """
    if locked:
        return "disabled", LOCKED
    if unset:
        return "disabled", NOT_SET
    if health is None:
        return "down", failure
    match health["status"]:
        case "ok":
            return "ok", health["model"]
        case "unreachable":
            return "down", f"injoignable ({health['detail']})"
        case "model_missing":
            return "down", f"modèle {health['model']} non servi"
        case _:
            return "down", f"mal configuré ({health['detail']})"


def replay_verdict(recordings: int, *, active: bool) -> Verdict:
    """Empty, replay answers nothing: `down` if it is the active provider.

    Inactive and empty, it is not set up yet (recordings come with `make demo-bake`, T9.4): `disabled`,
    so a healthy stack does not read `degraded`.
    """
    if recordings:
        return "ok", _count(recordings, "réponse enregistrée", "réponses enregistrées")
    return ("down" if active else "disabled"), "aucune réponse enregistrée"


def llm_state(llm: LLMRouter) -> LLMState:
    model = None if llm.active == "replay" else llm.configs[llm.active].model or None
    return LLMState(active=llm.active, model=model)


# ── Checks ──────────────────────────────────────────────────────────────────────────────────────────


async def collect_checks(
    settings: Settings,
    client: httpx.AsyncClient,
    llm: LLMRouter,
    storage: Storage,
    *,
    pg_probe: PgProbe = probe_postgres,
    limit_s: float = CHECK_TIMEOUT_S,
) -> list[Check]:
    """Every check, concurrently. A failing or slow dependency is one `down` check, never a failed call."""
    required = required_checks(llm.active)
    labels = {**LABELS, "storage": STORAGE_LABELS[storage.active]}

    def check(check_id: CheckId, verdict: Verdict, latency_ms: int | None = None) -> Check:
        status, detail = verdict
        return Check(
            id=check_id,
            label=labels[check_id],
            status=status,
            required=check_id in required,
            latency_ms=latency_ms,
            detail=detail,
        )

    async def bounded(check_id: CheckId, probe: Awaitable[Verdict]) -> Check:
        try:
            verdict, ms = await timed(probe, limit_s)
        except Exception as e:
            return check(check_id, ("down", failure_detail(e, limit_s)))
        return check(check_id, verdict, ms)

    async def database() -> Verdict:
        return database_verdict(await pg_probe(settings.database_url.get_secret_value()))

    async def active_storage() -> Verdict:
        report = await storage.health()
        return storage_verdict(next(b for b in report["backends"] if b["backend"] == report["active"]))

    async def mailpit() -> Verdict:
        return mailpit_verdict(await probe_mailpit(client, settings.mailpit_url))

    async def plane() -> Verdict:
        return plane_verdict(await probe_plane(client, settings))

    async def models() -> list[Check]:
        # One `LLMRouter.health()` call probes both providers; it already turns network errors into
        # statuses, so only a server that accepts the connection and then stalls ends up in `failure`.
        try:
            report: dict[str, Any] = await asyncio.wait_for(llm.health(), limit_s)
            failure = None
        except Exception as e:
            report, failure = {"providers": []}, failure_detail(e, limit_s)
        health = {h["provider"]: h for h in report["providers"]}
        checks: list[Check] = []
        for name in MODEL_PROVIDERS:
            h = health.get(name)
            unset = name != llm.active and not llm.configs[name].configured
            verdict = provider_verdict(h, locked=llm.locked(name), failure=failure, unset=unset)
            latency = h["latency_ms"] if h and verdict[0] != "disabled" else None
            checks.append(check(LLM_CHECKS[name], verdict, latency))
        # Recordings are files on local disk: counted directly, so a stalled provider never hides them.
        replay = replay_verdict(llm.replay.count(), active=llm.active == "replay")
        return [*checks, check("llm_replay", replay)]

    services, model_checks = await asyncio.gather(
        asyncio.gather(
            bounded("database", database()),
            bounded("storage", active_storage()),
            bounded("mailpit", mailpit()),
            bounded("plane", plane()),
        ),
        models(),
    )
    return [*services, *model_checks]


async def run_checks(
    settings: Annotated[Settings, Depends(get_settings)], llm: LLMDep, storage: StorageDep
) -> list[Check]:
    """The live checks, as a dependency: endpoint tests swap in fake ones."""
    async with httpx.AsyncClient(timeout=httpx.Timeout(CHECK_TIMEOUT_S, connect=2.0)) as client:
        return await collect_checks(settings, client, llm, storage)


# ── Endpoints ───────────────────────────────────────────────────────────────────────────────────────


@router.get("/health/live")
async def liveness() -> dict[str, str]:
    """The process answers. Checks nothing external (Docker healthcheck, `depends_on`, `make status`)."""
    return {"status": "ok", "service": "copilot-api", "version": __version__}


@router.get("/health", responses={503: {"model": Readiness, "description": "A required dependency is down"}})
async def readiness(
    response: Response, llm: LLMDep, checks: Annotated[list[Check], Depends(run_checks)]
) -> Readiness:
    """Readiness: every dependency the agent needs, the active LLM, and one overall status."""
    status = overall_status(checks)
    response.status_code = http_status(status)
    return Readiness(
        status=status,
        version=__version__,
        checked_at=datetime.now(UTC).replace(microsecond=0),
        llm=llm_state(llm),
        checks=checks,
    )
