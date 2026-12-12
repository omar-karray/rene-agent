"""Process settings (T0.4), read from the environment (`.env` through docker compose).

Secrets are typed as `SecretStr` so they never appear in a repr, a log line or an API response.
The LLM layer keeps reading its own keys (`app/core/llm.py`), so a provider switch never needs a restart.
"""

from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.assistant.tools.sets.names import ToolSetChoice

# api/app/core/settings.py → the repository root, when the API runs outside docker.
_REPO_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    database_url: SecretStr = SecretStr("")
    mailpit_url: str = "http://mailpit:8025"
    smtp_host: str = "mailpit"  # seeding and the weekly digest send through Mailpit's SMTP
    smtp_port: int = 1025
    support_inbox: str = "support@cadenza.test"
    plane_base_url: str = "http://plane-proxy"
    plane_api_key: SecretStr = SecretStr("")
    plane_workspace_slug: str = "cadenza"
    plane_project: str = "CAD"  # identifier of the project ingest reads (created by `make seed`)
    # object storage (S2, app/core/storage.py): silo today, R2 = other endpoint and keys
    storage_backend: Literal["s3", "local"] = "s3"
    s3_endpoint_url: str = "http://silo:9000"
    s3_region: str = "us-east-1"
    s3_access_key_id: str = "po-copilot"
    s3_secret_access_key: SecretStr = SecretStr("")
    s3_bucket: str = "po-copilot"
    local_storage_dir: Path = Path("var/storage")
    # embeddings (ADR-055, app/core/embeddings.py): `server` = a self-hosted model server (`EMBEDDINGS_URL`,
    # else the `local` provider's `LOCAL_LLM_URL`, ADR-078) serving `embeddings_model` (the id its `/models`
    # lists); `local` = the same model in process (fastembed), the fallback, whose files sit in the
    # `copilot-models` volume. Switching backend means `make embeddings-reembed`.
    embeddings_backend: Literal["server", "local"] = "server"
    embeddings_model: str = "text-embedding-embeddinggemma-300m"
    embeddings_cache_dir: Path = Path("var/models")
    traefik_url: str = "http://traefik"
    # the two published sites (Cloudflare Workers, ADR-021), shown and checked in the console
    docs_site_url: str = "https://rene-docs.ok-demo.workers.dev"
    cadenza_wiki_url: str = "https://cadenza-wiki.ok-demo.workers.dev"
    web_url: str = "http://copilot-web:3000"
    # what a browser opens (app/core/links.py): the URLs above are docker-internal
    plane_public_url: str = "http://plane.localhost"
    mailpit_public_url: str = "http://mail.localhost"
    # docs/ and seed/ of the repository: mounted at /repo in the container (console endpoints).
    repo_dir: Path = _REPO_DIR
    # the knowledge index brought in step with its sources at API start-up (ADR-052, `console.knowledge`):
    # off unless set, so `make test` and a bare `uvicorn` never start one; docker-compose.yml turns it on
    knowledge_refresh_on_start: bool = False
    # the runs a stopped process left open closed as interrupted at API start-up (ADR-056, `app/db/runs.py`):
    # off unless set, so `make test` never reaches a database; docker-compose.yml turns it on
    close_dead_runs_on_start: bool = False
    # demo clock (rule 13, ADR-022, app/core/clock.py): ISO-8601 with an offset; empty = the real clock
    demo_now: datetime | None = None
    demo_timezone: str = "Europe/Paris"  # the PO's and the dataset's local time
    # The owner's account (the gate's `Remote-User`; `local` without a gate): their guided analysis keeps the
    # session thread it had before each person got their own (ADR-116, `analysis/guided/session.session_of`),
    # so a card parked there still resumes. The same account as the migration's `BACKFILL_THREAD_OWNER`.
    analysis_owner: str = "local"
    # René proposes changes to the analysis in the chat (René v2 P3, ADR-063, D7): the `propose_rename` tool
    # is bound only when on; the PO's renames on the pages, the proposals' buttons and undo work either way
    assistant_writes: bool = False
    # René's read tools (`app/assistant/tools/sets/`, ADR-068): `v2`, six general tools, the default (ADR-082:
    # a tie on quality on the golden sets, about a third faster on the self-hosted model), or `v1`, thirteen
    # named tools; the write tools are the same in both. The older names `six` and `classic` are read as
    # `v2` and `v1` (ADR-084)
    assistant_tools: ToolSetChoice = "v2"
    # René reads the PO's intent first (TC.36, ADR-106, `assistant/graph/read_intent.py`): a what-if and a
    # question on René's own docs take code's own call, a change and a question the agent loop; off, every
    # turn goes to the agent loop as before. Served on the v2 tool set only
    assistant_intent: bool = True
    # the live-demo simulator (TS.4, app/simulator/simulate.py): `POST /simulate/inject` answers 403 when off
    simulate_enabled: bool = True
    # the weekly digest (T8.3, app/screens/digest.py): a fictional .test address, never the support inbox
    digest_to: str = "po@cadenza.test"
    digest_from: str = "copilot@cadenza.test"
    web_public_url: str = "http://copilot.localhost"  # the product as a browser opens it: the digest's links
    # René's own sign-in gate (ADR-122, app/auth/): `off` lets every request through unsigned, as the stack
    # was before it (everyone `local`); the sign-in then answers 409 `gate_off`
    auth_gate: Literal["on", "off"] = "on"
    # the session cookie's domain: the parent name in production (one sign-in for app., plane., mail.); empty
    # locally, where browsers refuse a cookie on `localhost` itself: host-only, René's name only
    auth_cookie_domain: str = ""
    # the session's limits (Authelia's, kept); a short inactivity shows the « session expirée » view
    auth_session_hours: int = 12
    auth_inactivity_minutes: int = 120
    auth_remember_days: int = 30
    # the chat models' context length in tokens when their catalog entry declares none (ADR-061,
    # `app/assistant/memory/budget.py`): every call of a chat turn is fitted in it, older history and results
    # cut first; empty = a model with no `context` in the catalog gets 8192 (LM Studio's default load)
    context_window: int | None = None

    @field_validator("context_window", mode="before")
    @classmethod
    def _context_window(cls, value: object) -> object:
        return None if value == "" else value

    @field_validator("demo_now", mode="before")
    @classmethod
    def _demo_now(cls, value: object) -> object:
        return None if value == "" else value

    @field_validator("demo_now")
    @classmethod
    def _demo_now_offset(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            raise ValueError("DEMO_NOW needs an offset, e.g. 2026-12-04T09:00:00+01:00")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
