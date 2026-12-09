"""Backlog matching measured on the live data (TR.2): `make eval-match VARIANT=shortlist|v1|v2`.

    python /repo/evals/match.py <variant> [--provider local]   # JSON on stdout, progress on stderr

Runs inside copilot-api, where the database, Plane and the embedding model are at hand; `make eval-match`
keeps the JSON under `evals/runs/` and the console's Utilities page launches the same command. Each run
is recorded in the `eval_run` table (kinds `match.shortlist`, `match.v1`, `match.v2`, TC.32). Read-only on
René's data: it writes nothing to his tables or to Plane.

- **What is judged.** The drafts a from-zero analysis would judge: `gather` on the stored themes and the
  residual items, with no saved request (the same code as the `analyze` graph), each rendered by
  `render_need`. Not the saved requests: those are after the fold, where a residual matched by an earlier run
  is already inside its holder and would never be judged again (the false pass of G1's review).
- **Variants.** `shortlist`: no model call; for three shortlists (top 3 = v1, top 5, top 5 + the parent hint
  = v2), how often the item the labels expect is among those shown. `v1`: the frozen v1 judge
  (`evals/match_v1/match_to_backlog.md`, index or 0, top 3). `v2`: the production step (`match_needs`). Each
  judge variant makes one call per draft with something to show (~24 on the golden state).
- **Scoring**, by code against `seed/labels.json` (`app/e2e/checks.py`, the same scorers as G1): precision
  and recall per draft (each judge call) and per feedback (what Reach reads), shortlist recall, recall with
  and without a parent hint (there is no held-out set: the two populations are reported apart), and the
  precision guard: comments under a ticket that is not their need, pulled onto it or not.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import time
from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, Field
from sqlalchemy import exists, or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.analysis.requests.brief import render_need
from app.analysis.requests.match import (
    PROMPT,
    BacklogItem,
    PlaneBacklog,
    match_needs,
    need_of,
    render_tickets,
)
from app.core.embeddings import get_embedder
from app.core.llm import LLMOutputError, LLMRouter, LLMUnavailable, ModelProvider, check_health
from app.core.prompts import load_prompt
from app.core.settings import get_settings
from app.db.models import Channel, Evidence, Feedback, Theme, feedback_theme
from app.db.session import dispose_engine, get_sessionmaker
from app.domain.requests import (
    PARENT_LIMIT,
    REQUEST_KINDS,
    SHORTLIST_FLOOR,
    SHORTLIST_SIZE,
    Candidate,
    Draft,
    ThemeGroup,
    Vector,
    Voice,
    candidates,
    comments_under,
    gather,
)
from app.domain.vocabulary import FeedbackKind
from app.e2e.checks import (
    Decision,
    decision_scores,
    expected_item,
    feedback_scores,
    recall_split,
    shortlist_recall,
)
from app.e2e.labels import Label, dataset_id, load_labels
from app.e2e.stack import plane_refs
from app.evalruns.record import recorded, run_main
from app.stories.delivery.plane import EXTERNAL_SOURCE as STORIES_SOURCE

HERE = Path(__file__).resolve().parent
VARIANTS = ("shortlist", "v1", "v2")
V1_PROMPT = load_prompt("match_to_backlog", HERE / "match_v1")
V1_SIZE = 3
# The shortlists compared at 0 calls: (size, parents forced in).
SHORTLISTS: dict[str, tuple[int, int]] = {
    "top3 (v1)": (V1_SIZE, 0),
    "top5": (SHORTLIST_SIZE, 0),
    "top5+parent (v2)": (SHORTLIST_SIZE, PARENT_LIMIT),
}


def log(message: str) -> None:
    print(f"  {message}", file=sys.stderr, flush=True)


# ── The data, as the analysis would judge it ────────────────────────────────────────────────────────


@dataclass(frozen=True)
class World:
    drafts: list[Draft]
    items: list[BacklogItem]
    vectors: list[Vector]  # one per work item title
    dataset: dict[str, str]  # feedback database id → dataset id (FB-0001)
    labels: dict[str, Label]  # dataset id → label

    def backlog_id(self, item: BacklogItem) -> str:
        return item.external_id or item.ref

    def labels_of(self, draft: Draft) -> tuple[Label, ...]:
        found = (self.dataset.get(v.feedback_id) for v in draft.evidence)
        return tuple(self.labels[i] for i in found if i is not None and i in self.labels)

    def under(self, draft: Draft) -> dict[int, int]:
        """Work item index → the draft's shown comments under it (`domain.comments_under`)."""
        return comments_under((v.comment_ref for v in draft.shown), [set(i.comment_ids) for i in self.items])

    def parented(self, draft: Draft) -> bool:
        return bool(self.under(draft))

    def shown(self, draft: Draft, size: int, parent_limit: int) -> list[Candidate]:
        under = self.under(draft) if parent_limit else {}
        return candidates(
            draft.centroid, self.vectors, under, size=size, floor=SHORTLIST_FLOOR, parent_limit=parent_limit
        )

    def off_label(self, draft: Draft) -> list[tuple[str, str]]:
        """(dataset id, backlog id) of the draft's comments under a work item that is not their label."""
        parent = {c: self.backlog_id(i) for i in self.items for c in i.comment_ids}
        out = []
        for v in draft.evidence:
            ds = self.dataset.get(v.feedback_id)
            under = parent.get(v.comment_ref or "")
            if under is not None and ds in self.labels and self.labels[ds].backlog_match != under:
                out.append((ds, under))
        return out


