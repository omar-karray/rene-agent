"""The router's read of the PO's intent (TC.36, ADR-106): `read_intent` on labelled French messages.

    make eval-intent PROVIDER=local [REPEAT=3] [LIMIT=n]
    make eval-intent PROVIDER=mistral
    make eval-phrasing PROVIDER=local [REPEAT=3]

`--phrasing` reads `phrasing.yaml` instead (rev 2, lane L1.3): the PO's typed style, typos and all, each
message labelled with the action René must take; recorded as `assistant.phrasing`. The intent is scored per
labelled action too (`per_action`): a change typed badly must still read as a change before any tool can
follow.

Each case of `cases.yaml` (a message, her message before, her selection, the keys code resolved, the intent
expected and, for a what-if, `simulate_ranking`'s arguments) is read through the **production** read
(`app/assistant/intent.py`: code's rules first, else one structured call on the provider's router, its one
retry included), then routed by the production `route_of` against v2's tools, writes off. The cases code
reads cost no call and are the same on every provider: `model_accuracy` is the model's alone, over the cases
it read.

Scored here, by code (hard rule 1):

- the intent: right or not per case; accuracy overall and per expected kind, the confusions listed;
- the slots: for a what-if, the read's arguments equal the expected ones exactly (as `simulate_ranking` is
  called with them: requests by key, absent levers left out); a what-if labelled `simulation: null` (a
  relative value, which the read never computes) expects a read that supposes nothing;
- what a question is `about` (rev 2 layer 3): the ranking itself, the bugs' triage, or nothing (null, every
  case that names none: a look-alike, and every other kind); right or not per case, its rate per label and
  the misses listed: code reads that list first on its word, so a look-alike read as the ranking costs a
  prefetch the question never needed;
- a change's `action` (rev 2 L6.2, `app/assistant/actions.py`): the read's own, before code checks it
  against the objects named; right or not per case, its rate over the change cases (`action_exact`) and per
  expected action, the misses listed. The expected one comes from the case's label (`expected_action`): an
  action of the router's list is itself, the phrasing set's `create` is `create_request`, any other change
  (a priority, a need placed or corrected, a bug's status) is `unclear`; any other kind, none. Every change
  case carries its label;
- the route: a what-if to the simulation (one labelled `simulation: null` to the agent loop), a docs question
  to the docs search, anything else to the agent loop;
  the fallback rate is the share of cases whose read did not hold (a refused read, a low confidence, a slot
  code refused), whatever their kind;
- the cost: model calls (a retry is a second one), seconds per model read (mean, median, max), tokens of the
  answering attempts; the cases code read with no call;
- `--repeat n`: stability, the cases read the same (kind, slots, `about` and action) on every round.

On `mistral` the cloud client pseudonymises PII with the seed files as its lexicon (TT.1, ADR-058); the cases
hold no name. Runs in copilot-api, as every step eval (TC.32, ADR-095); recorded in the `eval_run` table, its
JSON printed on stdout (make keeps it under `evals/runs/`), its progress on stderr.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import sys
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import yaml

from app.assistant.actions import INTENT_ACTIONS, UNCLEAR
from app.assistant.graph.binding import UNSURE, bound_tools
from app.assistant.graph.read_intent import screen_of
from app.assistant.graph.state import PageContext
from app.assistant.intent import (
    ABOUT_CALLS,
    INTENT_KINDS,
    PROMPT,
    Asked,
    Reading,
    Route,
    read,
    route_of,
    simulation_args,
    supposes,
)
from app.assistant.refs import ObjectRef, parse_ref
from app.assistant.tools.readers.simulate import SimulateRankingArgs
from app.assistant.tools.sets.v2 import V2
from app.core.llm import LLMRouter, LLMUnavailable, ModelProvider, Tokens, check_health, total_tokens
from app.core.pii_sources import file_pseudonymizer
from app.evalruns.record import recorded, run_main

ROOT = Path(__file__).resolve().parents[2]
CASES = Path(__file__).resolve().with_name("cases.yaml")
PHRASING = CASES.with_name("phrasing.yaml")
PROVIDERS: tuple[ModelProvider, ...] = ("local", "mistral")
EXPECTED_ROUTE: Mapping[str, Route] = {"what_if": "simulation", "docs": "docs"}  # anything else: the agent
KEYS = re.compile(r"\b(?:REQ|TH|FB|US)-\d+\b")
BOUND = tuple(bound_tools(V2, False, None, UNSURE))  # v2's tools, writes off: the product's default
# A label of the phrasing set whose action the router names by another word (`actions.IntentAction`): a bug's
# sheet is drafted in the story skill (ADR-123), so its ask is the router's `draft_story`; a need's five
# corrections are its `correct_need`, a bug's status, severity and kind its `change_bug` (read_intent v10).
LABEL_ACTION: Mapping[str, str] = {
    "create": "create_request",
    "draft_bug_sheet": "draft_story",
    **dict.fromkeys(("edit_need", "split_need", "merge_needs", "add_need", "delete_need"), "correct_need"),
    **dict.fromkeys(("bug_severity", "bug_status", "not_a_bug", "reclassify"), "change_bug"),
}


# ── The cases ───────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Case:
    id: str
    why: str
    message: str
    kind: str
    simulation: dict[str, Any] | None  # as `simulate_ranking` is called: requests by key; None: none expected
    before: str | None
    selection: ObjectRef | None
    designated: tuple[ObjectRef, ...]
    action: str | None = None  # the case's label (what René must do); a change's is required
    about: str | None = None  # a question about the ranking or the bugs' triage; None: neither
    # René logic 1: the cards the PO decided since their last message, as code writes them for the reader
    # (`graph/proposals.decided_cards`: « proposition <n> sur TH-<n> : appliquée »); none: no card decided
    decided: tuple[str, ...] = ()

    @property
    def expected_action(self) -> str | None:
        """The action the router must name (`expected_action`): none but for a change; a label outside the
        router's list is `unclear` (the phrasing set's finer labels: a priority, a need placed)."""
        if self.kind != "change" or self.action is None:
            return None
        named = LABEL_ACTION.get(self.action, self.action)
        return named if named in INTENT_ACTIONS else UNCLEAR

    def asked(self) -> Asked:
        page = None
        if self.selection is not None:
            selection = {"type": self.selection.type, "id": self.selection.id}
            page = PageContext.model_validate({"page": "priorisation", "selection": selection})
        screen, _ = screen_of(page)
        return Asked(self.message, self.before, screen, self.designated, self.decided)

    def allowed(self) -> list[int]:
        """The requests a simulation may change: those designated, and the one selected."""
        refs = [*self.designated, *([self.selection] if self.selection is not None else [])]
        return [int(r.id) for r in refs if r.type == "request"]


def _case(raw: Mapping[str, Any]) -> Case:
    case_id = str(raw["id"])
    kind = str(raw["kind"])
    if kind not in INTENT_KINDS:
        raise ValueError(f"{case_id}: kind {kind!r} is not one of {', '.join(INTENT_KINDS)}")
    if not str(raw.get("why") or "").strip():
        raise ValueError(f"{case_id}: every case says why")
    expected = raw.get("simulation")
    # a what-if states its simulation, null when it supposes no value the tool can take (a relative one)
    if ("simulation" in raw) != (kind == "what_if") or (kind != "what_if" and expected is not None):
        raise ValueError(f"{case_id}: a what-if, and only a what-if, gives its simulation")
    about = raw.get("about")
    if about is not None and (kind != "question" or about not in ABOUT_CALLS):
        raise ValueError(f"{case_id}: about is one of {', '.join(ABOUT_CALLS)}, for a question only")
    if kind == "change" and not raw.get("action"):
        raise ValueError(f"{case_id}: a change says its action")
    message = str(raw["message"])
    named = raw.get("designated")
    keys = KEYS.findall(message) if named is None else [str(k) for k in named]
    selection = raw.get("selection")
    return Case(
        id=case_id,
        why=str(raw["why"]),
        message=message,
        kind=kind,
        # validated as the tool's own arguments: a case the tool would refuse stops here, before any call
        simulation=None
        if expected is None
        else simulation_args(SimulateRankingArgs.model_validate(expected)),
        before=raw.get("before"),
        selection=None if selection is None else parse_ref(str(selection)),
        designated=tuple(dict.fromkeys(parse_ref(k) for k in keys)),
        action=None if raw.get("action") is None else str(raw["action"]),
        about=None if about is None else str(about),
        decided=tuple(str(line) for line in raw.get("decided") or ()),
    )


def load_cases(path: Path = CASES) -> list[Case]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    cases = [_case(c) for c in raw["cases"]]
    if len({c.id for c in cases}) != len(cases):
        raise ValueError("two cases share an id")
    return cases


# ── Scoring, by code ────────────────────────────────────────────────────────────────────────────────


def rate(found: int, total: int) -> float | None:
    return round(found / total, 3) if total else None


def score(case: Case, reading: Reading) -> dict[str, Any]:
    """One case read: the intent, the slots, the route, and what the read cost."""
    route, fallback = route_of(reading, case.allowed(), BOUND)
    read_args = None if reading.simulation is None else simulation_args(reading.simulation)
    kind_ok = reading.kind == case.kind
    # a read that supposes nothing (null, or no change, lens nor horizon) is compared as None
    supposed = read_args if supposes(reading.simulation) else None
    slots_ok = None if case.kind != "what_if" else kind_ok and supposed == case.simulation
    nothing = case.kind == "what_if" and case.simulation is None  # a relative value: the agent loop
    expected_route = "agent" if nothing else EXPECTED_ROUTE.get(case.kind, "agent")
    route_ok = route == expected_route
    about_ok = reading.about == case.about
    action_ok = reading.action == case.expected_action
    return {
        "expected": case.kind,
        "kind": reading.kind,
        "kind_ok": kind_ok,
        "source": reading.source,
        "confidence": reading.confidence,
        "simulation": read_args,
        "expected_simulation": case.simulation,
        "slots_ok": slots_ok,
        "about": reading.about,
        "expected_about": case.about,
        "about_ok": about_ok,
        "read_action": reading.action,
        "expected_action": case.expected_action,
        "action_ok": action_ok,
        "route": route,
        "route_ok": route_ok,
        "fallback": fallback,
        "passed": kind_ok and route_ok and slots_ok is not False and about_ok and action_ok,
        "seconds": reading.seconds,
        "attempts": reading.attempts,
        "refused": reading.refused,
    }


def _signature(item: Mapping[str, Any]) -> str:
    signature = [item.get("kind"), item.get("simulation"), item.get("about"), item.get("read_action")]
    return json.dumps(signature, sort_keys=True)


def stability(items: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The cases read the same, kind, slots, `about` and action, on every round they were answered (one
    round: None)."""
    by_case: dict[str, set[str]] = {}
    rounds = {i["round"] for i in items}
    for item in items:
        if "error" not in item:
            by_case.setdefault(str(item["id"]), set()).add(_signature(item))
    if len(rounds) < 2:
        return {"rate": None, "unstable": []}
    unstable = sorted(case_id for case_id, seen in by_case.items() if len(seen) > 1)
    return {"rate": rate(len(by_case) - len(unstable), len(by_case)), "unstable": unstable}


