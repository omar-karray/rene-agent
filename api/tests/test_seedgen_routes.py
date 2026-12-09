"""The console's « Generate » endpoints (TC.7): options, a generation on the fake chat model, the review, the
load on a Plane recorded with respx (`tests/fixtures/plane`) and a recorded Mailpit (`fixtures/mailpit`), and
the ingest the load starts by itself (TC.13) on the ingest graph's in-memory fakes.

Offline: no cloud model, no SMTP (the sender is replaced), no database (the accounts sink and the ingest store
are fakes).
"""

import asyncio
import json
import time
from collections.abc import Iterator, Sequence
from contextlib import nullcontext
from email.message import EmailMessage
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from app.connectors.mailpit import MailpitClient
from app.core.settings import Settings, get_settings
from app.core.storage import LocalBackend, Storage
from app.ingest.normalize import INAPP_PREFIX
from app.ingest.routes import get_ingest_context_factory
from app.main import app
from app.platform.storage import get_storage
from app.runtime.graph_runs import (
    GraphRunner,
    get_analysis_runner,
    get_ingest_runner,
    get_prioritize_runner,
    get_seed_runner,
    get_trace_hub,
)
from app.runtime.trace import TraceHub
from app.seed import load as seed_load
from app.seedgen import loader
from app.seedgen.batch import Batch, read_batch, write_batch
from app.seedgen.routes import (
    GenerateJob,
    LoadGate,
    get_account_sink,
    get_cloud_configured,
    get_generated_dir,
    get_job,
    get_llm_factory,
    get_load_gate,
    get_mailpit_factory,
    get_plane_factory,
)
from tests.seedgen_fakes import FictionModel, batch, fiction_client, item
from tests.test_ingest_graph import Sources, _sources
from tests.test_ingest_routes import read_events
from tests.test_seedgen_loader import CLOCK, Accounts
from tests.test_simulate import REPO, RecordedPlane

MAILPIT = Path(__file__).parent / "fixtures" / "mailpit"
BATCH = "gen-20261205-101500-AB12"


class RecordedMailpit:
    """Mailpit's search as recorded (`search.json`), with state: a message sent is found after."""

    def __init__(self) -> None:
        self.router = respx.Router(assert_all_mocked=True, base_url="http://mailpit.test/api/v1")
        self.page = json.loads((MAILPIT / "search.json").read_text(encoding="utf-8"))
        self.sent: list[EmailMessage] = []
        self.router.get("/search").mock(side_effect=self._search)

    def client(self) -> MailpitClient:
        return MailpitClient("http://mailpit.test", transport=httpx.MockTransport(self.router.handler))

    def send(self, host: str, port: int, messages: Sequence[EmailMessage]) -> None:
        self.sent.extend(messages)

    def _search(self, request: httpx.Request) -> httpx.Response:
        template = self.page["messages"][0]
        found = [template] + [template | {"MessageID": m["Message-ID"].strip("<>")} for m in self.sent]
        start = int(request.url.params["start"])
        page = self.page | {"messages": found[start:], "messages_count": len(found), "total": len(found)}
        return httpx.Response(200, json=page)


class Busy(GraphRunner):
    busy = True  # type: ignore[assignment]


def _fixed(value: object) -> Any:
    return lambda: value


@pytest.fixture
def plane() -> RecordedPlane:
    return RecordedPlane()


@pytest.fixture
def mailpit(monkeypatch: pytest.MonkeyPatch) -> RecordedMailpit:
    recorded = RecordedMailpit()
    monkeypatch.setattr(loader, "smtp_send", recorded.send)
    return recorded


@pytest.fixture
def accounts() -> Accounts:
    return Accounts()


@pytest.fixture
def model() -> FictionModel:
    return FictionModel()


@pytest.fixture
def channels(tmp_path: Path) -> Sources:
    """What the ingest after a load reads: empty in-memory channels and store (the load's writes go to the
    recorded Plane and Mailpit; here only the run itself matters)."""
    return asyncio.run(_sources([], {}, tmp_path / "ingest"))


