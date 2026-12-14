"""A need's vector made at the change that reworded or inserted it (owner, 2026-12-14: « all the needs
re-embedded so the system is in sync », `changes/vectors.py`): on apply and undo, before `refresh`, so the
request's centroid follows the PO's words at once. Offline: the fake hashing embedder, three dimensions as
the seeded world's vectors."""

import asyncio
from typing import Any

from fastapi.testclient import TestClient

from app.analysis.reading.embed import need_document
from app.changes.ops.edit_need import EditNeedArgs
from app.changes.ops.split_need import NeedPart, SplitNeedArgs
from app.changes.routes import get_changes
from app.changes.service import Changes
from app.core.embeddings import EmbeddingUnavailable, FakeEmbedder, Vector
from app.main import app
from tests.changes.support.fakes import MemoryChangeStore
from tests.changes.test_need_ops import TEXT, with_text

EMBEDDER = FakeEmbedder(dimension=3)


def run(coroutine: Any) -> Any:
    return asyncio.run(coroutine)


def changes(memory: MemoryChangeStore) -> Changes:
    return Changes(memory, embedder=lambda: EMBEDDER)


def vector_of(memory: MemoryChangeStore, need_id: int) -> Vector:
    return next(n.vector for n in memory.tables.requests.needs if n.id == need_id)


def embedded(memory: MemoryChangeStore, need_id: int, words: str) -> Vector:
    """The vector the reading would give these words with the need's quotes."""
    quotes = next(n.quotes for n in memory.tables.requests.needs if n.id == need_id)
    return EMBEDDER.embed([need_document(words, quotes)])[0]


def centroid_of(memory: MemoryChangeStore, request_id: int) -> Vector:
    return next(r.centroid for r in memory.tables.requests.rows if r.id == request_id)


def test_a_reworded_need_has_its_vector_at_the_change_and_its_request_follows() -> None:
    memory = with_text()
    before = centroid_of(memory, 34)
    words = "Planning complet imprimable en PDF"
    made = run(changes(memory).apply_now(EditNeedArgs(need=1, statement=words)))

    assert 1 not in memory.tables.unembedded
    assert vector_of(memory, 1) == embedded(memory, 1, words)
    assert memory.tables.vector_models[1] == EMBEDDER.model
    assert centroid_of(memory, 34) != before  # its request's centroid read the new vector

    run(changes(memory).undo(made.id))  # René's words again: their vector again, at the undo
    assert 1 not in memory.tables.unembedded
    assert vector_of(memory, 1) == embedded(memory, 1, "exporter le Gantt en PDF")


def test_a_split_needs_new_half_has_a_vector() -> None:
    memory = with_text()
    split = SplitNeedArgs(
        need=1,
        parts=(
            NeedPart(statement="Exporter le Gantt en PDF", quotes=("exporter le Gantt en PDF",)),
            NeedPart(statement="Imprimer le Gantt en A3", quotes=("l'imprimer en A3",)),
        ),
    )
    run(changes(memory).apply_now(split))

    assert TEXT and memory.tables.unembedded == set()
    halves = [n for n in memory.tables.requests.needs if n.feedback_id == 101]
    assert len(halves) == 3 and all(len(n.vector) == 3 for n in halves)


def test_a_failing_embedder_keeps_the_pos_change_and_leaves_the_vector_to_a_safety_net() -> None:
    def down() -> FakeEmbedder:
        raise EmbeddingUnavailable("the model server is unreachable")

    memory = with_text()
    run(Changes(memory, embedder=down).apply_now(EditNeedArgs(need=1, statement="Le planning en PDF")))
    assert 1 in memory.tables.unembedded  # the PO's words stand; the vector waits (`embed_again`)


def test_an_edit_through_the_changes_route_is_embedded_at_once() -> None:
    memory = with_text()
    app.dependency_overrides[get_changes] = lambda: changes(memory)
    try:
        body = {"operation": "edit_need", "need": 1, "statement": "Le planning complet en PDF"}
        made = TestClient(app).post("/changes", json=body)
        assert made.status_code == 201, made.text
    finally:
        app.dependency_overrides.pop(get_changes, None)
    assert 1 not in memory.tables.unembedded and len(vector_of(memory, 1)) == 3
