"""Pure logic of `make demo-bake` / `make demo-reset` (`scripts/demo_state.py`, T9.4).

The script is a standalone uv script (stdlib only), loaded by path like `test_docs_lint.py`: no docker, no
network.
What is tested: what makes a reset refuse before touching anything (no bake, unreadable or foreign manifest,
missing or altered files, other images, another clock, a run in progress), the count comparison, and the swap
that keeps the previous bake.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import pytest

REPO = Path(__file__).resolve().parents[2]


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("demo_state", REPO / "scripts" / "demo_state.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules["demo_state"] = module  # dataclasses resolve annotations through sys.modules
    spec.loader.exec_module(module)
    return module


ds = _load()
PARTS = [p.file for p in ds.PG_PARTS] + [p.file for p in ds.VOLUME_PARTS]


def make_bake(folder: Path, **overrides: object) -> object:
    """A complete bake on disk: one small file per part and its manifest."""
    folder.mkdir(parents=True, exist_ok=True)
    for name in PARTS:
        (folder / name).write_bytes(f"content of {name}".encode())
    fields: dict[str, object] = {
        "format": ds.FORMAT,
        "baked_at": "2026-12-04T10:00:00+00:00",
        "demo_now": "2026-12-10T23:00:00+01:00",
        "images": {"plane-api": "makeplane/plane-backend:v1.5.1"},
        "counts": {"copilot.run": 36, "mailpit.messages": 111},
        "files": {name: ds.describe_file(folder / name) for name in PARTS},
    }
    fields.update(overrides)
    manifest = ds.Manifest(**fields)
    (folder / "manifest.json").write_text(manifest.to_json())
    return manifest


# ── load_bake: a reset without a usable bake stops before anything ────────────────────────────────────


def test_no_bake_says_to_bake_first(tmp_path: Path) -> None:
    with pytest.raises(ds.NoBake, match="make demo-bake"):
        ds.load_bake(tmp_path / "golden")


def test_manifest_round_trip(tmp_path: Path) -> None:
    written = make_bake(tmp_path)
    assert ds.load_bake(tmp_path) == written


@pytest.mark.parametrize("text", ["{not json", json.dumps({"format": 1})])
def test_unreadable_manifest_is_refused(tmp_path: Path, text: str) -> None:
    (tmp_path / "manifest.json").write_text(text)
    with pytest.raises(ds.NoBake, match="unreadable manifest"):
        ds.load_bake(tmp_path)


def test_bake_of_another_format_is_refused(tmp_path: Path) -> None:
    make_bake(tmp_path, format=ds.FORMAT + 1)
    with pytest.raises(ds.NoBake, match="bake format"):
        ds.load_bake(tmp_path)


# ── file_problems: every part present and byte-identical ──────────────────────────────────────────────


def test_intact_bake_has_no_file_problem(tmp_path: Path) -> None:
    manifest = make_bake(tmp_path)
    assert ds.file_problems(manifest, tmp_path) == []


def test_missing_and_altered_files_are_named(tmp_path: Path) -> None:
    manifest = make_bake(tmp_path)
    (tmp_path / "plane.dump").unlink()
    (tmp_path / "mailpit.tar").write_bytes(b"edited")
    assert ds.file_problems(manifest, tmp_path) == [
        "mailpit.tar: size or checksum differs from the bake (corrupted or edited)",
        "plane.dump: missing",
    ]


def test_part_absent_from_the_manifest_is_a_problem(tmp_path: Path) -> None:
    manifest = make_bake(tmp_path)
    del manifest.files["copilot.dump"]
    assert ds.file_problems(manifest, tmp_path) == ["copilot.dump: not in the manifest"]


# ── images, clock, runs, counts ─────────────────────────────────────────────────────────────────────


def test_image_problems_name_the_service_and_both_images() -> None:
    baked = {"plane-api": "makeplane/plane-backend:v1.5.1", "postgres": "pgvector/pgvector:0.8.7-pg16"}
    running = {"plane-api": "makeplane/plane-backend:v1.6.0", "postgres": "pgvector/pgvector:0.8.7-pg16"}
    [problem] = ds.image_problems(baked, running)
    assert "plane-api" in problem and "v1.5.1" in problem and "v1.6.0" in problem
    assert ds.image_problems(baked, {}) and ds.image_problems(baked, baked) == []


@pytest.mark.parametrize(
    ("baked", "current"),
    [
        (None, None),
        ("2026-12-10T23:00:00+01:00", "2026-12-10T23:00:00+01:00"),
        ("2026-12-10T23:00:00+01:00", "2026-12-10T22:00:00+00:00"),  # same instant, other offset
        (None, ""),  # empty in .env = the real clock
    ],
)
def test_same_clock_is_no_problem(baked: str | None, current: str | None) -> None:
    assert ds.clock_problem(baked, current) is None


def test_other_clock_gives_the_line_to_put_back() -> None:
    problem = ds.clock_problem("2026-12-10T23:00:00+01:00", "2026-12-11T23:00:00+01:00")
    assert problem and "DEMO_NOW=2026-12-10T23:00:00+01:00" in problem
    real = ds.clock_problem(None, "2026-12-10T23:00:00+01:00")
    assert real and "real clock" in real and "`DEMO_NOW=`" in real


def test_env_value_reads_one_key() -> None:
    text = "# comment\nPG_PASSWORD=x\nDEMO_NOW='2026-12-10T23:00:00+01:00'\nEMPTY=\n"
    assert ds.env_value(text, "DEMO_NOW") == "2026-12-10T23:00:00+01:00"
    assert ds.env_value(text, "EMPTY") is None
    assert ds.env_value(text, "MISSING") is None


def test_reset_puts_replay_and_the_storage_back_to_the_env_defaults() -> None:
    """Rule 13: a Réglages switch (replay, local storage) never survives a reset. The model per graph is data
    (`model_assignment`), restored with the tables (ADR-062)."""
    assert ds.default_switches("LLM_PROVIDER=local\nSTORAGE_BACKEND=local\n") == [
        ("/api/llm/replay", {"on": False}),
        ("/api/storage/active", {"backend": "local"}),
    ]
    assert ds.default_switches("") == [  # the API's own defaults
        ("/api/llm/replay", {"on": False}),
        ("/api/storage/active", {"backend": "s3"}),
    ]
    assert ds.default_switches("LLM_PROVIDER=replay\n")[0] == ("/api/llm/replay", {"on": True})


def test_only_unfinished_runs_holding_their_lock_block() -> None:
    """ADR-056: alive is the run's lock, not its age; a long run still blocks, a killed one never does."""
    runs = [
        {"id": 37, "graph": "prioritize", "age_s": 40, "live": True},
        {"id": 12, "graph": "analyze", "age_s": 30, "live": False},  # its process was killed a moment ago
        {"id": 40, "graph": "analyze", "age_s": 7200, "live": True},  # two hours in, still going
    ]
    assert ds.blocking_runs(runs) == [
        "run 37 (prioritize, started 40 s ago)",
        "run 40 (analyze, started 7200 s ago)",
    ]
    assert ds.blocking_runs([]) == []


