"""Measurements of the stories graph's model steps (T6.2, T6.3, TV.1 S1): the draft, the INVEST critic and the
relative estimate.

    make eval-stories PROVIDER=local KIND=draft [LIMIT=n]
    make eval-stories PROVIDER=local KIND=critic [LIMIT=n]
    make eval-stories PROVIDER=local KIND=estimate [REPEAT=3]

- `draft` (stories v2, review §8.5): the production `StoryDrafter` on `draft_cases.yaml`, requests frozen from
  the golden state (the request, its needs with their quotes, the theme's problems, the cited headings), each
  with its why. Scored per case: the persona against the gold personas of the needs' authors
  (`seed/data/slots.json`, `author.persona`, the majority; a tie accepts each); cited needs within those
  shown, and the recall of the case's key needs; `problem` equal to the case's; 2 to 5 criteria; no customer
  name (the redaction detectors on the seed lexicon); no figure absent from what the draft read; then the
  first critique (stories v2's `StoryCritic`, on the cited needs' statements) passed or not; model calls
  and seconds. One draft call per case (two with the retry), plus one critique (`--no-critic`: none). Cases
  marked `sample: true` show the file's shape; the lead writes the measured ones.

- `critic`: the production `StoryCritic` on `invest_cases.yaml`: the canon's 5 reference stories (delivered
  and estimated by the team: no `ko` expected) and 6 variants broken by hand on one letter each. Detection
  rate = variants whose broken letter reads `ko`; flagged rate = `ko` or `fragile`; false-ko rate = reference
  stories with any `ko`. 11 model calls (22 at most, with retries).
- `estimate`: leave-one-out on the 5 reference stories: each is estimated by the production `StoryEstimator`
  built on the other four, its own points hidden. Exact = the team's points; within one step = the same or an
  adjacent Fibonacci value. `--repeat n` runs the set n times; stability = stories given the same points every
  time. 5 model calls per repeat (10 at most, with retries).
- The references are ordered for the model by the configured embedder, as in the API (ADR-055); out of
  reach, `--embedder fake` orders them by word overlap instead (the order is the only thing the embedder
  changes; it is recorded in the run).
- Everything is scored here, by code (hard rule 1). On `mistral` the cloud client pseudonymises PII with the
  seed files as its lexicon (TT.1, ADR-058).
- Runs in copilot-api since TC.32 (ADR-095), as every step eval; the console's Utilities page launches the
  same command. Each run is recorded in the `eval_run` table (`app/evalruns/record.py`); its JSON is
  printed on stdout (make keeps it under `evals/stories/runs/`), its progress on stderr.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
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
)
from app.core.model_io import render_modules
from app.core.pii_sources import file_pseudonymizer, read_file_names
from app.core.redaction import Lexicon
from app.core.text_checks import invented_numbers, numbers_in
from app.evalruns.record import recorded, run_main
from app.seed.world import World, load_world
from app.stories.basis.model import DraftNeed, StoryInput
from app.stories.basis.problems import check_problem
from app.stories.basis.select import MAX_NEEDS
from app.stories.drafting import draft as stories_drafting
from app.stories.drafting.check import customer_names
from app.stories.drafting.draft import StoryDrafter
from app.stories.estimation import estimate as stories_estimate
from app.stories.estimation.estimate import StoryEstimator
from app.stories.estimation.references import reference_story, references_of
from app.stories.estimation.scale import FIBONACCI
from app.stories.model import Criterion, NeedRef, UserStory
from app.stories.review import critic as stories_critic
from app.stories.review.critic import StoryCritic
from app.stories.review.invest import INVEST_KEYS, Level, passed

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
CASES = HERE / "invest_cases.yaml"
DRAFT_CASES = HERE / "draft_cases.yaml"
SLOTS = ROOT / "seed" / "data" / "slots.json"
FEEDBACK = ROOT / "seed" / "data" / "feedback.json"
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


# ── The draft's cases (stories v2) ──────────────────────────────────────────────────────────────────

HANDLE = re.compile(r"^FB-(\d{4})$")  # a feedback slot of the frozen dataset: its author's gold persona
SCORED_CRITERIA = (2, 5)  # what the prompt asks; the schema allows 6


@dataclass(frozen=True)
class DraftCase:
    """A request frozen from the golden state, as a draft reads it, and what a right draft does with it.
    Each need is keyed by its feedback's slot handle (`FB-0006`) and position, so its author's persona is
    the gold one; the `NeedRef` of a case uses the handle's number as its feedback id."""

    id: str
    why: str
    sample: bool
    story_input: StoryInput
    handles: Mapping[NeedRef, str]
    key_needs: tuple[NeedRef, ...]
    problem: int | None
    personas: frozenset[str] = frozenset()  # the case's own gold, when it overrides the slots' majority