def summarize(items: Sequence[Mapping[str, Any]], tokens: Sequence[Tokens | None]) -> dict[str, Any]:
    """The set's numbers over the answered items (a failed call is counted apart, never as a miss)."""
    answered = [i for i in items if "error" not in i]
    per_kind = {}
    for kind in INTENT_KINDS:
        mine = [i for i in answered if i["expected"] == kind]
        found = sum(bool(i["kind_ok"]) for i in mine)
        per_kind[kind] = {"found": found, "total": len(mine), "rate": rate(found, len(mine))}
    per_action: dict[str, dict[str, Any]] = {}
    for action in sorted({str(i["action"]) for i in answered if i.get("action") is not None}):
        mine = [i for i in answered if i.get("action") == action]
        found = sum(bool(i["kind_ok"]) for i in mine)
        per_action[action] = {"found": found, "total": len(mine), "rate": rate(found, len(mine))}
    per_about = {}
    for label in (*ABOUT_CALLS, None):
        mine = [i for i in answered if i.get("expected_about") == label]
        found = sum(bool(i.get("about_ok")) for i in mine)
        per_about[label or "none"] = {"found": found, "total": len(mine), "rate": rate(found, len(mine))}
    changes = [i for i in answered if i["expected"] == "change"]
    per_intent_action: dict[str, dict[str, Any]] = {}
    for action in sorted({str(i.get("expected_action")) for i in changes}):
        mine = [i for i in changes if str(i.get("expected_action")) == action]
        found = sum(bool(i.get("action_ok")) for i in mine)
        per_intent_action[action] = {"found": found, "total": len(mine), "rate": rate(found, len(mine))}
    what_ifs = [i for i in answered if i["slots_ok"] is not None]
    by_model = [i for i in answered if i["source"] == "model"]
    seconds = [float(i["seconds"]) for i in by_model if i["seconds"] is not None]
    calls = sum(int(i["attempts"] or 0) for i in by_model)
    summary: dict[str, Any] = {
        "cases": len({i["id"] for i in items}),
        "answered": len(answered),
        "failed": len(items) - len(answered),
        "accuracy": rate(sum(bool(i["kind_ok"]) for i in answered), len(answered)),
        "per_kind": per_kind,
        "confusions": [
            {"id": i["id"], "round": i["round"], "expected": i["expected"], "read": i["kind"]}
            for i in answered
            if not i["kind_ok"]
        ],
        "slots_exact": rate(sum(bool(i["slots_ok"]) for i in what_ifs), len(what_ifs)),
        "slot_misses": sorted({i["id"] for i in what_ifs if not i["slots_ok"]}),
        "about_exact": rate(sum(bool(i.get("about_ok")) for i in answered), len(answered)),
        "per_about": per_about,
        "about_misses": [
            {"id": i["id"], "round": i["round"], "expected": i.get("expected_about"), "read": i.get("about")}
            for i in answered
            if not i.get("about_ok")
        ],
        # a change's action, over the change cases (any other kind names none: its misses are the kind's)
        "action_exact": rate(sum(bool(i.get("action_ok")) for i in changes), len(changes)),
        "per_intent_action": per_intent_action,
        "action_misses": [
            {
                "id": i["id"],
                "round": i["round"],
                "expected": i.get("expected_action"),
                "read": i.get("read_action"),
            }
            for i in answered
            if i.get("action_ok") is False
        ],
        "route_ok_rate": rate(sum(bool(i["route_ok"]) for i in answered), len(answered)),
        "fallback_rate": rate(sum(i["fallback"] is not None for i in answered), len(answered)),
        "fallbacks": [{"id": i["id"], "why": i["fallback"]} for i in answered if i["fallback"] is not None],
        "passed_rate": rate(sum(bool(i["passed"]) for i in answered), len(answered)),
        "read_by_code": rate(sum(i["source"] == "code" for i in answered), len(answered)),
        "model_accuracy": rate(sum(bool(i["kind_ok"]) for i in by_model), len(by_model)),
        "latency": {
            "model_reads": len(seconds),
            "mean_s": round(statistics.fmean(seconds), 2) if seconds else None,
            "median_s": round(statistics.median(seconds), 2) if seconds else None,
            "max_s": round(max(seconds), 2) if seconds else None,
        },
        "stability": stability(items),
        "cost": {
            "calls": calls,
            "retries": sum(int(i["attempts"] or 0) > 1 for i in by_model),
            "refused": sum(i["refused"] is not None for i in by_model),
            "seconds": round(sum(seconds), 1),
            "tokens": total_tokens(tokens),
        },
    }
    if per_action:  # the phrasing set: the intent per action it labels
        summary["per_action"] = per_action
    return summary


