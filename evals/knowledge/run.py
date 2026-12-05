"""Recall of the knowledge index on gold queries (TU.4 lane B1, ADR-052): `make knowledge-eval`.

    docker compose exec -T -e PYTHONPATH=/app copilot-api python /repo/evals/knowledge/run.py [--k 5]

Runs inside copilot-api, on the indexed table and the real embedding model (in process: no model server, no
LLM call). Read-only. Each gold query of `queries.yaml` is asked three ways, through the production search
(`KnowledgeSearch.search`): cosine only, full text only, and hybrid (both, fused by RRF). It prints, per mode,
recall@k (a query passes when one expected section is in the first k hits) and the mean reciprocal rank, then
the rank of the first expected section per query and mode.

Accents: the French full-text configuration stems but does not fold accents (no `unaccent`). The French
queries are also asked with their accents stripped (« systeme » for « système »), full text and hybrid, so the
need for `unaccent` is measured before it is added (ADR-052).

What this decides: whether the full-text half earns its place (hybrid recall above cosine alone), and whether
French full text needs accent folding.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import yaml

from app.retrieval.chunking import Lang, Source
from app.retrieval.knowledge import Mode

QUERIES = Path(__file__).with_name("queries.yaml")


@dataclass(frozen=True)
class Gold:
    id: str
    query: str
    source: Source
    lang: Lang
    expect: tuple[tuple[str, str], ...]  # (page_slug, anchor)


def _section(text: str) -> tuple[str, str]:
    page, _, anchor = text.partition("#")
    if not page or not anchor:
        raise ValueError(f"expected section {text!r} is not <page_slug>#<anchor>")
    return page, anchor


def load(path: Path = QUERIES) -> list[Gold]:
    raw: list[dict[str, Any]] = yaml.safe_load(path.read_text(encoding="utf-8"))
    golds = []
    for item in raw:
        if (item["source"], item["lang"]) not in (("wiki", "fr"), ("docs", "fr"), ("docs", "en")):
            raise ValueError(f"{item['id']}: no {item['source']} pages in {item['lang']}")
        expect = tuple(_section(e) for e in item["expect"])
        golds.append(
            Gold(item["id"], item["query"], cast(Source, item["source"]), cast(Lang, item["lang"]), expect)
        )
    if len({g.id for g in golds}) != len(golds):
        raise ValueError("two gold queries share an id")
    return golds


def matches(page: str, anchor: str, expected: tuple[str, str]) -> bool:
    """The expected section, or one of its parts (`the-formulas~2`)."""
    return page == expected[0] and (anchor == expected[1] or anchor.startswith(expected[1] + "~"))


def first_rank(hits: Sequence[tuple[str, str]], expect: Sequence[tuple[str, str]]) -> int | None:
    """Rank (from 1) of the first hit that is an expected section; None when none is there."""
    return next((rank for rank, (p, a) in enumerate(hits, 1) if any(matches(p, a, e) for e in expect)), None)


def recall_at(ranks: Sequence[int | None], k: int) -> float:
    return sum(r is not None and r <= k for r in ranks) / len(ranks) if ranks else 0.0


def mrr(ranks: Sequence[int | None]) -> float:
    return sum(1 / r for r in ranks if r is not None) / len(ranks) if ranks else 0.0


def unaccented(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")


def render(results: dict[str, dict[str, int | None]], golds: Sequence[Gold], k: int) -> str:
    modes = list(results)
    lines = [f"Knowledge index: {len(golds)} gold queries, recall@{k} and MRR (first {k} hits)", ""]
    lines.append(f"{'mode':<22} {'queries':>7} {f'recall@{k}':>9} {'MRR':>6}")
    for mode in modes:
        ranks = list(results[mode].values())
        lines.append(f"{mode:<22} {len(ranks):>7} {recall_at(ranks, k):>9.0%} {mrr(ranks):>6.2f}")
    lines += ["", "Rank of the first expected section (- : not in the hits)", ""]
    lines.append(f"{'query':<22} " + " ".join(f"{m[:10]:>10}" for m in modes))
    for gold in golds:
        cells = [_cell(results[mode], gold.id) for mode in modes]
        lines.append(f"{gold.id:<22} " + " ".join(f"{cell:>10}" for cell in cells))
    return "\n".join(lines)


def _cell(ranks: dict[str, int | None], gold_id: str) -> str:
    if gold_id not in ranks:  # an English query in a French-only variant
        return "n/a"
    rank = ranks[gold_id]
    return "-" if rank is None else str(rank)


async def run(k: int) -> str:
    from app.core.clock import now
    from app.core.embeddings import get_embedder
    from app.core.settings import get_settings
    from app.db.session import dispose_engine, get_sessionmaker
    from app.retrieval.knowledge import KnowledgeSearch, SqlChunkQueries

    golds = load()
    search = KnowledgeSearch(SqlChunkQueries(get_sessionmaker()), get_embedder, get_settings(), now)
    variants: list[tuple[str, Mode, bool]] = [
        ("cosine", "cosine", False),
        ("fulltext", "fulltext", False),
        ("hybrid", "hybrid", False),
        ("fulltext, fr unaccented", "fulltext", True),
        ("hybrid, fr unaccented", "hybrid", True),
    ]
    results: dict[str, dict[str, int | None]] = {}
    try:
        for name, mode, strip in variants:
            results[name] = {}
            for gold in golds:
                if strip and gold.lang != "fr":
                    continue
                query = unaccented(gold.query) if strip else gold.query
                hits = await search.search(query, source=gold.source, lang=gold.lang, limit=k, mode=mode)
                results[name][gold.id] = first_rank([(h.page_slug, h.anchor) for h in hits], gold.expect)
                print(f"{name:<24} {gold.id:<22} {results[name][gold.id]}", file=sys.stderr)
    finally:
        await dispose_engine()
    return render(results, golds, k)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Recall of the knowledge index on the gold queries.")
    parser.add_argument("--k", type=int, default=5)
    print(asyncio.run(run(parser.parse_args().k)))