def need_ref(handle: str, position: int) -> NeedRef:
    match = HANDLE.match(handle)
    if match is None:
        raise ValueError(f"{handle}: a need's feedback is a slot handle (FB-0001)")
    return NeedRef(feedback_id=int(match[1]), position=position)


def _folded(text: str) -> str:
    return " ".join(text.split())


def slot_texts(path: Path = FEEDBACK) -> dict[str, str]:
    """Each slot's words (subject and body): the text a need's quotes are verbatim excerpts of."""
    items = json.loads(path.read_text(encoding="utf-8"))
    return {i["id"]: f"{i.get('subject') or ''}\n{i.get('body') or ''}" for i in items}


def slot_personas(path: Path = SLOTS) -> dict[str, str | None]:
    """Each slot's author's gold persona (None: an author the canon gives none)."""
    slots = json.loads(path.read_text(encoding="utf-8"))["slots"]
    return {s["id"]: (s.get("author") or {}).get("persona") for s in slots}


def _draft_case(raw: Mapping[str, Any], texts: Mapping[str, str] | None) -> DraftCase:
    case_id = str(raw["id"])
    needs: list[DraftNeed] = []
    handles: dict[NeedRef, str] = {}
    keys: list[NeedRef] = []
    for item in raw["needs"]:
        ref = need_ref(str(item["feedback"]), int(item.get("position", 0)))
        if ref in handles:
            raise ValueError(f"{case_id}: need {item['feedback']}#{ref.position} given twice")
        quotes = tuple(item["quotes"])
        source = _folded(texts.get(item["feedback"], "")) if texts is not None else None
        if source is not None and not all(_folded(q) in source for q in quotes):
            raise ValueError(f"{case_id}: a quote of {item['feedback']} is not verbatim in its text")
        needs.append(
            DraftNeed.model_validate(
                {
                    "ref": ref,
                    "statement": item["statement"],
                    "quotes": quotes,
                    "module": item.get("module"),
                    "channel": item["channel"],
                    "segment": item.get("segment"),
                    "resolution": item.get("resolution"),
                }
            )
        )
        handles[ref] = str(item["feedback"])
        if item.get("key"):
            keys.append(ref)
    if not 1 <= len(needs) <= MAX_NEEDS or not keys:
        raise ValueError(f"{case_id}: 1 to {MAX_NEEDS} needs, at least one of them `key: true`")
    problems = tuple(raw.get("problems") or ())
    expect = raw.get("expect") or {}
    try:
        problem = check_problem(expect.get("problem"), len(problems))
    except ValueError as e:
        raise ValueError(f"{case_id}: expect.problem: {e}") from e
    story_input = StoryInput(
        request_id=0,
        title=raw["request"]["title"],
        description=raw["request"]["description"],
        needs=tuple(needs),
        problems=problems,
        headings=tuple(raw.get("headings") or ()),
    )
    return DraftCase(
        id=case_id,
        why=str(raw["why"]),
        sample=bool(raw.get("sample", False)),
        story_input=story_input,
        handles=handles,
        key_needs=tuple(keys),
        problem=problem,
        personas=frozenset(expect.get("persona") or ()),
    )


