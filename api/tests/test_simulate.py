"""The live-demo simulator (TS.4): the signal file, the writer, and `POST /simulate/inject`. Offline.

The writer runs on the in-memory Plane of the seed tests; the endpoint on a Plane recorded with respx
(`tests/fixtures/plane`), whose every call is checked: the simulator creates intake tickets and in-app drops,
and nothing else.
"""

import asyncio
import itertools
import json
import re
from collections.abc import Iterator
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from app.connectors.plane import PlaneClient
from app.connectors.relay import parse_relayed
from app.core.settings import Settings, get_settings
from app.core.storage import LocalBackend, Storage
from app.ingest.normalize import INAPP_PREFIX, AccountDirectory, InappDrop, from_drop
from app.main import app
from app.platform.storage import get_storage
from app.runtime.graph_runs import GraphRunner, get_analysis_runner, get_ingest_runner, get_prioritize_runner
from app.seed import load
from app.seed.scenario import default_seed_dir
from app.seed.world import World, load_world
from app.simulator.routes import InjectGate, get_inject_gate, get_plane_factory
from app.simulator.simulate import (
    EXTERNAL_SOURCE,
    MAX_ITEMS,
    InjectReport,
    Signal,
    SimItem,
    check_accounts,
    chosen,
    drop_key,
    inject,
    load_signals,
    written_at,
)
from tests.fakes import FakePlane
from tests.test_ingest_graph import NOW, PARIS, Sources, _sources

REPO = default_seed_dir().parent
SIGNAL = "offline_mobile"
CLOCK = datetime(2026, 12, 4, 9, 0, tzinfo=ZoneInfo("Europe/Paris"))  # the golden state's DEMO_NOW
FIXTURES = Path(__file__).parent / "fixtures" / "plane"
WS = "http://plane.test/api/v1/workspaces/cadenza"
PID = "cf24222c-7621-4ac8-a78c-b8d17f758286"


@pytest.fixture(scope="module")
def world() -> World:
    return load_world(default_seed_dir() / "world")


@pytest.fixture(scope="module")
def signal() -> Signal:
    return load_signals(REPO)[SIGNAL]


def _project(plane: FakePlane) -> FakePlane:
    asyncio.run(plane.create_project(load.PROJECT_NAME, load.PROJECT_IDENTIFIER))
    return plane


def _inject(items: list[SimItem], plane: FakePlane, storage: Storage, world: World) -> InjectReport:
    return asyncio.run(
        inject(
            items,
            signal=SIGNAL,
            plane=plane,
            project_identifier=load.PROJECT_IDENTIFIER,
            storage=storage,
            world=world,
            clock=CLOCK,
            tz=PARIS,
        )
    )


# ── The signal file: the 12 texts the owner reads ───────────────────────────────────────────────────


def test_the_offline_signal_follows_its_spec(signal: Signal, world: World) -> None:
    """`seed/scenario.yaml`, signal offline_mobile: 8 intake tickets, 4 in-app comments, four accounts."""
    assert signal.label == "Mode hors ligne de l'application mobile"
    assert len(signal.items) == MAX_ITEMS == 12
    assert sum(i.channel == "intake" for i in signal.items) == 8
    assert sum(i.channel == "inapp" for i in signal.items) == 4
    assert {i.account for i in signal.items} == {"ACC-05", "ACC-08", "ACC-19", "ACC-21"}
    check_accounts(signal, world)  # every author writes from their account's domain
    assert all(i.author.email.endswith(".test") for i in signal.items)


def test_the_texts_keep_the_writing_guide(signal: Signal) -> None:
    """No figure code should compute (rule 1), no instruction to a system (rule 11), one theme."""
    for item in signal.items:
        text = f"{item.subject or ''} {item.body}"
        assert not re.search(r"\d", text), item.id
        assert not re.search(r"\b(IA|assistant|ignore|instruction)", text, re.IGNORECASE), item.id
        assert re.search(r"réseau|connexion|hors ligne|zone blanche", text), item.id
        assert not re.search(r"Android|notif|4\.12|iPad|photo", text), item.id  # other themes' words


def test_only_the_seed_inject_folder_is_read(tmp_path: Path) -> None:
    (tmp_path / "seed" / "inject").mkdir(parents=True)
    assert load_signals(tmp_path) == {}
    (tmp_path / "seed" / "inject" / "other.yaml").write_text(
        (REPO / "seed" / "inject" / f"{SIGNAL}.yaml").read_text(encoding="utf-8"), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="declares signal"):
        load_signals(tmp_path)