# ── The drafts' sources: a frozen copy of v1's request store ────────────────────────────────────────


async def v1_sources(sessions: async_sessionmaker[AsyncSession]) -> tuple[list[ThemeGroup], list[Voice]]:
    """The themes with their members and the analysed items in no theme that may name a need, each as a
    `Voice`: the reads of v1's `SqlRequestStore.request_sources` (`graphs/request_store.py`), this eval's
    frozen copy since the v1 analysis was deleted (TC.39). Only what `gather` reads here: no saved request."""
    in_theme = exists().where(feedback_theme.c.feedback_id == Feedback.id)
    is_evidence = exists().where(Evidence.feedback_id == Feedback.id)
    voices_query = (
        select(
            Feedback.id,
            Feedback.kind,
            Feedback.feature_requests,
            Feedback.key_quote,
            Feedback.raw_text,
            Feedback.embedding,
            Feedback.suspicious_instruction,
            Feedback.channel,
            Feedback.source_ref,
            Feedback.account_id,
        )
        .where(
            Feedback.processed_at.is_not(None),
            Feedback.embedding.is_not(None),
            Feedback.kind.is_not(None),
            or_(in_theme, is_evidence, Feedback.kind.in_(sorted(REQUEST_KINDS))),
        )
        .order_by(Feedback.id)
    )
    async with sessions() as session:
        voices: dict[str, Voice] = {}
        for fid, kind, needs, quote, text, vector, suspicious, channel, source_ref, account in (
            await session.execute(voices_query)
        ).tuples():
            assert vector is not None and kind is not None  # the query keeps rows with both only
            voices[str(fid)] = Voice(
                feedback_id=str(fid),
                kind=cast(FeedbackKind, str(kind)),  # the column's CHECK holds the vocabulary
                needs=tuple(needs or ()),
                quote=quote or text[:300],
                vector=tuple(float(x) for x in vector),
                suspicious=bool(suspicious),
                comment_ref=source_ref if channel == Channel.COMMENT else None,
                account_id=account,
            )
        members: dict[int, list[Voice]] = defaultdict(list)
        for fid, theme_id in (await session.execute(select(feedback_theme))).tuples():
            if str(fid) in voices:
                members[theme_id].append(voices[str(fid)])
        themes = [
            ThemeGroup(i, label, summary, problem, tuple(members[i]))
            for i, label, summary, problem in (
                await session.execute(
                    select(Theme.id, Theme.label, Theme.summary, Theme.user_problem).order_by(Theme.id)
                )
            ).tuples()
            if members[i]
        ]
    themed = {v.feedback_id for group in themes for v in group.members}
    residual = [v for i, v in voices.items() if i not in themed and v.kind in REQUEST_KINDS]
    return themes, residual


async def load_world() -> World:
    settings = get_settings()
    sessions = get_sessionmaker()
    themes, residual = await v1_sources(sessions)
    drafts = list(gather(themes, (), residual).drafts)
    # The labels describe the seeded backlog. A story the PO approved earlier (G1, a demo) is in Plane too,
    # written from one of these very drafts: matching it is right, but the labels, older than it, call it
    # wrong. The measure leaves our own items out (run 1 of v2 scored theme-1 → story-1 as a miss).
    items = [i for i in await PlaneBacklog(settings).items() if i.external_source != STORIES_SOURCE]
    vectors = await asyncio.to_thread(get_embedder().embed, [i.title for i in items]) if items else []
    refs = await plane_refs(settings)
    async with sessions() as session:
        rows = (await session.execute(select(Feedback.id, Feedback.channel, Feedback.source_ref))).tuples()
        dataset = {
            str(i): ds for i, channel, ref in rows if (ds := dataset_id(str(channel), ref, refs.feedback))
        }
    labels = load_labels(settings.repo_dir / "seed")
    log(f"{len(drafts)} drafts, {len(items)} work items, {len(dataset)} feedback traced to the dataset")
    return World(drafts, items, [list(v) for v in vectors], dataset, labels)


