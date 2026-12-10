"""`make embeddings-reembed` (ADR-055): every stored vector made again by the configured embedder, offline.

An in-memory store with the SQL store's contract, the hashing embedder for the new runtime, the shared
`DownEmbedder` for a model server that stops midway.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field

import numpy as np
import pytest

from app.core.embeddings import EmbeddingUnavailable, FakeEmbedder, Vector
from app.retrieval.reembed import Section, run_reembed, theme_centroids
from app.retrieval.vectors import Reading, feedback_vectors, need_text_of
from tests.console.support.seed import FakeRunLog
from tests.support.fakes import DownEmbedder

pytestmark = pytest.mark.anyio

OLD = [1.0] + [0.0] * 255  # a vector of the previous runtime


@dataclass
class MemoryStore:
    feedback: dict[str, Reading]
    members: dict[int, list[str]]
    section_texts: dict[int, str]
    vectors: dict[str, Vector] = field(default_factory=dict)
    models: dict[str, str] = field(default_factory=dict)
    centroids: dict[int, Vector] = field(default_factory=dict)
    sections_saved: dict[int, Vector] = field(default_factory=dict)
    saves: int = 0

    async def readings(self) -> list[Reading]:
        return [self.feedback[i] for i in sorted(self.feedback, key=int)]

    async def theme_members(self) -> dict[int, list[str]]:
        return self.members

    async def sections(self) -> list[Section]:
        return [Section(i, text) for i, text in sorted(self.section_texts.items())]

    async def save(
        self,
        feedback: Mapping[str, Vector],
        model: str,
        centroids: Mapping[int, Vector],
        sections: Mapping[int, Vector],
    ) -> None:
        self.saves += 1
        self.vectors |= feedback
        self.models |= dict.fromkeys(feedback, model)
        self.centroids |= centroids
        self.sections_saved |= sections


def store() -> MemoryStore:
    readings = {
        "1": Reading("1", "Export PDF du Gantt complet", "Export PDF"),
        "2": Reading("2", "Le Gantt en PDF pour le comité", "Export PDF"),
        "3": Reading("3", "Connexion SSO avec SAML", "SSO"),  # read, never embedded: the server was off
    }
    return MemoryStore(
        feedback=readings,
        members={10: ["1", "2"]},
        section_texts={
            7: "Vue Gantt · Limites\n\nLa frise s'arrête à 500 tâches.",
            8: "Offres\n\nTrois offres.",
        },
        vectors={"1": OLD, "2": OLD},
        models={"1": "google/embeddinggemma-300m", "2": "google/embeddinggemma-300m"},
    )


async def test_every_vector_is_made_again_by_the_configured_runtime_in_one_write() -> None:
    memory, log, embedder = store(), FakeRunLog(), FakeEmbedder(dimension=256)
    report = await run_reembed(memory, embedder, log)

    assert memory.saves == 1
    assert (report.feedback, report.themes, report.sections, report.model) == (3, 1, 2, "fake-hashing")
    expected = feedback_vectors(embedder, await memory.readings())
    assert [memory.vectors[i] for i in ("1", "2", "3")] == expected  # the analysis's own text + need
    assert set(memory.models.values()) == {"fake-hashing"}
    assert memory.sections_saved[7] == embedder.embed([memory.section_texts[7]])[0]
    mean = np.mean([expected[0], expected[1]], axis=0)
    assert memory.centroids[10] == pytest.approx((mean / np.linalg.norm(mean)).tolist())
    run = log.runs[1]
    assert run["graph"] == "embeddings"
    assert [s["node"] for s in run["stats"]["steps"]] == ["embed_feedback", "embed_sections", "save_vectors"]


async def test_running_it_twice_gives_the_same_vectors() -> None:
    memory = store()
    await run_reembed(memory, FakeEmbedder(dimension=256), FakeRunLog())
    first = (dict(memory.vectors), dict(memory.centroids), dict(memory.sections_saved))
    await run_reembed(memory, FakeEmbedder(dimension=256), FakeRunLog())
    assert (memory.vectors, memory.centroids, memory.sections_saved) == first


async def test_a_server_that_stops_midway_changes_nothing_and_the_run_says_why() -> None:
    memory, log = store(), FakeRunLog()
    with pytest.raises(EmbeddingUnavailable):
        await run_reembed(memory, DownEmbedder(works_for=2), log)  # the feedback embedded, the sections not

    assert memory.saves == 0 and memory.vectors == {"1": OLD, "2": OLD}
    stats = log.runs[1]["stats"]
    assert stats["error"] == "EmbeddingUnavailable: the model server is unreachable (ConnectError)"
    assert [(s["node"], s["errors"]) for s in stats["steps"]] == [
        ("embed_feedback", 0),
        ("embed_sections", 1),
    ]


def test_a_theme_s_centroid_comes_from_its_members_new_vectors() -> None:
    vectors = {"1": [1.0, 0.0], "2": [0.0, 1.0]}
    centroids = theme_centroids({10: ["1", "2"], 11: ["9"]}, vectors)
    assert centroids == {10: pytest.approx([2**-0.5, 2**-0.5])}  # a theme with no member embedded is left


# ── A feedback's vector (moved with `retrieval/vectors.py` from the v1 analysis's tests, TC.39) ────────


def test_the_need_is_the_requested_capabilities_else_the_quote() -> None:
    assert need_text_of(["Export PDF", "Impression A3"], "Le Gantt en PDF") == "Export PDF; Impression A3"
    assert need_text_of([], "Le Gantt en PDF") == "Le Gantt en PDF"


def test_a_feedback_vector_is_the_mean_direction_of_its_text_and_its_need() -> None:
    embedder = FakeEmbedder(dimension=64)
    gantt = "Export PDF du Gantt complet pour le comité de pilotage"
    [vector] = feedback_vectors(embedder, [Reading("1", gantt, "Export PDF du Gantt complet")])
    text, need = embedder.embed([gantt, "Export PDF du Gantt complet"])
    expected = [a + b for a, b in zip(text, need, strict=True)]
    norm = sum(x * x for x in expected) ** 0.5
    assert vector == pytest.approx([x / norm for x in expected])