# ── The writer ──────────────────────────────────────────────────────────────────────────────────────


def test_a_second_injection_writes_nothing(signal: Signal, world: World, tmp_path: Path) -> None:
    plane, storage = _project(FakePlane()), Storage({"local": LocalBackend(tmp_path)}, active="local")
    first = _inject(signal.items, plane, storage, world)
    calls = plane.calls
    again = _inject(signal.items, plane, storage, world)

    assert first == InjectReport(signal=SIGNAL, written={"intake": 8, "inapp": 4}, already=0)
    assert again == InjectReport(signal=SIGNAL, written={"intake": 0, "inapp": 0}, already=12)
    assert plane.calls == calls  # the second click sent no write to Plane
    assert len(plane.intake) == 8 and len(list((tmp_path / "drops" / "inapp").iterdir())) == 4


def test_the_simulator_writes_intake_tickets_and_inapp_drops_only(
    signal: Signal, world: World, tmp_path: Path
) -> None:
    plane, storage = _project(FakePlane()), Storage({"local": LocalBackend(tmp_path)}, active="local")
    _inject(signal.items, plane, storage, world)

    assert plane.items == [] and plane.comment_list == [] and plane.label_list == []
    assert {i.issue_detail.external_source for i in plane.intake} == {EXTERNAL_SOURCE}
    keys = {str(p.relative_to(tmp_path)) for p in tmp_path.rglob("*") if p.is_file()}
    assert keys == {drop_key(i) for i in signal.items if i.channel == "inapp"}
    assert all(k.startswith(INAPP_PREFIX) for k in keys)


def test_a_partial_injection_is_deterministic_and_the_rest_follows(
    signal: Signal, world: World, tmp_path: Path
) -> None:
    def tickets(plane: FakePlane) -> list[tuple[str | None, str, str | None]]:
        return [
            (i.issue_detail.external_id, i.issue_detail.name, i.issue_detail.description_html)
            for i in plane.intake
        ]

    runs = []
    for n in (1, 2):
        plane, root = _project(FakePlane()), tmp_path / str(n)
        storage = Storage({"local": LocalBackend(root)}, active="local")
        report = _inject(chosen(signal, 5), plane, storage, world)
        drops = {p.name: p.read_bytes() for p in (root / "drops" / "inapp").iterdir()}
        runs.append((report, tickets(plane), drops))
    assert runs[0] == runs[1]  # same items, same words, same dates
    assert [t[0] for t in runs[0][1]] == [i.id for i in signal.items[:5] if i.channel == "intake"]

    rest = _inject(signal.items, plane, storage, world)
    assert (rest.written.intake + rest.written.inapp, rest.already) == (7, 5)


def test_a_ticket_carries_its_sender_and_date_on_the_relay_line(
    signal: Signal, world: World, tmp_path: Path
) -> None:
    plane, storage = _project(FakePlane()), Storage({"local": LocalBackend(tmp_path)}, active="local")
    _inject(signal.items, plane, storage, world)
    by_id = {i.id: i for i in signal.items}

    for ticket in plane.intake:
        item = by_id[ticket.issue_detail.external_id or ""]
        relayed = parse_relayed(ticket.issue_detail.description_html or "")
        assert relayed.sender and relayed.sender.email == item.author.email
        assert relayed.sent_at == CLOCK - timedelta(minutes=item.minutes_before)
        assert relayed.sent_at is not None and relayed.sent_at.date() == CLOCK.date()  # the demo day
        assert relayed.text == item.body
        assert ticket.issue_detail.name == item.subject


def test_a_drop_reads_back_as_the_widget_wrote_it(signal: Signal, world: World, tmp_path: Path) -> None:
    plane, storage = _project(FakePlane()), Storage({"local": LocalBackend(tmp_path)}, active="local")
    _inject(signal.items, plane, storage, world)
    directory = AccountDirectory({a.id: a.domain for a in world.accounts})

    for item in (i for i in signal.items if i.channel == "inapp"):
        row = from_drop(InappDrop.model_validate_json((tmp_path / drop_key(item)).read_bytes()), directory)
        assert (row.source_ref, row.account_id, row.raw_text) == (item.id, item.account, item.body)
        assert row.received_at == written_at(item, CLOCK, PARIS) < CLOCK


# ── Ingest takes the injection like any feedback, once ─────────────────────────────────────────────