def load_draft_cases(path: Path = DRAFT_CASES, texts: Mapping[str, str] | None = None) -> list[DraftCase]:
    """The cases, checked: unique ids, 1 to 8 needs keyed by slot handle, at least one key need, the expected
    problem one of the case's, and (with `texts`, the slots' words) every quote verbatim."""
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if raw.get("version") != 1:
        raise ValueError(f"{path.name}: version 1 expected")
    cases = [_draft_case(c, texts) for c in raw["cases"]]
    ids = [c.id for c in cases]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{path.name}: two cases share an id")
    return cases


def gold_personas(handles: Iterable[str], personas: Mapping[str, str | None]) -> frozenset[str]:
    """The majority persona of these slots' authors; every tied one; none when no author has one."""
    counts = Counter(p for h in handles if (p := personas.get(h)))
    top = max(counts.values(), default=0)
    return frozenset(p for p, n in counts.items() if n == top)


def story_texts(story: UserStory) -> list[str]:
    """Every text of a story the model wrote."""
    texts = [story.title, story.as_a, story.i_want, story.so_that]
    texts += [t for c in story.acceptance_criteria for t in (c.given, c.when, c.then)]
    return [*texts, *story.out_of_scope, *story.dependencies, *story.open_questions]


def input_texts(story_input: StoryInput) -> list[str]:
    """Every text a draft read: what a figure of the story may come from."""
    texts = [story_input.title, story_input.description, *story_input.problems, *story_input.headings]
    return texts + [t for n in story_input.needs for t in (n.statement, *n.quotes)]


def score_draft(
    case: DraftCase,
    story: UserStory,
    problem: int | None,
    gold: frozenset[str],
    lexicon: Lexicon,
    first_critique_passed: bool | None = None,
) -> dict[str, Any]:
    """One drafted case, scored by code. `gold`: the personas a right draft may choose (empty: unscored)."""
    shown = {n.ref for n in case.story_input.needs}
    cited = list(story.evidence_needs)
    allowed = {x for t in input_texts(case.story_input) for x in numbers_in(t)}
    texts = story_texts(story)
    found = sum(ref in cited for ref in case.key_needs)
    return {
        "persona": story.persona_id,
        "gold_personas": sorted(gold),
        "persona_ok": story.persona_id in gold if gold else None,
        "cited": [f"{case.handles.get(r, r.feedback_id)}#{r.position}" for r in cited],
        "cited_within_shown": bool(cited) and all(r in shown for r in cited),
        "key_recall": rate(found, len(case.key_needs)),
        "problem": problem,
        "expected_problem": case.problem,
        "problem_ok": problem == case.problem,
        "criteria": len(story.acceptance_criteria),
        "criteria_ok": SCORED_CRITERIA[0] <= len(story.acceptance_criteria) <= SCORED_CRITERIA[1],
        "name_hits": list(dict.fromkeys(n for t in texts for n in customer_names(t, lexicon))),
        "invented_figures": list(dict.fromkeys(x for t in texts for x in invented_numbers(t, allowed))),
        "first_critique_passed": first_critique_passed,
    }


