"""The API's own app with its gate swapped for the in-memory one (`get_gate`), and its settings."""

import asyncio
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

import httpx
from fastapi.testclient import TestClient

from app.auth.gate import COOKIE, SECURE_COOKIE, Gate
from app.auth.routes import get_gate
from app.core.settings import Settings, get_settings
from app.main import app
from tests.auth.memory import LOCAL, PRODUCTION, FakeClock, MemoryAuthStore, gate_on, seeded

LOCAL_SETTINGS = Settings(web_public_url="http://copilot.localhost", auth_gate="on")
PRODUCTION_SETTINGS = Settings(
    web_public_url="https://app.rene.example.invalid",
    auth_cookie_domain="rene.example.invalid",
    auth_gate="on",
)
ORIGIN = {"Origin": "http://copilot.localhost"}


@dataclass
class Stand:
    client: TestClient
    store: MemoryAuthStore
    clock: FakeClock
    gate: Gate

    def sign_in(self, username: str, password: str, **extra: object) -> httpx.Response:
        body = {"username": username, "password": password, **extra}
        answer = self.client.post("/auth/sign-in", json=body, headers=self.origin)
        self.client.cookies.clear()  # every request names its cookie itself: no jar between them
        return answer

    @property
    def origin(self) -> dict[str, str]:
        return {
            "Origin": "https://app.rene.example.invalid"
            if self.gate.names is PRODUCTION
            else ORIGIN["Origin"]
        }

    def token(self, username: str, password: str, **extra: object) -> str:
        answer = self.sign_in(username, password, **extra)
        assert answer.status_code == 200, answer.text
        return token_of(answer.headers["set-cookie"])

    @property
    def cookie(self) -> str:
        return SECURE_COOKIE if self.gate.names is PRODUCTION else COOKIE

    def forward(self, host: str, uri: str, token: str | None = None, **headers: str) -> httpx.Response:
        sent = {"X-Forwarded-Host": host, "X-Forwarded-Uri": uri, **headers}
        if token:
            sent["Cookie"] = f"{self.cookie}={token}"
        return self.client.get("/auth/forward", headers=sent)


def token_of(set_cookie: str) -> str:
    return set_cookie.split(";")[0].split("=", 1)[1]


@contextmanager
def stand(production: bool = False, on: bool = True) -> Iterator[Stand]:
    store, clock = asyncio.run(seeded(MemoryAuthStore())), FakeClock()
    gate = gate_on(store, clock, PRODUCTION if production else LOCAL, on=on)
    settings = PRODUCTION_SETTINGS if production else LOCAL_SETTINGS
    if not on:
        settings = settings.model_copy(update={"auth_gate": "off"})
    app.dependency_overrides[get_gate] = lambda: gate
    app.dependency_overrides[get_settings] = lambda: settings
    try:
        yield Stand(TestClient(app, follow_redirects=False), store, clock, gate)
    finally:
        app.dependency_overrides.pop(get_gate, None)
        app.dependency_overrides.pop(get_settings, None)