@pytest.fixture
def seeded(tmp_path: Path) -> Sources:
    items = load.load_feedback(default_seed_dir())
    return asyncio.run(_sources(items, load.dated(items, NOW, PARIS), tmp_path))


def test_ingest_stores_the_injection_once(seeded: Sources, signal: Signal, world: World) -> None:
    before = asyncio.run(seeded.ingest())
    assert before.total.error is None
    _inject(signal.items, seeded.plane, seeded.storage, world)
    _inject(signal.items, seeded.plane, seeded.storage, world)  # a double click

    after = asyncio.run(seeded.ingest())
    assert {c: s.new for c, s in after.channels.items()} == {
        "email": 0,
        "intake": 8,
        "comment": 0,
        "inapp": 4,
    }
    again = asyncio.run(seeded.ingest())
    assert again.total.new == 0

    rows = [r for r in seeded.store.rows.values() if r.raw_text.endswith(tuple(i.body for i in signal.items))]
    assert len(rows) == 12
    assert {r.account_id for r in rows} == {"ACC-05", "ACC-08", "ACC-19", "ACC-21"}


# ── The endpoint, on a recorded Plane ───────────────────────────────────────────────────────────────


class RecordedPlane:
    """Plane's intake API as recorded (`intake_page.json`), with state: what was created is listed after."""

    def __init__(self) -> None:
        self.router = respx.Router(assert_all_mocked=True, base_url=WS)
        self.intake: list[dict[str, Any]] = []
        self.template = json.loads((FIXTURES / "intake_page.json").read_text(encoding="utf-8"))["results"][0]
        projects = json.loads((FIXTURES / "projects.json").read_text(encoding="utf-8"))
        projects["results"][0]["identifier"] = load.PROJECT_IDENTIFIER
        self._ids = (f"00000000-0000-4000-8000-{n:012d}" for n in itertools.count(1))
        self.router.get("/projects/").respond(json=projects)
        self.router.get(f"/projects/{PID}/intake-issues/").mock(side_effect=self._list)
        self.router.post(f"/projects/{PID}/intake-issues/").mock(side_effect=self._create)
        self.router.patch(url__regex=rf"/projects/{PID}/work-items/(?P<item>[^/]+)/$").mock(
            side_effect=self._tag
        )

    def client(self) -> PlaneClient:
        return PlaneClient(
            "http://plane.test", "key", "cadenza", transport=httpx.MockTransport(self.router.handler)
        )

    def _list(self, request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"results": self.intake, "next_page_results": False})

    def _create(self, request: httpx.Request) -> httpx.Response:
        issue = json.loads(request.content)["issue"]
        detail = self.template["issue_detail"] | issue | {"id": next(self._ids), "external_source": None}
        created = self.template | {"id": next(self._ids), "issue": detail["id"], "issue_detail": detail}
        self.intake.append(created)
        return httpx.Response(201, json=created)

    def _tag(self, request: httpx.Request, item: str) -> httpx.Response:
        found = next(i for i in self.intake if i["issue"] == item)  # only the ticket just created
        found["issue_detail"] |= json.loads(request.content)
        return httpx.Response(200, json=found["issue_detail"])

    def calls(self) -> list[tuple[str, str]]:
        return [(c.request.method, c.request.url.path) for c in self.router.calls]


@pytest.fixture
def recorded() -> RecordedPlane:
    return RecordedPlane()


def _fixed(value: object) -> Any:
    return lambda: value


@pytest.fixture
def client(recorded: RecordedPlane, tmp_path: Path) -> Iterator[TestClient]:
    settings = Settings(repo_dir=REPO, demo_now=CLOCK, plane_project=load.PROJECT_IDENTIFIER)
    storage = Storage({"local": LocalBackend(tmp_path)}, active="local")
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_storage] = lambda: storage
    app.dependency_overrides[get_plane_factory] = lambda: recorded.client
    app.dependency_overrides[get_inject_gate] = InjectGate
    for runner, graph in (
        (get_ingest_runner, "ingest"),
        (get_analysis_runner, "analyze"),
        (get_prioritize_runner, "prioritize"),
    ):
        app.dependency_overrides[runner] = _fixed(GraphRunner(graph))
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_the_endpoint_creates_intake_and_inapp_items_only(
    client: TestClient, recorded: RecordedPlane, tmp_path: Path
) -> None:
    answer = client.post("/simulate/inject", json={"signal": SIGNAL})

    assert answer.status_code == 200
    assert answer.json() == {"signal": SIGNAL, "written": {"intake": 8, "inapp": 4}, "already": 0}
    writes = [(method, path) for method, path in recorded.calls() if method != "GET"]
    created = {i["issue"] for i in recorded.intake}
    assert {m for m, _ in writes} == {"POST", "PATCH"}
    assert all(
        path == f"/api/v1/workspaces/cadenza/projects/{PID}/intake-issues/"
        if method == "POST"
        else path.split("/")[-2] in created  # the external id, on the ticket's own work item
        for method, path in writes
    )
    assert sum(m == "POST" for m, _ in writes) == 8
    files = {str(p.relative_to(tmp_path)) for p in tmp_path.rglob("*") if p.is_file()}
    assert len(files) == 4 and all(f.startswith(INAPP_PREFIX) for f in files)