@pytest.fixture
def client(
    plane: RecordedPlane,
    mailpit: RecordedMailpit,
    accounts: Accounts,
    model: FictionModel,
    channels: Sources,
    tmp_path: Path,
) -> Iterator[TestClient]:
    settings = Settings(repo_dir=REPO, demo_now=CLOCK, plane_project=seed_load.PROJECT_IDENTIFIER)
    storage = Storage({"local": LocalBackend(tmp_path / "storage")}, active="local")
    overrides: dict[Any, Any] = {
        get_settings: _fixed(settings),
        get_storage: _fixed(storage),
        get_generated_dir: _fixed(tmp_path / "generated"),
        get_llm_factory: _fixed(fiction_client(model)),
        get_cloud_configured: _fixed(True),
        get_job: _fixed(GenerateJob()),
        get_load_gate: _fixed(LoadGate()),
        get_account_sink: _fixed(accounts),
        get_plane_factory: _fixed(plane.client),
        get_mailpit_factory: _fixed(mailpit.client),
        get_ingest_runner: _fixed(GraphRunner("ingest")),
        get_analysis_runner: _fixed(GraphRunner("analyze")),
        get_prioritize_runner: _fixed(GraphRunner("prioritize")),
        get_seed_runner: _fixed(GraphRunner("seed")),
        get_trace_hub: _fixed(TraceHub()),
        get_ingest_context_factory: _fixed(lambda: nullcontext(channels.context())),
    }
    app.dependency_overrides.update(overrides)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _wait(client: TestClient) -> dict[str, Any]:
    for _ in range(200):
        job: dict[str, Any] = client.get("/console/generate/job").json()
        if not job["running"]:
            return job
        time.sleep(0.05)
    raise AssertionError("the generation never ended")


def _reviewed(directory: Path) -> Batch:
    """A batch on disk: an e-mail, a ticket and an in-app message accepted, one ticket left pending."""
    items = [item(1, "email"), item(2, "intake"), item(3, "inapp", subject=None), item(4, "intake")]
    for gen in items[:3]:
        gen.review.status = "accepted"
    written = batch(items, BATCH)
    write_batch(directory, written)
    return written


# ── Options and generation ──────────────────────────────────────────────────────────────────────────


def test_the_options_come_from_the_canon(client: TestClient) -> None:
    options = client.get("/console/generate/options").json()
    assert len(options["modules"]) == 17 and options["modules"][0] == {
        "id": "kanban",
        "name": "Tableaux Kanban",
        "status": "disponible",
    }
    assert options["channels"] == {"email": 164, "intake": 157, "comment": 67, "inapp": 98}
    assert (options["max_items"], options["max_injections"]) == (30, 5)
    assert options["cloud_configured"] is True and options["running"] is False


def test_a_generation_runs_in_the_background_and_writes_its_batch(
    client: TestClient, model: FictionModel, tmp_path: Path
) -> None:
    body = {"count": 3, "seed": 2, "new_company_share": 0.0, "instruction": "des clients pressés"}
    started = client.post("/console/generate", json=body)
    assert started.status_code == 202
    batch_id = started.json()["batch"]

    job = _wait(client)
    assert job["error"] is None and job["batch"] == batch_id
    assert job["settings"]["instruction"] == "des clients pressés"
    steps = {s["node"]: s for s in job["steps"]}
    assert steps["invent_companies"]["status"] == "skipped"  # no new company asked
    assert steps["draft"]["status"] == steps["write"]["status"] == "done" and steps["draft"]["total"] == 3
    [listed] = client.get("/console/generate/batches").json()
    assert (listed["batch"], listed["items"], listed["pending"]) == (batch_id, 3, 3)
    whole = client.get(f"/console/generate/batches/{batch_id}").json()
    assert len(whole["items"]) == 3 and whole["usage"]["calls"] == 3 == len(model.sent)
    assert whole["settings"]["instruction"] == "des clients pressés"  # the batch says how it was made
    assert (tmp_path / "generated" / f"{batch_id}.yaml").is_file()


