"""Process settings (T0.4), read from the environment (`.env` through docker compose).

Secrets are typed as `SecretStr` so they never appear in a repr, a log line or an API response.
The LLM layer keeps reading its own keys (`app/core/llm.py`), so a provider switch never needs a restart.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# api/app/core/settings.py → the repository root, when the API runs outside docker.
_REPO_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    database_url: SecretStr = SecretStr("")
    mailpit_url: str = "http://mailpit:8025"
    plane_base_url: str = "http://plane-proxy"
    plane_api_key: SecretStr = SecretStr("")
    plane_workspace_slug: str = "cadenza"
    # object storage (S2, app/core/storage.py): silo today, R2 = other endpoint and keys
    storage_backend: Literal["s3", "local"] = "s3"
    s3_endpoint_url: str = "http://silo:9000"
    s3_region: str = "us-east-1"
    s3_access_key_id: str = "po-copilot"
    s3_secret_access_key: SecretStr = SecretStr("")
    s3_bucket: str = "po-copilot"
    local_storage_dir: Path = Path("var/storage")
    traefik_url: str = "http://traefik"
    web_url: str = "http://copilot-web:3000"
    # docs/ and seed/ of the repository: mounted at /repo in the container (console endpoints).
    repo_dir: Path = _REPO_DIR


@lru_cache
def get_settings() -> Settings:
    return Settings()