def test_a_second_click_writes_nothing(client: TestClient, recorded: RecordedPlane) -> None:
    client.post("/simulate/inject", json={"signal": SIGNAL})
    writes = len(recorded.calls())
    again = client.post("/simulate/inject", json={"signal": SIGNAL, "count": 12})

    assert again.json() == {"signal": SIGNAL, "written": {"intake": 0, "inapp": 0}, "already": 12}
    assert all(method == "GET" for method, _ in recorded.calls()[writes:])


def test_the_status_lists_the_signal_and_what_it_writes(client: TestClient) -> None:
    status = client.get("/simulate").json()
    assert status["enabled"] is True
    assert status["signals"] == [
        {
            "id": SIGNAL,
            "label": "Mode hors ligne de l'application mobile",
            "intake": 8,
            "inapp": 4,
            "accounts": ["Logistique Varenne", "Oriel Habitat", "Volterre Solaire", "Vélocité Coursiers"],
        }
    ]


def test_an_unknown_signal_or_too_many_items_is_refused(client: TestClient, recorded: RecordedPlane) -> None:
    unknown = client.post("/simulate/inject", json={"signal": "../world/accounts"})
    assert unknown.status_code == 422 and "unknown signal" in unknown.json()["detail"]
    assert client.post("/simulate/inject", json={"signal": SIGNAL, "count": 13}).status_code == 422
    assert client.post("/simulate/inject", json={"signal": SIGNAL, "count": 0}).status_code == 422
    assert recorded.calls() == []


class Busy(GraphRunner):
    busy = True  # type: ignore[assignment]


@pytest.mark.parametrize(
    ("runner", "graph"),
    [(get_ingest_runner, "ingest"), (get_analysis_runner, "analyze"), (get_prioritize_runner, "prioritize")],
)
def test_an_injection_during_a_run_is_refused(
    client: TestClient, recorded: RecordedPlane, runner: Any, graph: str
) -> None:
    app.dependency_overrides[runner] = _fixed(Busy(graph))
    refused = client.post("/simulate/inject", json={"signal": SIGNAL})
    assert refused.status_code == 409 and graph in refused.json()["detail"]
    assert recorded.calls() == []


def test_a_second_injection_waits_for_the_first(client: TestClient, recorded: RecordedPlane) -> None:
    gate = InjectGate()
    gate.busy = True
    app.dependency_overrides[get_inject_gate] = lambda: gate
    refused = client.post("/simulate/inject", json={"signal": SIGNAL})
    assert refused.status_code == 409 and recorded.calls() == []


def test_the_simulator_can_be_switched_off(client: TestClient, recorded: RecordedPlane) -> None:
    off = Settings(repo_dir=REPO, demo_now=CLOCK, simulate_enabled=False)
    app.dependency_overrides[get_settings] = lambda: off
    assert client.get("/simulate").json()["enabled"] is False
    refused = client.post("/simulate/inject", json={"signal": SIGNAL})
    assert refused.status_code == 403 and "SIMULATE_ENABLED" in refused.json()["detail"]
    assert recorded.calls() == []


def test_a_missing_project_asks_for_the_seed(client: TestClient, recorded: RecordedPlane) -> None:
    other = Settings(repo_dir=REPO, demo_now=CLOCK, plane_project="NOPE")
    app.dependency_overrides[get_settings] = lambda: other
    missing = client.post("/simulate/inject", json={"signal": SIGNAL})
    assert missing.status_code == 503 and "make seed" in missing.json()["detail"]


def test_ingest_and_analysis_say_which_run_is_theirs(client: TestClient) -> None:
    assert client.get("/ingest/run").json() == {"run_id": None, "running": False}
    assert client.get("/analysis/run").json() == {"run_id": None, "running": False}
