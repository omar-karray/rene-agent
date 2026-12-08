"""Recall of the knowledge index on gold queries (TU.4 lane B1, ADR-052): `make knowledge-eval`.

    docker compose exec -T -e PYTHONPATH=/app copilot-api python /repo/evals/knowledge/run.py [--k 5]

Runs inside copilot-api, on the indexed table and the configured embedder (ADR-055: the self-hosted model
server by default; no LLM call). Read-only. Each gold query of `queries.yaml` is asked three ways, through the
production search (`KnowledgeSearch.search`): cosine only, full text only, and hybrid (both, fused by RRF). It
prints, per mode, recall@k (a query passes when one expected section is in the first k hits) and the mean
reciprocal rank, then the rank of the first expected section per query and mode.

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
from app.retrieval.knowledge_search import Mode

# The scoring is shared with the grounding's retrieval eval (ADR-059); the tests read `matches` here.
from app.retrieval.recall import first_rank, matches, mrr, parse_section, recall_at

__all__ = ["first_rank", "matches", "mrr", "recall_at"]

QUERIES = Path(__file__).with_name("queries.yaml")


@dataclass(frozen=True)
class Gold:
    id: str
    query: str
    source: Source
    lang: Lang
    expect: tuple[tuple[str, str], ...]  # (page_slug, anchor)


def load(path: Path = QUERIES) -> list[Gold]:
    raw: list[dict[str, Any]] = yaml.safe_load(path.read_text(encoding="utf-8"))
    golds = []
    for item in raw:
        if (item["source"], item["lang"]) not in (("wiki", "fr"), ("docs", "fr"), ("docs", "en")):
            raise ValueError(f"{item['id']}: no {item['source']} pages in {item['lang']}")
        expect = tuple(parse_section(e) for e in item["expect"])
        golds.append(
            Gold(item["id"], item["query"], cast(Source, item["source"]), cast(Lang, item["lang"]), expect)
        )
    if len({g.id for g in golds}) != len(golds):
        raise ValueError("two gold queries share an id")
    return golds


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
    from app.retrieval.knowledge_search import KnowledgeSearch, SqlChunkQueries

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
