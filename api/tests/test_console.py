"""Console endpoints: whitelisted docs, tasks and journal parsed by code, review persisted to a file."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.console import parse_journal, parse_tasks
from app.core.settings import Settings, get_settings
from app.main import app

REPO = Path(__file__).resolve().parents[2]

TASKS_MD = """# TASKS
## P0 — Foundations
- [x] **T0.1** `C` Repo layout
- [~] **S2** `C` Storage interface
- [ ] **S4** `C` Docs site
## P1 — Walking skeleton
- [ ] **T1.2** `C` Embeddings
## Stretch
- [ ] **TX.1** `S` Something later
"""
JOURNAL_MD = """| Date | Task | Who | What | Verified | Dead ends |
|------|------|-----|------|----------|-----------|
| 2026-12-01 | T0.1 | Claude | layout | `make test` | none |
| 2026-12-02 | broken row | only three |
"""


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/TASKS.md").write_text(TASKS_MD)
    (tmp_path / "docs/JOURNAL.md").write_text(JOURNAL_MD)
    (tmp_path / "docs/PLAN.md").write_text("# Plan\n")
    (tmp_path / "docs/BREIF.md").write_text("secret brief")
    (tmp_path / "seed/data").mkdir(parents=True)
    items = [
        {"id": f"FB-000{i}", "theme": "gantt_pdf", "body": "texte", "channel": "email"} for i in (1, 2, 3)
    ]
    (tmp_path / "seed/data/feedback.json").write_text(json.dumps(items))
    return tmp_path


@pytest.fixture
def client(repo: Path) -> TestClient:
    app.dependency_overrides[get_settings] = lambda: Settings(repo_dir=repo)
    yield TestClient(app)  # type: ignore[misc]
    app.dependency_overrides.clear()


def test_tasks_are_parsed_into_phases_with_counts_and_next() -> None:
    board = parse_tasks(TASKS_MD)

    assert [p.id for p in board.phases] == ["P0", "P1", "Stretch"]
    assert board.phases[0].counts == {"done": 1, "in_progress": 1, "open": 1, "total": 3}
    assert board.counts["total"] == 5
    assert [t.id for t in board.next] == ["S2", "S4"]  # in progress first, then the earliest open phase
    assert board.phases[0].tasks[0].horizon == "C"


def test_real_tasks_and_journal_parse_without_loss() -> None:
    tasks_md = (REPO / "docs/TASKS.md").read_text()
    journal_md = (REPO / "docs/JOURNAL.md").read_text()
    board = parse_tasks(tasks_md)

    assert board.counts["total"] == tasks_md.count("\n- [")
    assert len(parse_journal(journal_md)) == sum(
        1 for line in journal_md.splitlines() if line.startswith("| 20")
    )


def test_journal_skips_malformed_rows() -> None:
    entries = parse_journal(JOURNAL_MD)
    assert [(e.date, e.task, e.verified) for e in entries] == [("2026-12-01", "T0.1", "`make test`")]


def test_docs_are_whitelisted_and_the_brief_is_never_served(client: TestClient) -> None:
    assert client.get("/console/docs/plan").json()["markdown"] == "# Plan\n"
    assert client.get("/console/docs/brief").status_code == 404
    assert client.get("/console/docs/BREIF").status_code == 404
    assert "BREIF" not in json.dumps(client.get("/console/docs").json())


def test_review_is_persisted_cleared_and_counted(client: TestClient, repo: Path) -> None:
    first = client.put(
        "/console/dataset/FB-0002/review", json={"decision": "fix", "note": "  fait manquant "}
    )
    client.put("/console/dataset/FB-0001/review", json={"decision": "ok"})
    client.put("/console/dataset/FB-0001/review", json={"decision": None})

    stored = json.loads((repo / "seed/review/decisions.json").read_text())
    data = client.get("/console/dataset").json()

    assert first.json()["review"]["note"] == "fait manquant"
    assert list(stored) == ["FB-0002"]
    assert data["progress"] == {"total": 3, "reviewed": 1, "ok": 0, "fix": 1, "reject": 0}
    assert data["items"][0]["review"] is None
    assert client.put("/console/dataset/FB-9999/review", json={"decision": "ok"}).status_code == 404
    assert client.put("/console/dataset/FB-0001/review", json={"decision": "maybe"}).status_code == 422