def test_a_generation_is_refused_when_it_cannot_run(client: TestClient) -> None:
    busy = GenerateJob()
    busy.task = type("Running", (), {"done": lambda self: False})()  # type: ignore[assignment]
    app.dependency_overrides[get_job] = _fixed(busy)
    assert client.post("/console/generate", json={"count": 2}).status_code == 409
    app.dependency_overrides[get_job] = _fixed(GenerateJob())
    unknown = client.post("/console/generate", json={"count": 2, "modules": ["teleportation"]})
    assert unknown.status_code == 422 and "teleportation" in unknown.json()["detail"]
    assert client.post("/console/generate", json={"count": 31}).status_code == 422
    leaky = {"count": 2, "instruction": "des retours de jeanne.martin@exemple.fr"}
    assert client.post("/console/generate", json=leaky).status_code == 422  # fictional data only
    assert client.post("/console/generate", json={"count": 2, "instruction": "x" * 501}).status_code == 422
    app.dependency_overrides[get_cloud_configured] = _fixed(False)
    missing = client.post("/console/generate", json={"count": 2})
    assert missing.status_code == 503 and "MISTRAL_API_KEY" in missing.json()["detail"]


# ── Review ──────────────────────────────────────────────────────────────────────────────────────────


def test_an_item_is_accepted_edited_or_rejected_and_the_file_keeps_it(
    client: TestClient, tmp_path: Path
) -> None:
    directory = tmp_path / "generated"
    _reviewed(directory)
    url = f"/console/generate/batches/{BATCH}/items"

    rejected = client.put(f"{url}/GEN-AB12-04", json={"status": "rejected"}).json()
    assert rejected["review"]["status"] == "rejected" and rejected["review"]["edited"] is False
    edited = client.put(
        f"{url}/GEN-AB12-02",
        json={
            "status": "accepted",
            "subject": "Jalons par atelier",
            "body": "Hello, the board is not working.",
        },
    ).json()
    assert edited["subject"] == "Jalons par atelier" and edited["review"]["edited"] is True
    assert any("français" in w for w in edited["warnings"])  # the checks ran again: a warning, not a refusal

    on_disk = {i.id: i for i in read_batch(directory, BATCH).items}
    assert on_disk["GEN-AB12-04"].review.status == "rejected"
    assert on_disk["GEN-AB12-02"].body == "Hello, the board is not working."
    assert client.put(f"{url}/GEN-AB12-03", json={"status": "accepted", "subject": "x"}).status_code == 422
    assert client.put(f"{url}/GEN-AB12-99", json={"status": "accepted"}).status_code == 404
    other = client.put("/console/generate/batches/gen-x/items/GEN-AB12-01", json={"status": "accepted"})
    assert other.status_code == 404


# ── Load ────────────────────────────────────────────────────────────────────────────────────────────


def test_load_writes_the_accepted_items_once_and_marks_them(
    client: TestClient,
    plane: RecordedPlane,
    mailpit: RecordedMailpit,
    accounts: Accounts,
    tmp_path: Path,
) -> None:
    _reviewed(tmp_path / "generated")
    url = f"/console/generate/batches/{BATCH}/load"

    first = client.post(url)
    assert first.status_code == 200
    report = first.json()
    assert report["loaded"] == ["GEN-AB12-01", "GEN-AB12-02", "GEN-AB12-03"]
    assert (report["email"]["written"], report["intake"]["written"], report["inapp"]["written"]) == (1, 1, 1)
    assert list(accounts.rows) == ["ACC-57"]  # the batch's GACC-AB12-1, renamed at load (ADR-076)
    [mail] = mailpit.sent
    assert mail["Message-ID"] == "<gen-ab12-01@brumelis.test>"
    [ticket] = plane.intake
    assert ticket["issue_detail"]["external_source"] == loader.EXTERNAL_SOURCE
    assert ticket["issue_detail"]["external_id"] == "GEN-AB12-02"
    drops = [p.name for p in (tmp_path / "storage" / INAPP_PREFIX).iterdir()]
    assert drops == ["GEN-AB12-03.json"]
    loaded = {i.id: i.loaded_at for i in read_batch(tmp_path / "generated", BATCH).items}
    assert all(loaded[i] for i in report["loaded"]) and loaded["GEN-AB12-04"] is None
    assert read_events(client, report["ingest"]["run_id"])[-1]["type"] == "done"  # before loading again

    writes = len([c for c in plane.calls() if c[0] != "GET"])
    again = client.post(url).json()
    assert (again["email"]["already"], again["intake"]["already"], again["inapp"]["already"]) == (1, 1, 1)
    assert len(mailpit.sent) == 1 and len([c for c in plane.calls() if c[0] != "GET"]) == writes
    edit = client.put(f"/console/generate/batches/{BATCH}/items/GEN-AB12-01", json={"status": "rejected"})
    assert edit.status_code == 409  # loaded: its text stays as sent