# ── The variants ────────────────────────────────────────────────────────────────────────────────────


def row(
    world: World, draft: Draft, shown: Sequence[Candidate], matched: str | None, **extra: Any
) -> dict[str, Any]:
    labels = world.labels_of(draft)
    items = [world.items[c.index] for c in shown]
    return {
        "key": draft.key,
        "theme": draft.theme.label if draft.theme else None,
        "evidence": [world.dataset.get(v.feedback_id, v.feedback_id) for v in draft.evidence],
        "expected": expected_item(labels),
        "matched": matched,
        "shortlist": [world.backlog_id(i) for i in items],
        "similarity": [c.similarity for c in shown],
        "hinted": [world.backlog_id(i) for i, c in zip(items, shown, strict=True) if c.under],
        "parented": world.parented(draft),
        "off_label": [{"feedback": ds, "under": bl} for ds, bl in world.off_label(draft)],
        **extra,
    }


def decisions(world: World, rows: Sequence[dict[str, Any]]) -> list[Decision]:
    by_key = {d.key: d for d in world.drafts}
    return [
        Decision(
            key=r["key"],
            labels=world.labels_of(by_key[r["key"]]),
            matched=r["matched"],
            shortlist=tuple(r["shortlist"]),
            parented=r["parented"],
        )
        for r in rows
        if "error" not in r
    ]


def shortlists(world: World) -> dict[str, Any]:
    """Shortlist recall for each shortlist compared, 0 model calls."""
    out: dict[str, Any] = {}
    rows: list[dict[str, Any]] = []
    for name, (size, parents) in SHORTLISTS.items():
        found = [row(world, d, world.shown(d, size, parents), None) for d in world.drafts]
        out[name] = {k: list(v) for k, v in shortlist_recall(decisions(world, found)).items()}
        if name == "top5+parent (v2)":
            rows = found
    return {"metrics": {"shortlist_recall": out}, "rows": rows, "calls": 0}


class V1Verdict(BaseModel):
    """The v1 judge's answer, frozen with its prompt (`BacklogVerdict` until TR.2)."""

    justification: str = Field(
        min_length=10,
        max_length=500,
        description="Ce que demande le besoin, ce que fait le ticket choisi ou pourquoi aucun ne convient.",
    )
    ticket: int = Field(ge=0, description="L'index du ticket qui répond au même besoin, 0 si aucun.")


def v1_check(shown: int) -> Callable[[V1Verdict], V1Verdict]:
    def check(verdict: V1Verdict) -> V1Verdict:
        if verdict.ticket > shown:
            raise ValueError(
                f"ticket {verdict.ticket} : il n'y a que les tickets d'index 1 à {shown} ; "
                "réponds par l'index d'un ticket reçu, ou 0 si aucun ne répond au même besoin"
            )
        return verdict

    return check


def v1_messages(draft: Draft, items: Sequence[BacklogItem]) -> list[BaseMessage]:
    return [
        SystemMessage(V1_PROMPT.render_system()),
        HumanMessage(V1_PROMPT.render_user(besoin=render_need(draft), tickets=render_tickets(items))),
    ]


async def judge_v1(router: LLMRouter, world: World) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    calls = 0
    for draft in world.drafts:
        shown = world.shown(draft, V1_SIZE, 0)
        if not shown:
            rows.append(row(world, draft, shown, None, reason="no candidate"))
            continue
        items = [world.items[c.index] for c in shown]
        calls += 1
        try:
            result = await router.structured(V1Verdict, v1_messages(draft, items), check=v1_check(len(items)))
        except LLMOutputError as e:
            rows.append(row(world, draft, shown, None, error=str(e)[:300]))
            continue
        verdict = result.value
        matched = world.backlog_id(items[verdict.ticket - 1]) if verdict.ticket else None
        rows.append(row(world, draft, shown, matched, reason=verdict.justification, attempts=result.attempts))
        log(f"v1 {draft.key}: {matched}")
    return {"rows": rows, "calls": calls}