# ── Running ─────────────────────────────────────────────────────────────────────────────────────────


def say(message: str = "", end: str = "\n") -> None:
    """Progress on stderr: stdout is the run's JSON."""
    print(message, end=end, file=sys.stderr, flush=True)


def eval_router(provider: ModelProvider) -> LLMRouter:
    """The production router on the API's own environment (copilot-api), the provider forced; the cloud
    client masks PII with the seed files as its lexicon."""
    return LLMRouter({**os.environ, "LLM_PROVIDER": provider}, masker=file_pseudonymizer(ROOT))


async def run_cases(
    router: LLMRouter, cases: Sequence[Case], repeat: int
) -> tuple[list[dict[str, Any]], list[Tokens | None], str | None]:
    """Every case read `repeat` times; a provider lost ends the run there (its reason returned)."""
    items: list[dict[str, Any]] = []
    tokens: list[Tokens | None] = []
    for round_no in range(1, repeat + 1):
        for case in cases:
            head: dict[str, Any] = {"round": round_no, "id": case.id}
            if case.action is not None:
                head["action"] = case.action
            try:
                reading = await read(router, case.asked())
            except LLMUnavailable as e:
                items.append(head | {"expected": case.kind, "error": str(e)[:300]})
                say(f"provider lost: {e}")
                return items, tokens, str(e)[:300]
            if reading.source == "model":
                tokens.append(reading.tokens)
            item = head | score(case, reading)
            items.append(item)
            say("." if item["passed"] else "x", end="")
        say(f" [{round_no}/{repeat}]")
    return items, tokens, None