def score_drafts(items: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The set's rates. An item with an `error` failed after its retry: counted apart, never as a miss."""
    answered = [i for i in items if "error" not in i]

    def share(key: str) -> float | None:
        values = [i[key] for i in answered if i.get(key) is not None]
        return rate(sum(bool(v) for v in values), len(values))

    recalls = [i["key_recall"] for i in answered if i.get("key_recall") is not None]
    calls = sum(int(i.get("calls", 0)) for i in items)
    seconds = sum(float(i.get("seconds", 0.0)) for i in items)
    return {
        "cases": len(items),
        "samples": sum(bool(i.get("sample")) for i in items),
        "failed": [i["id"] for i in items if "error" in i],
        "persona_rate": share("persona_ok"),
        "cited_within_shown_rate": share("cited_within_shown"),
        "key_recall": round(sum(recalls) / len(recalls), 3) if recalls else None,
        "problem_rate": share("problem_ok"),
        "criteria_rate": share("criteria_ok"),
        "name_hit_cases": [i["id"] for i in answered if i.get("name_hits")],
        "invented_figure_cases": [i["id"] for i in answered if i.get("invented_figures")],
        "first_critique_pass_rate": share("first_critique_passed"),
        "calls": calls,
        "calls_per_case": round(calls / len(items), 2) if items else None,
        "seconds": round(seconds, 1),
        "seconds_per_case": round(seconds / len(items), 1) if items else None,
    }


# ── Running ─────────────────────────────────────────────────────────────────────────────────────────


@dataclass
class Report:
    kind: str
    provider: str
    model: str
    prompt: str
    meta: dict[str, Any] = field(default_factory=dict)
    items: list[dict[str, Any]] = field(default_factory=list)
    summary: dict[str, Any] = field(default_factory=dict)


async def run_draft(
    router: LLMRouter,
    drafter: StoryDrafter,
    cases: Sequence[DraftCase],
    personas: Mapping[str, str | None],
    lexicon: Lexicon,
    report: Report,
    critic: stories_critic.StoryCritic | None = None,
) -> None:
    """Each case drafted once (its retry included), then critiqued once on the needs it cites."""
    for case in cases:
        try:
            drafted = await drafter.draft(router, case.story_input)
        except (LLMOutputError, LLMUnavailable) as e:
            report.items.append(
                {"id": case.id, "sample": case.sample, "error": f"{type(e).__name__}: {e}"[:300]}
            )
            say("!", end="")
            continue
        item: dict[str, Any] = {"id": case.id, "sample": case.sample}
        calls, seconds, verdict = drafted.attempts, drafted.seconds, None
        if critic is not None:
            cited = set(drafted.story.evidence_needs)
            statements = [n.statement for n in case.story_input.needs if n.ref in cited]
            try:
                critiqued = await critic.critique(router, drafted.story, statements)
            except (LLMOutputError, LLMUnavailable) as e:
                item["critic_error"] = f"{type(e).__name__}: {e}"[:300]
            else:
                verdict = passed(critiqued.criteria)
                item["critic_prompt"] = critiqued.prompt
                calls, seconds = calls + critiqued.attempts, seconds + critiqued.seconds
        gold = case.personas or gold_personas(case.handles.values(), personas)
        item |= score_draft(case, drafted.story, drafted.problem_index, gold, lexicon, verdict)
        item |= {
            "attempts": drafted.attempts,
            "calls": calls,
            "seconds": round(seconds, 2),
            "story": drafted.story.model_dump(mode="json"),
        }
        report.items.append(item)
        say("." if drafted.attempts == 1 else "r", end="")
    report.summary = score_drafts(report.items)


async def run_critic(router: LLMRouter, world: World, report: Report, limit: int | None = None) -> None:
    critic = StoryCritic.from_world(world)
    cases = load_cases(world)[:limit]
    levels: dict[str, dict[str, Level] | None] = {}
    for case in cases:
        try:
            critiqued = await critic.critique(router, case.story, ())  # the cases carry no needs (yet)
        except (LLMOutputError, LLMUnavailable) as e:
            levels[case.id] = None
            report.items.append({"id": case.id, "error": f"{type(e).__name__}: {e}"[:300]})
            say("!", end="")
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
        say("." if critiqued.attempts == 1 else "r", end="")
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
                say("!", end="")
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
            say("." if estimated.attempts == 1 else "r", end="")
        rounds.append(answers)
    report.summary = score_estimates({r.id: r.points for r in references}, rounds)


async def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("kind", choices=("draft", "critic", "estimate"))
    parser.add_argument("--provider", required=True, choices=PROVIDERS)
    parser.add_argument("--repeat", type=int, default=1, help="estimate: rounds over the 5 stories")
    parser.add_argument("--limit", type=int, help="draft, critic: the first n cases")
    parser.add_argument("--embedder", choices=("model", "fake"), default="model", help="estimate: see above")
    parser.add_argument("--no-critic", action="store_true", help="draft: no first critique (one call less)")
    args = parser.parse_args(argv)
    if args.repeat < 1 or (args.limit is not None and args.limit < 1):
        parser.error("--repeat and --limit are at least 1")
    provider = cast(ModelProvider, args.provider)

    router = LLMRouter({**os.environ, "LLM_PROVIDER": provider}, masker=file_pseudonymizer(ROOT))
    embedder: Callable[[], Embedder] = get_embedder
    if args.kind == "estimate":
        if args.embedder == "fake":
            embedder = FakeEmbedder  # deterministic: a new instance gives the same vectors
        else:
            try:
                get_embedder().embed(["probe"])  # a server off or a missing cache stops here, before any call
            except EmbeddingError as e:
                say(f"eval stopped: {e}. Run it with --embedder fake. No number was produced.")
                return 1
    health = await check_health(router.configs[provider])
    if health.status != "ok":
        say(f"eval stopped: {provider} is {health.status} ({health.detail}). No number was produced.")
        return 1

    world = load_world()
    model = router.configs[provider].model
    prompts = {
        "draft": stories_drafting.PROMPT,
        "critic": stories_critic.PROMPT,
        "estimate": stories_estimate.PROMPT,
    }
    prompt = prompts[args.kind].ref
    meta: dict[str, Any] = {
        "date": datetime.now(UTC).isoformat(timespec="seconds"),
        "repeat": args.repeat if args.kind == "estimate" else None,
        "limit": args.limit if args.kind != "estimate" else None,
        "embedder": args.embedder if args.kind == "estimate" else None,
        "critic": (not args.no_critic) if args.kind == "draft" else None,  # its prompt: each item's
        "revision": os.environ.get("EVAL_REVISION") or None,
    }
    params = {k: meta[k] for k in ("repeat", "limit", "embedder", "critic") if meta[k] is not None}
    async with recorded(
        f"stories.{args.kind}", provider=provider, model=model, prompts=[prompt], params=params
    ) as rec:
        report = Report(kind=args.kind, provider=provider, model=model, prompt=prompt, meta=meta)
        say(f"{args.kind} · {provider} ({model}) · {prompt}")
        started = time.monotonic()
        if args.kind == "draft":
            drafter = StoryDrafter.from_world(world, file_pseudonymizer(ROOT))
            critic = None if args.no_critic else stories_critic.StoryCritic.from_world(world)
            cases = load_draft_cases(texts=slot_texts())[: args.limit]
            lexicon = Lexicon(read_file_names(ROOT))
            await run_draft(router, drafter, cases, slot_personas(), lexicon, report, critic)
        elif args.kind == "critic":
            await run_critic(router, world, report, args.limit)
        else:
            await run_estimate(router, world, embedder, args.repeat, report)
        body = {"kind": report.kind, "provider": provider, "model": model, "prompt": prompt, **report.meta}
        body |= {
            "wall_s": round(time.monotonic() - started, 1),
            "summary": report.summary,
            "items": report.items,
        }
        rec.keep(body)
    say()
    say(json.dumps(report.summary, ensure_ascii=False, indent=1))
    print(json.dumps(body, ensure_ascii=False, indent=1), flush=True)
    return 0


def say(message: str = "", end: str = "\n") -> None:
    """Progress on stderr: stdout is the run's JSON."""
    print(message, end=end, file=sys.stderr, flush=True)


if __name__ == "__main__":
    sys.exit(run_main(main))