async def judge_v2(router: LLMRouter, world: World) -> dict[str, Any]:
    """The production step, on every draft at once (`match_needs`, one call per draft to judge)."""
    by_id = {i.id: i for i in world.items}
    matching = await match_needs(
        router,
        [need_of(d) for d in world.drafts],
        world.items,
        world.vectors,
        on_call=lambda c: log(f"v2 {c.key}: {'ok' if c.ok else 'FAILED'} {c.seconds:.1f}s"),
    )
    if matching.stopped:
        raise LLMUnavailable(matching.stopped)
    rows: list[dict[str, Any]] = []
    for draft in world.drafts:
        shown = world.shown(draft, SHORTLIST_SIZE, PARENT_LIMIT)  # the same candidates as the step's
        if draft.key in matching.failed:
            rows.append(row(world, draft, shown, None, error=matching.failed[draft.key][:300]))
            continue
        m = matching.matches[draft.key]
        rows.append(
            row(
                world,
                draft,
                shown,
                world.backlog_id(by_id[m.work_item_id]) if m.work_item_id else None,
                reason=m.reason,
                need=m.need,
                relations=[
                    {
                        "item": world.backlog_id(by_id[j.id]),
                        "relation": j.relation,
                        "justification": j.justification,
                    }
                    for j in m.relations
                ],
            )
        )
    return {"rows": rows, "calls": len(matching.calls)}


def judge_metrics(world: World, rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    judged = decisions(world, rows)
    per_draft = decision_scores(judged)
    per_feedback = feedback_scores(judged)
    off = [(r, o) for r in rows for o in r["off_label"]]
    pulled = [f"{r['key']}: {o['feedback']} under {o['under']}" for r, o in off if r["matched"] == o["under"]]
    return {
        "per_draft": {
            "precision": per_draft.precision,
            "recall": per_draft.recall,
            "misses": list(per_draft.misses),
        },
        "per_feedback": {"precision": per_feedback.precision, "recall": per_feedback.recall},
        "recall_split": recall_split(judged),
        "shortlist_recall": {k: list(v) for k, v in shortlist_recall(judged).items()},
        "off_label": {"comments": len(off), "pulled": pulled},
        "errors": sum(1 for r in rows if "error" in r),
    }


async def measure(variant: str, router: LLMRouter | None) -> dict[str, Any]:
    world = await load_world()
    started = time.monotonic()
    meta: dict[str, Any] = {
        "kind": "match",
        "variant": variant,
        "date": datetime.now(UTC).isoformat(timespec="seconds"),
        "drafts": len(world.drafts),
        "work_items": len(world.items),
        "floor": SHORTLIST_FLOOR,
    }
    if router is None:
        result = shortlists(world)
        meta |= {"prompt": None, "provider": None, "model": None, "calls": 0}
        return {"meta": meta | {"wall_s": round(time.monotonic() - started, 1)}, **result}
    result = await (judge_v1(router, world) if variant == "v1" else judge_v2(router, world))
    meta |= {
        "prompt": prompt_of(variant),
        "provider": "local",
        "model": router.configs["local"].model,
        "calls": result["calls"],
        "shortlist_size": V1_SIZE if variant == "v1" else SHORTLIST_SIZE,
        "parent_limit": 0 if variant == "v1" else PARENT_LIMIT,
        "wall_s": round(time.monotonic() - started, 1),
    }
    return {"meta": meta, "metrics": judge_metrics(world, result["rows"]), "rows": result["rows"]}


def prompt_of(variant: str) -> str:
    return V1_PROMPT.ref if variant == "v1" else PROMPT.ref


async def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("variant", choices=VARIANTS)
    parser.add_argument("--provider", choices=("local",), help="the judges: the local model only")
    args = parser.parse_args(argv)
    router: LLMRouter | None = None
    prompts: list[str] = []
    if args.variant != "shortlist":
        router = LLMRouter({**os.environ, "LLM_PROVIDER": "local"})
        health = await check_health(router.configs["local"])
        if health.status != "ok":
            log(f"eval stopped: the local model is {health.status} ({health.detail}). No number was produced")
            return 1
        prompts = [prompt_of(args.variant)]
    provider: ModelProvider | None = None if router is None else "local"
    model = None if router is None else router.configs["local"].model
    try:
        async with recorded(f"match.{args.variant}", provider=provider, model=model, prompts=prompts) as rec:
            body = await measure(args.variant, router)
            rec.keep(body)
    finally:
        await dispose_engine()
    print(json.dumps(body, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(run_main(main))