async def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--provider", required=True, choices=PROVIDERS)
    parser.add_argument("--repeat", type=int, default=1, help="rounds over the set (stability)")
    parser.add_argument("--limit", type=int, help="the first n cases")
    parser.add_argument("--phrasing", action="store_true", help="the phrasing set (phrasing.yaml) instead")
    args = parser.parse_args(argv)
    if args.repeat < 1 or (args.limit is not None and args.limit < 1):
        parser.error("--repeat and --limit are at least 1")
    provider = cast(ModelProvider, args.provider)

    cases = load_cases(PHRASING if args.phrasing else CASES)[
        : args.limit
    ]  # a case the tool would refuse stops here, before any call
    router = eval_router(provider)
    health = await check_health(router.configs[provider])
    if health.status != "ok":
        say(f"eval stopped: {provider} is {health.status} ({health.detail}). No number was produced.")
        return 1

    model = router.configs[provider].model
    params = {"repeat": args.repeat, "limit": args.limit}
    async with recorded(
        "assistant.phrasing" if args.phrasing else "assistant.intent",
        provider=provider,
        model=model,
        prompts=[PROMPT.ref],
        params=params,
    ) as rec:
        name = "phrasing" if args.phrasing else "intent"
        say(f"{name} · {provider} ({model}) · {PROMPT.ref} · {len(cases)} cases x {args.repeat}")
        started = time.monotonic()
        items, tokens, stopped = await run_cases(router, cases, args.repeat)
        summary = summarize(items, tokens)
        if stopped is not None:
            summary["stopped"] = stopped
        body = {
            "kind": "phrasing" if args.phrasing else "intent",
            "provider": provider,
            "model": model,
            "prompt": PROMPT.ref,
            "date": datetime.now(UTC).isoformat(timespec="seconds"),
            "repeat": args.repeat,
            "limit": args.limit,
            "cases": len(cases),
            "revision": os.environ.get("EVAL_REVISION") or None,
            "wall_s": round(time.monotonic() - started, 1),
            "summary": summary,
            "items": items,
        }
        rec.keep(body)
    say(json.dumps(summary, ensure_ascii=False, indent=1))
    print(json.dumps(body, ensure_ascii=False, indent=1), flush=True)
    return 1 if stopped is not None else 0


if __name__ == "__main__":
    sys.exit(run_main(main))
