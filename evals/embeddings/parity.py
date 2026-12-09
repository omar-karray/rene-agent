"""Parity of the two embedding runtimes (ADR-055): `make embeddings-parity`.

    docker compose exec -T -e PYTHONPATH=/app copilot-api python /repo/evals/embeddings/parity.py

`--per-theme N` (default 3) sizes the sample. The same model, EmbeddingGemma, runs in two places: on the
self-hosted model server (`EMBEDDINGS_BACKEND=server`) and in process (`local`, fastembed). Their vectors are
never mixed (a switch re-embeds everything), but they should agree: this measures how much, on a fixed
sample, before the switch is trusted.

Sample, fixed: the first `--per-theme` feedback of each theme of the seed dataset (`seed/data/feedback.json`,
by id), embedded as documents; each theme's label (« Tâches récurrentes ») embedded as a query. No customer
of a real company: the dataset is fictional. Both runtimes get exactly the same strings (the prompts are added
by the client, `app/core/embeddings.py`).

It prints:
- the cosine between the two runtimes' vectors of the same text, documents and queries apart: mean and min;
- nearest-neighbour agreement: for each document, its 5 nearest other documents under each runtime (same
  first neighbour? how many of the 5 shared?), and for each query, its 5 nearest documents (same order?).
Read-only: nothing is written, no LLM call. Needs both the model server and the fallback's files (`make
embeddings-pull`). Exit 0 whatever the numbers: the reader decides (the ADR records them).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

Matrix = NDArray[np.float64]
K = 5


@dataclass(frozen=True)
class Sample:
    documents: list[str]  # feedback bodies
    queries: list[str]  # theme labels


def load_sample(feedback_json: Path, per_theme: int) -> Sample:
    """The first `per_theme` feedback of each theme, by id, and each theme's label: the same every run."""
    rows = sorted(json.loads(feedback_json.read_text(encoding="utf-8")), key=lambda r: r["id"])
    taken: dict[str, int] = {}
    documents: list[str] = []
    labels: dict[str, str] = {}
    for row in rows:
        theme, body = row.get("theme"), (row.get("body") or "").strip()
        if not theme or not body or taken.get(theme, 0) >= per_theme:
            continue
        taken[theme] = taken.get(theme, 0) + 1
        documents.append(body)
        labels.setdefault(theme, row.get("theme_label") or theme)
    return Sample(documents=documents, queries=[labels[t] for t in sorted(labels)])


def pairwise_cosines(a: Matrix, b: Matrix) -> NDArray[np.float64]:
    """Cosine between row i of `a` and row i of `b` (both unit length)."""
    cosines: NDArray[np.float64] = np.einsum("ij,ij->i", a, b)
    return cosines


def neighbours(points: Matrix, of: Matrix, k: int, *, exclude_self: bool) -> list[list[int]]:
    """For each row of `of`, the indexes of its `k` nearest rows of `points` (cosine, ties by index)."""
    similarity = of @ points.T
    if exclude_self:
        np.fill_diagonal(similarity, -np.inf)
    # a stable sort on the negated similarity: ties keep the lower index first
    return [np.argsort(-row, kind="stable")[:k].tolist() for row in similarity]


@dataclass(frozen=True)
class Agreement:
    same_first: int  # rows whose nearest neighbour is the same under both runtimes
    same_order: int  # rows whose k nearest are the same, in the same order
    shared: float  # mean size of the overlap of the two top-k sets
    rows: int


def agreement(a: Sequence[Sequence[int]], b: Sequence[Sequence[int]]) -> Agreement:
    return Agreement(
        same_first=sum(x[0] == y[0] for x, y in zip(a, b, strict=True)),
        same_order=sum(list(x) == list(y) for x, y in zip(a, b, strict=True)),
        shared=float(np.mean([len(set(x) & set(y)) for x, y in zip(a, b, strict=True)])) if a else 0.0,
        rows=len(a),
    )


def report(sample: Sample, server: tuple[Matrix, Matrix], local: tuple[Matrix, Matrix], names: str) -> str:
    """`server` and `local`: (documents, queries) vectors of each runtime."""
    (sd, sq), (ld, lq) = server, local
    lines = [f"parity: {len(sample.documents)} seed feedback, {len(sample.queries)} theme queries; {names}"]
    for kind, s, loc in (("documents", sd, ld), ("queries", sq, lq)):
        c = pairwise_cosines(s, loc)
        lines.append(f"  {kind:<9} cosine(server, in process): mean {c.mean():.4f}, min {c.min():.4f}")
    docs = agreement(neighbours(sd, sd, K, exclude_self=True), neighbours(ld, ld, K, exclude_self=True))
    queries = agreement(neighbours(sd, sq, K, exclude_self=False), neighbours(ld, lq, K, exclude_self=False))
    for kind, a in (("documents", docs), ("queries", queries)):
        lines.append(
            f"  {kind:<9} nearest {K}: same first {a.same_first}/{a.rows}, "
            f"same order {a.same_order}/{a.rows}, shared {a.shared:.2f}/{K} on average"
        )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Parity of the server and in-process embeddings (ADR-055).")
    parser.add_argument("--per-theme", type=int, default=3, help="feedback per theme in the sample")
    args = parser.parse_args()

    from app.core.embeddings import EmbeddingError, build_embedder
    from app.core.settings import get_settings

    settings = get_settings()
    sample = load_sample(settings.repo_dir / "seed" / "data" / "feedback.json", args.per_theme)
    vectors: dict[str, tuple[Matrix, Matrix]] = {}
    models: dict[str, str] = {}
    try:
        for backend in ("server", "local"):
            embedder = build_embedder(settings, backend)
            models[backend] = embedder.model
            documents = np.array(embedder.embed(sample.documents), dtype=np.float64)
            queries = np.array([embedder.embed_query(q) for q in sample.queries], dtype=np.float64)
            vectors[backend] = (documents, queries)
            print(f"{backend}: {embedder.model}, {len(documents) + len(queries)} vectors", file=sys.stderr)
    except EmbeddingError as e:
        print(f"parity stopped: {e}. No number was produced.")
        return 1
    names = f"server {models['server']} vs in process {models['local']}"
    print(report(sample, vectors["server"], vectors["local"], names))
    return 0


if __name__ == "__main__":
    sys.exit(main())
