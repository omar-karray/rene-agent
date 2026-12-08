"""Measurements of the stories graph's model steps (T6.2, T6.3): the INVEST critic and the relative estimate.

    cd api && PYTHONPATH=. uv run python ../evals/stories/run.py critic --provider local
    cd api && PYTHONPATH=. uv run python ../evals/stories/run.py estimate --provider local [--repeat 3]

- `critic`: the production `StoryCritic` on `invest_cases.yaml`: the canon's 5 reference stories (delivered
  and estimated by the team: no `ko` expected) and 6 variants broken by hand on one letter each. Detection
  rate = variants whose broken letter reads `ko`; flagged rate = `ko` or `fragile`; false-ko rate = reference
  stories with any `ko`. 11 model calls (22 at most, with retries).
- `estimate`: leave-one-out on the 5 reference stories: each is estimated by the production `StoryEstimator`
  built on the other four, its own points hidden. Exact = the team's points; within one step = the same or an
  adjacent Fibonacci value. `--repeat n` runs the set n times; stability = stories given the same points every
  time. 5 model calls per repeat (10 at most, with retries).
- The references are ordered for the model by the configured embedder, as in the API (ADR-055). On the host
  it may be out of reach: `--embedder fake` orders them by word overlap instead (the order is the only thing
  the embedder changes; it is recorded in the run file).
- Everything is scored here, by code (hard rule 1). Nothing is recorded for replay. On `mistral` the cloud
  client pseudonymises PII with the seed files as its lexicon (TT.1, ADR-058; no database on the host). Each
  run is written to `evals/stories/runs/`.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import yaml

from app.core.embeddings import Embedder, EmbeddingError, FakeEmbedder, get_embedder
from app.core.llm import (
    LLMOutputError,
    LLMRouter,
    LLMUnavailable,
    ModelProvider,
    check_health,
    local_env,
)
from app.core.pii_sources import file_pseudonymizer
from app.domain.estimation import FIBONACCI
from app.domain.invest import INVEST_KEYS, Level
from app.domain.story import Criterion, UserStory
from app.graphs import stories_critic, stories_estimate
from app.graphs.analyze_extract import render_modules
from app.graphs.stories_critic import StoryCritic
from app.graphs.stories_estimate import StoryEstimator, reference_story, references_of
from app.seed.world import World, load_world

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
CASES = HERE / "invest_cases.yaml"
RUNS = HERE / "runs"
PROVIDERS: tuple[ModelProvider, ...] = ("local", "mistral")
STORY_FIELDS = ("title", "as_a", "i_want", "so_that", "out_of_scope", "dependencies", "open_questions")


# ── The cases ───────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Case:
    id: str
    story: UserStory
    expect_ko: tuple[str, ...] = ()  # empty: a reference story, no `ko` expected

    @property
    def broken(self) -> bool:
        return bool(self.expect_ko)


def load_cases(world: World, path: Path = CASES) -> list[Case]:
    """The reference stories as they are, then each variant: its reference with the given fields replaced."""
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    by_id = {b.id: b for b in world.backlog}
    cases = [Case(id=rid, story=reference_story(by_id[rid])) for rid in raw["references"]]
    for variant in raw["variants"]:
        changes: dict[str, Any] = {k: variant[k] for k in STORY_FIELDS if k in variant}
        if "acceptance_criteria" in variant:
            changes["acceptance_criteria"] = tuple(Criterion(**c) for c in variant["acceptance_criteria"])
        for key in ("out_of_scope", "dependencies", "open_questions"):
            if key in changes:
                changes[key] = tuple(changes[key])
        base = reference_story(by_id[variant["base"]])
        story = UserStory.model_validate(base.model_dump() | changes)  # validated like any story
        unknown = set(variant["expect_ko"]) - set(INVEST_KEYS)
        if not variant["expect_ko"] or unknown:
            raise ValueError(
                f"{variant['id']}: expect_ko must name INVEST letters, got {variant['expect_ko']}"
            )
        cases.append(Case(id=variant["id"], story=story, expect_ko=tuple(variant["expect_ko"])))
    return cases


# ── Scoring (code, hard rule 1) ─────────────────────────────────────────────────────────────────────


def rate(part: int, whole: int) -> float | None:
    return None if whole == 0 else round(part / whole, 3)


def score_critic(cases: Sequence[Case], levels: Mapping[str, Mapping[str, Level] | None]) -> dict[str, Any]:
    """`levels`: per case id, the level of each letter, or None when the call failed after its retry."""
    answered = [c for c in cases if levels.get(c.id) is not None]
    broken = [c for c in answered if c.broken]
    references = [c for c in answered if not c.broken]

    def read(case: Case, accepted: set[str]) -> bool:
        got = levels[case.id] or {}
        return all(got.get(key) in accepted for key in case.expect_ko)

    def any_ko(case: Case) -> bool:
        return "ko" in (levels[case.id] or {}).values()

    return {
        "cases": len(cases),
        "failed": [c.id for c in cases if levels.get(c.id) is None],
        "detection_rate": rate(sum(read(c, {"ko"}) for c in broken), len(broken)),
        "flagged_rate": rate(sum(read(c, {"ko", "fragile"}) for c in broken), len(broken)),
        "false_ko_rate": rate(sum(any_ko(c) for c in references), len(references)),
        "missed": [c.id for c in broken if not read(c, {"ko"})],
        "false_ko": [c.id for c in references if any_ko(c)],
    }


def score_estimates(truth: Mapping[str, int], rounds: Sequence[Mapping[str, int | None]]) -> dict[str, Any]:
    """`rounds`: per repeat, the points given to each reference story (None: the call failed)."""
    pairs = [(rid, got) for answers in rounds for rid, got in answers.items() if got is not None]
    exact = sum(got == truth[rid] for rid, got in pairs)
    near = sum(abs(FIBONACCI.index(got) - FIBONACCI.index(truth[rid])) <= 1 for rid, got in pairs)
    complete = [rid for rid in truth if all(r.get(rid) is not None for r in rounds)]
    stable = [rid for rid in complete if len({r[rid] for r in rounds}) == 1]
    return {
        "estimates": len(pairs),
        "failed": sum(got is None for answers in rounds for got in answers.values()),
        "exact_rate": rate(exact, len(pairs)),
        "within_one_step_rate": rate(near, len(pairs)),
        "stability_rate": rate(len(stable), len(complete)) if len(rounds) > 1 else None,
        "by_story": {rid: [r.get(rid) for r in rounds] for rid in truth},
    }


# ── Running ─────────────────────────────────────────────────────────────────────────────────────────


def eval_env(provider: str) -> dict[str, str]:
    """As `evals/run.py`: `.env` (the containers' view of the host) read from the host itself."""
    env: dict[str, str] = {}
    dotenv = ROOT / ".env"
    if dotenv.is_file():
        for line in dotenv.read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.lstrip().startswith("#") and "=" in line:
                key, _, value = line.partition("=")
                env[key.strip()] = value.strip().strip("'\"")
    env |= os.environ
    # the containers' view of the host, rewritten under the canonical name (`local_env` also reads
    # `LMSTUDIO_URL`)
    env["LOCAL_LLM_URL"] = local_env(env, "URL").replace("host.docker.internal", "127.0.0.1")
    env["LLM_PROVIDER"] = provider
    env["LLM_RECORD"] = "false"
    return env


@dataclass
class Report:
    kind: str
    provider: str
    model: str
    prompt: str
    meta: dict[str, Any] = field(default_factory=dict)
    items: list[dict[str, Any]] = field(default_factory=list)
    summary: dict[str, Any] = field(default_factory=dict)


async def run_critic(router: LLMRouter, world: World, report: Report) -> None:
    critic = StoryCritic.from_world(world)
    cases = load_cases(world)
    levels: dict[str, dict[str, Level] | None] = {}
    for case in cases:
        try:
            critiqued = await critic.critique(router, case.story)
        except (LLMOutputError, LLMUnavailable) as e:
            levels[case.id] = None
            report.items.append({"id": case.id, "error": f"{type(e).__name__}: {e}"[:300]})
            print("!", end="", flush=True)
            continue
        levels[case.id] = {c.key: c.level for c in critiqued.criteria}
        report.items.append(
            {
                "id": case.id,
                "expect_ko": list(case.expect_ko),
                "levels": levels[case.id],
                "criteria": [c.model_dump() for c in critiqued.criteria],
                "attempts": critiqued.attempts,
                "seconds": round(critiqued.seconds, 2),
            }
        )
        print("." if critiqued.attempts == 1 else "r", end="", flush=True)
    report.summary = score_critic(cases, levels)


async def run_estimate(
    router: LLMRouter, world: World, embedder: Callable[[], Embedder], repeat: int, report: Report
) -> None:
    references = references_of(world)
    by_id = {b.id: b for b in world.backlog}
    rounds: list[dict[str, int | None]] = []
    modules = render_modules(world.modules)
    for n in range(repeat):
        answers: dict[str, int | None] = {}
        for held in references:
            others = tuple(r for r in references if r.id != held.id)
            estimator = StoryEstimator(references=others, modules=modules, embedder=embedder)
            try:
                estimated = await estimator.estimate(router, reference_story(by_id[held.id]))
            except (LLMOutputError, LLMUnavailable) as e:
                answers[held.id] = None
                report.items.append(
                    {"round": n + 1, "id": held.id, "error": f"{type(e).__name__}: {e}"[:300]}
                )
                print("!", end="", flush=True)
                continue
            answers[held.id] = estimated.estimate.points
            report.items.append(
                {
                    "round": n + 1,
                    "id": held.id,
                    "truth": held.points,
                    "estimate": estimated.estimate.model_dump(mode="json"),
                    "attempts": estimated.attempts,
                    "seconds": round(estimated.seconds, 2),
                }
            )
            print("." if estimated.attempts == 1 else "r", end="", flush=True)
        rounds.append(answers)
    report.summary = score_estimates({r.id: r.points for r in references}, rounds)


async def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("kind", choices=("critic", "estimate"))
    parser.add_argument("--provider", required=True, choices=PROVIDERS)
    parser.add_argument("--repeat", type=int, default=1, help="estimate: rounds over the 5 stories")
    parser.add_argument("--embedder", choices=("model", "fake"), default="model", help="estimate: see above")
    args = parser.parse_args(argv)
    provider = cast(ModelProvider, args.provider)

    router = LLMRouter(eval_env(provider), masker=file_pseudonymizer(ROOT))
    embedder: Callable[[], Embedder] = get_embedder
    if args.kind == "estimate":
        if args.embedder == "fake":
            embedder = FakeEmbedder  # deterministic: a new instance gives the same vectors
        else:
            try:
                get_embedder().embed(["probe"])  # a server off or a missing cache stops here, before any call
            except EmbeddingError as e:
                print(f"eval stopped: {e}. Run it with --embedder fake. No number was produced.")
                return 1
    health = await check_health(router.configs[provider])
    if health.status != "ok":
        print(f"eval stopped: {provider} is {health.status} ({health.detail}). No number was produced.")
        return 1

    world = load_world()
    model = router.configs[provider].model
    prompt = (stories_critic.PROMPT if args.kind == "critic" else stories_estimate.PROMPT).ref
    report = Report(kind=args.kind, provider=provider, model=model, prompt=prompt)
    report.meta = {
        "date": datetime.now(UTC).isoformat(timespec="seconds"),
        "repeat": args.repeat if args.kind == "estimate" else None,
        "embedder": args.embedder if args.kind == "estimate" else None,
    }
    print(f"{args.kind} · {provider} ({model}) · {prompt}")
    if args.kind == "critic":
        await run_critic(router, world, report)
    else:
        await run_estimate(router, world, embedder, args.repeat, report)
    print()
    print(json.dumps(report.summary, ensure_ascii=False, indent=1))

    RUNS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%z")
    path = RUNS / f"{stamp}_{provider}_{args.kind}_{prompt.replace(' ', '-')}.json"
    body = {"kind": report.kind, "provider": provider, "model": model, "prompt": prompt, **report.meta}
    body |= {"summary": report.summary, "items": report.items}
    path.write_text(json.dumps(body, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"→ {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
