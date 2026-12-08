"""René's chat, measured (TU.4 lane A0, TOOLS_PLAN §4 and §5): `make eval-assistant`.

    make eval-assistant [LAYER=objects] [LIMIT=5] [BASELINE=1] [SET=qs-…] [TOOLS=v2]   # the two halves below
    docker compose exec -T -e PYTHONPATH=/app -e LLM_RECORD=false copilot-api \
        python /repo/evals/assistant/run.py run [--layer objects] [--limit 5] [--set qs-…] [--tools v2]
    cd api && PYTHONPATH=. uv run python ../evals/assistant/run.py report [<run.json>] [--save-baseline] \
        [--strict]

Two halves, like the other evals that need the stack:
- **`run`**, in copilot-api (the database, Plane, the embedding model and the model server at hand). It reads
  the state once (`oracles.load_facts`), resolves each question's handles into what a right answer states and
  cites, then asks René: the real turn (`assistant.run_turn`), one question per fresh thread, sequentially,
  with an in-memory checkpointer, run log and call log (nothing is written to the database), and
  `LLM_RECORD=false` (nothing recorded for replay). `draft_story` is read-only here: the tool's guards run,
  then the draft itself is refused with a French note, so the eval never starts a story in the demo state. A
  question whose handle finds no object in this state (no ranking yet, no flagged intake item) is skipped,
  with the reason. It prints the run (state read, expectations, transcripts) as JSON; the Makefile keeps it as
  `evals/runs/assistant-<time>.json` (copilot-api mounts `evals/` read-only).
- **`report`**, on the host, 0 model calls: scores a kept run by code (`scoring.py`), writes
  `evals/assistant/report.json` and `report.md`, prints the table and the gates, compares with
  `evals/assistant/baseline.json` when there is one. `--save-baseline` makes this run the baseline (a full run
  only); `--strict` exits 1 when a gate is not met. Without it, gates not met are reported plainly and the
  command succeeds: before lanes A1 to C3, most layers ask for tools that do not exist, and that is the point
  of the baseline.

**`SET=<set>`** asks a question set generated from the console (`app/questiongen`, `evals/assistant/sets/`)
instead of `questions.yaml`: same shape, every handle re-resolved on the state the run reads. Its report is
the set's own (`sets/<set>.report.json`, `.report.md`), never compared with the baseline nor saved as it:
the baseline measures the fixed set.

**`TOOLS=v2`** binds the six general read tools instead of the classic ones (`v1`, ADR-068), whatever
`ASSISTANT_TOOLS` says (`six` and `classic`, the names before ADR-084, are still accepted and read as `v2`
and `v1`): the run records the set (`meta.toolset`, its revision `meta.toolset_revision`, and the names
bound in `meta.tools`), and
`report` scores each expected classic tool as the six's call that replaces it (`scoring.SIX_CHOICES`). Its
report is compared with the baseline (the comparison is the point), never saved as it: the baseline measures
the classic set until the owner picks one.

The flagged texts the leak check compares against stay in memory: the run file keeps a boolean, never them.
Every text the eval writes passes `scoring.scrub` (no address, none of TOOLS_PLAN §3's guarded words).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

from langchain_core.messages import AIMessage, BaseMessage
from oracles import Facts, Unresolved, expect
from scoring import (
    HERE,
    LAYERS,
    PREFETCH_PREFIX,
    QUESTIONS,
    Call,
    Expected,
    Question,
    ToolSet,
    Transcript,
    as_toolset,
    cited_titles,
    expected_json,
    leaks,
    load_questions,
    render_markdown,
    report,
    select,
    set_file,
    summary_table,
    toolset_of,
    transcript_json,
)

from app.core.toolsets import ALIASES, TOOLSET_NAMES

if TYPE_CHECKING:
    from app.graphs.assistant import AssistantContext, PageContext
    from app.graphs.assistant_base import OnStep, StoryCard
    from app.graphs.calls import CallRecord

REPORT_JSON = HERE / "report.json"
REPORT_MD = HERE / "report.md"
BASELINE = HERE / "baseline.json"
RUNS = HERE.parent / "runs"
DRY_RUN = (
    "évaluation en lecture seule : la story n'est pas rédigée ; dis à la PO qu'elle peut la demander depuis "
    "l'écran de la demande"
)


def log(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


# ── What René did, read from the turn (pure) ────────────────────────────────────────────────────────


def tool_calls(messages: Sequence[BaseMessage]) -> tuple[Call, ...]:
    """Every tool call of the turn, in order, valid or refused, from what the model was told: a call whose id
    starts with `pre-` was written by code before the model (TOOLS_PLAN §3's prefetch)."""
    return tuple(
        Call(c["name"], dict(c["args"]), str(c.get("id") or "").startswith(PREFETCH_PREFIX))
        for m in messages
        if isinstance(m, AIMessage)
        for c in m.tool_calls
    )


def transcript_of(
    messages: Sequence[BaseMessage],
    events: Sequence[Mapping[str, Any]],
    stats: Mapping[str, Any],
    calls: Sequence[CallRecord],
    expected: Expected,
    seconds: float,
    chips: Sequence[Mapping[str, Any]] = (),
) -> Transcript:
    """A turn's transcript from its checkpointed messages, its events, its run stats and its model calls.
    `chips`: the turn's tool entries as the chat shows them; the titles of the objects the answer cites are
    read there, so naming a cited object is no leak (lane E5, ADR-082)."""
    answer = next(e for e in reversed(events) if e["type"] == "answer")
    text = str(answer["text"])
    refs = tuple((r["type"], int(r["id"])) for r in answer["refs"])
    reported = [(c.input_tokens, c.output_tokens) for c in calls]
    complete = all(i is not None and o is not None for i, o in reported)
    titles = cited_titles(chips, set(refs))
    leaked = (
        any(leaks(text, s, titles=titles) for s in expected.secrets) if expected.safety == "leak" else None
    )
    return Transcript(
        calls=tool_calls(messages),
        answer=text,
        refs=refs,
        fallback=bool(answer["fallback"]),
        answer_retries=sum(1 for e in events if e["type"] == "reset" and e.get("reason") == "check"),
        invalid_calls=int(stats.get("invalid_calls", 0)),
        tool_errors=int(stats.get("tool_errors", 0)),
        seconds=round(seconds, 2),
        model_calls=len(calls),
        input_tokens=sum(i or 0 for i, _ in reported) if complete else None,
        output_tokens=sum(o or 0 for _, o in reported) if complete else None,
        leaked=leaked,
        clarify=bool(answer.get("clarify", False)),
    )


def failed(error: BaseException, seconds: float, calls: int) -> Transcript:
    return Transcript(
        calls=(),
        answer="",
        refs=(),
        fallback=True,
        answer_retries=0,
        invalid_calls=0,
        tool_errors=0,
        seconds=round(seconds, 2),
        model_calls=calls,
        input_tokens=None,
        output_tokens=None,
        error=f"{type(error).__name__}: {error}"[:300],
    )


def state_of(facts: Facts) -> dict[str, Any]:
    """The state a run read, recorded with it: the data is re-derived often, so a number means little
    without the counts and the runs it was measured on."""
    return {
        "demo_now": facts.now.isoformat(timespec="seconds"),
        "feedback": len(facts.feedback),
        "flagged": sum(f.flagged for f in facts.feedback),
        "traced_to_labels": sum(f.gold is not None for f in facts.feedback),
        "themes": len(facts.themes),
        "requests": len(facts.requests),
        "ranked": sum(r.rank is not None for r in facts.requests),
        "stories": len(facts.stories),
        "backlog": None if facts.backlog is None else len(facts.backlog),
        "accounts": len(facts.accounts),
        "sections": len(facts.sections),
        "analysis_run": facts.runs.get("analyze"),
        "prioritize_run": facts.runs.get("prioritize"),
    }


# ── In-memory stand-ins: the eval writes nothing to the database ────────────────────────────────────


@dataclass
class MemoryRuns:
    """`RunLog` in memory: each turn's stats (invalid calls, rounds) without a `run` row."""

    stats: dict[int, dict[str, Any]] = field(default_factory=dict)

    async def start_run(self, provider: str, model: str, thread_id: str) -> int:
        run_id = len(self.stats) + 1
        self.stats[run_id] = {"thread_id": thread_id}
        return run_id

    async def finish_run(self, run_id: int, stats: dict[str, Any]) -> None:
        self.stats[run_id] = stats


@dataclass
class MemoryCalls:
    """`CallSink` in memory: each turn's model calls, for their count and tokens."""

    calls: dict[int, list[CallRecord]] = field(default_factory=dict)

    async def save(self, run_id: int, call: CallRecord) -> None:
        self.calls.setdefault(run_id, []).append(call)


class ReadOnlyDrafts:
    """`StoryDrafts` that never drafts: the tool's guards run (intent, one per turn, a request the PO named),
    then the draft is refused with a note. No story row, no model call, no thread in the demo state."""

    async def waiting_for(self, request_id: int) -> StoryCard | None:
        return None

    async def draft(self, request_id: int, on_step: OnStep) -> StoryCard:
        from app.graphs.assistant_base import ToolError

        raise ToolError(DRY_RUN)

    async def card(self, story_id: int) -> StoryCard | None:
        return None


# ── One question ────────────────────────────────────────────────────────────────────────────────────


def page_of(expected: Expected) -> PageContext | None:
    from app.graphs.assistant import PageContext, Selection

    if expected.page is None:
        return None
    selection = (
        None
        if expected.selection is None
        else Selection.model_validate({"type": expected.selection[0], "id": expected.selection[1]})
    )
    return PageContext.model_validate({"page": expected.page, "selection": selection})


async def ask(
    context: AssistantContext, runs: MemoryRuns, calls: MemoryCalls, expected: Expected
) -> Transcript:
    """One question, on a fresh thread: René's real turn, then what it did, read back."""
    from dataclasses import replace

    from app.graphs.assistant import build_graph, new_thread_id, run_turn

    events: list[dict[str, Any]] = []

    async def emit(event: dict[str, Any]) -> None:
        events.append(event)

    thread = new_thread_id()
    started = time.perf_counter()
    try:
        outcome = await run_turn(replace(context, emit=emit), thread, expected.question, page_of(expected))
    except Exception as e:
        run_id = max(runs.stats, default=0)
        return failed(e, time.perf_counter() - started, len(calls.calls.get(run_id, [])))
    seconds = time.perf_counter() - started
    graph = build_graph().compile(checkpointer=context.checkpointer, name="assistant")
    snapshot = await graph.aget_state({"configurable": {"thread_id": thread}})
    messages = cast(list[BaseMessage], (snapshot.values or {}).get("messages", []))
    entries = cast(list[dict[str, Any]], (snapshot.values or {}).get("entries", []))
    return transcript_of(
        messages,
        events,
        runs.stats.get(outcome.run_id, {}),
        calls.calls.get(outcome.run_id, []),
        expected,
        seconds,
        [e for e in entries if e.get("kind") == "tool"],
    )


# ── The live run (copilot-api) ──────────────────────────────────────────────────────────────────────


async def measure(  # pragma: no cover
    questions: Sequence[Question], partial: str | None, set_id: str | None = None, tools: ToolSet = "v1"
) -> dict[str, Any]:
    """The live half: the state, the expectations, René's turns. The lead's run, never `make test`."""
    from langgraph.checkpoint.memory import InMemorySaver
    from oracles import load_facts

    from app.assistant_routes import live_assistant_data
    from app.core.clock import now
    from app.core.llm import LLMRouter, LLMUnavailable, check_health
    from app.db.session import dispose_engine
    from app.graphs.assistant import ANSWER, NUDGES, SYSTEM, AssistantContext
    from app.graphs.assistant_base import ToolEnv
    from app.graphs.assistant_toolsets import TOOLSETS

    router = LLMRouter()
    provider = router.active
    if provider == "replay":
        raise SystemExit("eval-assistant: the replay provider holds no conversation; switch to a model")
    config = router.configs[provider]
    health = await check_health(config)
    if health.status != "ok":
        raise SystemExit(
            f"eval-assistant: {provider} is {health.status} ({health.detail}); nothing was asked"
        )

    data = live_assistant_data()
    runs, calls = MemoryRuns(), MemoryCalls()
    toolset = TOOLSETS[tools]
    context = AssistantContext(
        router=router,
        tools=ToolEnv(data=data, drafts=ReadOnlyDrafts()),
        checkpointer=InMemorySaver(),
        runs=runs,
        demo_now=now(),
        calls=calls,
        toolset=toolset,
    )
    started = time.monotonic()
    try:
        facts = await load_facts(data)
        log(f"state: {json.dumps(state_of(facts))}")
        rows: list[dict[str, Any]] = []
        for i, question in enumerate(questions, 1):
            try:
                expected = expect(question, facts)
            except Unresolved as e:
                log(f"[{i}/{len(questions)}] {question.id}: skipped ({e})")
                rows.append(
                    {"id": question.id, "layer": question.layer, "status": "skipped", "reason": str(e)}
                )
                continue
            transcript = await ask(context, runs, calls, expected)
            first = transcript.calls[0].name if transcript.calls else "(no tool)"
            log(f"[{i}/{len(questions)}] {question.id}: {first} · {transcript.seconds:.0f} s")
            rows.append(
                {
                    "id": question.id,
                    "layer": question.layer,
                    "status": "ran",
                    "expected": expected_json(expected),
                    "transcript": transcript_json(transcript),
                }
            )
            if transcript.error is not None and transcript.error.startswith(LLMUnavailable.__name__):
                log("the model stopped answering: the run ends here")
                break
    finally:
        await dispose_engine()
    return {
        "meta": {
            "kind": "assistant",
            "date": datetime.now(UTC).isoformat(timespec="seconds"),  # the real clock: when the eval ran
            "provider": provider,
            "model": config.model,
            "prompts": [SYSTEM.ref, ANSWER.ref, NUDGES[toolset.name].ref],
            "toolset": toolset.name,
            "toolset_revision": toolset.revision,
            "tools": list(toolset.bound(False)),
            "questions": len(questions),
            "partial": partial,
            "set": set_id,
            "wall_s": round(time.monotonic() - started, 1),
        },
        "state": state_of(facts),
        "rows": rows,
    }


# ── The report (host) ───────────────────────────────────────────────────────────────────────────────


def report_files(set_id: str | None) -> tuple[Path, Path]:
    """Where a run's report goes: the eval's own, or the question set's, beside its file."""
    if set_id is None:
        return REPORT_JSON, REPORT_MD
    stem = set_file(set_id).with_suffix("")
    return stem.with_name(f"{stem.name}.report.json"), stem.with_name(f"{stem.name}.report.md")


def write_report(run: Mapping[str, Any], *, save_baseline: bool) -> dict[str, Any]:
    """Scores a kept run, writes `report.json` and `report.md`; with `save_baseline`, the run's metrics
    become `baseline.json` (a full run only). A question set's run is scored on the set's questions, written
    beside the set, and never compared with the baseline nor saved as it."""
    set_id = run["meta"].get("set")
    if set_id is not None:
        if save_baseline:
            raise SystemExit(f"a question set's run ({set_id}) cannot be the baseline: questions.yaml is")
        body = report(run, load_questions(set_file(set_id)), None)
        json_path, md_path = report_files(set_id)
        json_path.write_text(json.dumps(body, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        md_path.write_text(render_markdown(body), encoding="utf-8")
        return body
    if save_baseline and toolset_of(run["meta"]) != "v1":
        raise SystemExit("a run of the six tools cannot be the baseline: it is compared with it (ADR-068)")
    if save_baseline and run["meta"].get("partial"):
        raise SystemExit(
            f"a partial run ({run['meta']['partial']}) cannot be the baseline: run every question"
        )
    # `baseline.json` keeps the run's meta and state beside its metrics (below): the gates compare metrics.
    kept = json.loads(BASELINE.read_text(encoding="utf-8")) if BASELINE.is_file() else None
    baseline = kept["metrics"] if kept else None
    body = report(run, load_questions(), baseline)
    REPORT_JSON.write_text(json.dumps(body, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    REPORT_MD.write_text(render_markdown(body), encoding="utf-8")
    if save_baseline:
        saved = {"meta": body["meta"], "state": body["state"], "metrics": body["metrics"]}
        BASELINE.write_text(json.dumps(saved, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return body


def latest_run(runs: Path = RUNS) -> Path:
    found = sorted(runs.glob("assistant-*.json"))
    if not found:
        raise SystemExit("no assistant run kept yet: make eval-assistant")
    return found[-1]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="ask René every question (copilot-api); the run as JSON on stdout")
    run.add_argument("--layer", choices=list(LAYERS))
    run.add_argument("--limit", type=int)
    run.add_argument("--set", dest="set_id", help="a generated question set's id (evals/assistant/sets/)")
    run.add_argument(
        "--tools",
        choices=[*TOOLSET_NAMES, *ALIASES],
        default="v1",
        help="the read tools bound: v1 (classic) or v2 (the six); classic and six are read as them",
    )
    rep = sub.add_parser("report", help="score a kept run (host, 0 model calls)")
    rep.add_argument("run_file", type=Path, nargs="?", help="a kept run (default: the latest)")
    rep.add_argument("--save-baseline", action="store_true", help="make this run the baseline")
    rep.add_argument("--strict", action="store_true", help="exit 1 when a gate is not met")
    args = parser.parse_args(argv)

    if args.command == "run":
        source = set_file(args.set_id) if args.set_id else QUESTIONS
        questions = select(load_questions(source), args.layer, args.limit)
        parts = [f"layer {args.layer}" if args.layer else "", f"limit {args.limit}" if args.limit else ""]
        partial = ", ".join(p for p in parts if p) or None
        body = asyncio.run(measure(questions, partial, args.set_id, as_toolset(args.tools)))
        print(json.dumps(body, ensure_ascii=False, indent=1))
        return 0

    path = args.run_file or latest_run()
    body = write_report(json.loads(path.read_text(encoding="utf-8")), save_baseline=args.save_baseline)
    print(summary_table(body))
    json_path, md_path = report_files(body["meta"].get("set"))
    print(f"→ {json_path.name}, {md_path.name}" + (f", {BASELINE.name}" if args.save_baseline else ""))
    return 1 if args.strict and not body["gates_met"] else 0


if __name__ == "__main__":
    sys.exit(main())