@pytest.mark.parametrize(
    ("runner", "graph"),
    [(get_ingest_runner, "ingest"), (get_analysis_runner, "analyze"), (get_prioritize_runner, "prioritize")],
)
def test_load_waits_for_a_run(
    client: TestClient, plane: RecordedPlane, tmp_path: Path, runner: Any, graph: str
) -> None:
    _reviewed(tmp_path / "generated")
    app.dependency_overrides[runner] = _fixed(Busy(graph))
    refused = client.post(f"/console/generate/batches/{BATCH}/load")
    assert refused.status_code == 409 and graph in refused.json()["detail"]
    assert plane.calls() == []


def test_load_refuses_nothing_accepted_and_asks_for_the_seed(
    client: TestClient, plane: RecordedPlane, accounts: Accounts, tmp_path: Path
) -> None:
    directory = tmp_path / "generated"
    write_batch(directory, batch([item(1, "intake")], BATCH))
    assert client.post(f"/console/generate/batches/{BATCH}/load").status_code == 422

    _reviewed(directory)
    other = Settings(repo_dir=REPO, demo_now=CLOCK, plane_project="NOPE")
    app.dependency_overrides[get_settings] = _fixed(other)
    missing = client.post(f"/console/generate/batches/{BATCH}/load")
    assert missing.status_code == 503 and "make seed" in missing.json()["detail"]
    assert accounts.rows == {} and all(m == "GET" for m, _ in plane.calls())


# ── The ingest after a load (TC.13) ─────────────────────────────────────────────────────────────────


def test_a_load_starts_ingest_and_the_report_carries_its_run(
    client: TestClient, channels: Sources, tmp_path: Path
) -> None:
    _reviewed(tmp_path / "generated")
    report = client.post(f"/console/generate/batches/{BATCH}/load").json()

    run_id = report["ingest"]["run_id"]
    assert report["ingest"]["refused"] is None and f"Ingest #{run_id}" in report["next"]
    events = read_events(client, run_id)  # the same live trace as `POST /ingest/run`
    assert events[0]["graph"] == "ingest" and events[-1]["type"] == "done"
    assert channels.store.runs[run_id]["graph"] == "ingest"
    assert client.get("/ingest/run").json() == {"run_id": run_id, "running": False}  # the same runner


def test_a_load_stands_when_ingest_is_refused(client: TestClient, tmp_path: Path) -> None:
    _reviewed(tmp_path / "generated")
    app.dependency_overrides[get_seed_runner] = _fixed(Busy("seed"))
    loaded = client.post(f"/console/generate/batches/{BATCH}/load")

    assert loaded.status_code == 200 and len(loaded.json()["loaded"]) == 3
    ingest = loaded.json()["ingest"]
    assert ingest["run_id"] is None and "seed is loading" in ingest["refused"]
    assert "Ingest did not start" in loaded.json()["next"]
    loaded_at = [i.loaded_at for i in read_batch(tmp_path / "generated", BATCH).items]
    assert sum(at is not None for at in loaded_at) == 3  # the batch file still says what was sent


def test_a_load_stands_when_ingest_fails_to_start(
    client: TestClient, channels: Sources, tmp_path: Path
) -> None:
    async def no_database(graph: str) -> int:
        raise OSError("database unreachable")

    channels.store.start_run = no_database  # type: ignore[method-assign]
    _reviewed(tmp_path / "generated")
    loaded = client.post(f"/console/generate/batches/{BATCH}/load")

    assert loaded.status_code == 200
    assert loaded.json()["ingest"] == {"run_id": None, "refused": "OSError: database unreachable"}