def test_a_bake_refuses_vectors_missing_or_from_two_runtimes() -> None:
    """ADR-055: a state the model server left half-embedded, or mixed, would be restored as it is."""
    one = {"unembedded": 0, "runtimes": ["text-embedding-embeddinggemma-300m"]}
    assert ds.vector_problem(one) is None
    assert ds.vector_problem({"unembedded": 0, "runtimes": []}) is None  # nothing analysed yet
    missing = ds.vector_problem(one | {"unembedded": 9})
    assert missing is not None and missing.startswith("9 feedback or needs read without a vector")
    mixed = ds.vector_problem(one | {"runtimes": ["google/embeddinggemma-300m", "text-embedding-x"]})
    assert mixed is not None and "2 runtimes" in mixed and "make embeddings-reembed" in mixed


def test_count_problems_name_what_moved() -> None:
    expected = {"copilot.run": 36, "mailpit.messages": 111, "storage.s3": 379}
    actual = {"copilot.run": 37, "mailpit.messages": 111}
    assert ds.count_problems(expected, actual) == [
        "copilot.run: baked 36, now 37",
        "storage.s3: baked 379, now missing",
    ]
    assert ds.count_problems(expected, expected) == []


def test_the_knowledge_index_follows_the_repo_not_the_bake() -> None:
    """B1.1: the API refreshes the index from the docs files at start-up, so a restore may change its size."""
    expected = {"copilot.knowledge_chunk": 829, "copilot.run": 36}
    actual = {"copilot.knowledge_chunk": 835, "copilot.run": 36}
    assert ds.count_problems(expected, actual) == []


def test_knowledge_runs_stay_out_of_the_run_count() -> None:
    assert "'copilot.run', (select count(*) from run where graph <> 'knowledge')" in ds.COPILOT_COUNTS_SQL
    assert "'copilot.knowledge_chunk', (select count(*) from knowledge_chunk)" in ds.COPILOT_COUNTS_SQL


# ── promote: a finished bake replaces the golden one, which becomes `previous` ────────────────────────


def test_promote_keeps_one_previous_bake(tmp_path: Path) -> None:
    golden, previous = tmp_path / "golden", tmp_path / "previous"
    for generation in ("first", "second", "third"):
        new = tmp_path / "golden.new"
        new.mkdir()
        (new / "manifest.json").write_text(generation)
        ds.promote(new, golden, previous)
    assert (golden / "manifest.json").read_text() == "third"
    assert (previous / "manifest.json").read_text() == "second"
    assert not (tmp_path / "golden.new").exists()


def test_every_part_has_a_distinct_file() -> None:
    assert len(PARTS) == len(set(PARTS))
