# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""The whole chain from zero, on the running stack (G1, T9.2): `make e2e STAGE=prepare|run|check|restore`.

  prepare  refuse if unbaked work would be lost, a run is in progress or the local model is not the active
           one; then restore the golden state, keep its snapshot, take our pushed stories out of Plane and
           empty the pipeline tables ("seeded, never analysed")
  run      the chain through the API: ingest, analysis, prioritize, a story drafted and approved into Plane,
           then a second ingest and analysis (nothing new, no model call) and a story refused for a bug.
           ~20 min of model time on the local model; stops at the first failure and keeps the state
  check    read-only: collects what the chain produced, judges it against the labels, writes the result;
           rerunnable without the model, so a check can be fixed without running the chain again
  restore  back to the golden state (`make demo-reset`), forcing only past a run this e2e started

The work inside the stack is `python -m app.e2e` in copilot-api (api/app/e2e); this script sequences it and
keeps its JSON in `evals/runs/e2e/` (the stage files) and `evals/runs/e2e-<time>.json` (each checked run).
Exit 1 when a hard check fails. Never prints a secret value.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import demo_state as demo

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "evals" / "runs" / "e2e"
RUNS = ROOT / "evals" / "runs"
MARK = {True: f"{demo.GREEN}ok  {demo.RESET}", False: f"{demo.RED}FAIL{demo.RESET}", None: "    "}


def inside(command: str, given: dict[str, Any] | None = None) -> Any:
    """`python -m app.e2e <command>` in copilot-api: its JSON answer (its progress goes to stderr)."""
    text = json.dumps(given) if given is not None else None
    out = demo.compose("exec", "-T", "copilot-api", "python", "-m", "app.e2e", command, text=text)
    return json.loads(out)


def save(name: str, body: Any) -> Path:
    WORK.mkdir(parents=True, exist_ok=True)
    path = WORK / f"{name}.json"
    path.write_text(json.dumps(body, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def load(name: str) -> Any:
    path = WORK / f"{name}.json"
    if not path.exists():
        raise demo.Failed(f"{path.relative_to(ROOT)} is missing: run the stage before this one")
    return json.loads(path.read_text(encoding="utf-8"))


def prepare() -> int:
    manifest = demo.load_bake(demo.DEMO_DIR / "golden")
    problems = []
    if clock := demo.clock_problem(manifest.demo_now, demo.env_clock()):
        problems.append(clock)
    if busy := demo.blocking_runs(demo.open_runs()):
        problems.append(f"a graph run is in progress: {'; '.join(busy)}")
    if lost := demo.count_problems(manifest.counts, demo.live_counts()):
        problems.append("the live state is not the bake (a reset would discard it): " + "; ".join(lost))
    problems += inside("guard")["problems"]
    if problems:
        print("e2e prepare refused, nothing was touched:\n  - " + "\n  - ".join(problems))
        return 1
    if code := demo.reset(force=False):
        return code
    golden = inside("snapshot")
    path = save("golden", golden)
    print(f"golden snapshot: {golden['themes']} themes, {golden['requests']} requests → {path}")
    wiped = inside("wipe")
    expected = manifest.counts.get("copilot.story", 0)
    print(f"wiped: pipeline tables emptied; stories taken out of Plane: {wiped['deleted']}")
    if len(wiped["deleted"]) != expected:
        deleted = len(wiped["deleted"])
        print(f"{demo.RED}expected {expected} pushed stories in Plane, deleted {deleted}{demo.RESET}")
        return 1
    print("ready: `make e2e STAGE=run`")
    return 0


def run() -> int:
    load("golden")  # prepare ran
    try:
        record = inside("run")
    except demo.Failed as e:
        print(f"{demo.RED}e2e run stopped{demo.RESET}: {e}")
        print(
            "The state is kept for the fix: `make e2e STAGE=check` reads it, `make e2e STAGE=restore` resets."
        )
        return 1
    print(f"run done: runs {record['run_ids']} → {save('record', record)}")
    print("next: `make e2e STAGE=check`")
    return 0


def check() -> int:
    result = inside("check", {"record": load("record"), "golden": load("golden")})
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    kept = RUNS / f"e2e-{stamp}.json"
    kept.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    verdict = result["verdict"]
    for c in verdict["checks"]:
        mark = MARK[c["ok"]] if c["strength"] != "judgment" or c["ok"] is not False else "INVESTIGATE"
        print(f"  {mark} {c['step']:<10} {c['name']}: {c['detail']}")
    metrics = verdict["metrics"]
    print(
        f"kind accuracy {metrics.get('kind_accuracy')}, planted themes {metrics.get('planted_theme_recall')},"
        f" backlog precision {metrics.get('backlog_precision')} recall {metrics.get('backlog_recall')}"
    )
    print(f"{'PASSED' if verdict['passed'] else 'FAILED'} → {kept.relative_to(ROOT)}")
    return 0 if verdict["passed"] else 1


def restore() -> int:
    record = (WORK / "record.json").exists() and load("record")
    ours = set(record["run_ids"]) if record else set()
    open_runs = demo.open_runs()
    foreign = [r for r in demo.blocking_runs(open_runs) if not any(f"run {i} " in r for i in ours)]
    if foreign:
        print("restore refused: a run this e2e did not start is in progress: " + "; ".join(foreign))
        return 1
    return demo.reset(force=bool(open_runs))


STAGES = {"prepare": prepare, "run": run, "check": check, "restore": restore}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("stage", choices=STAGES)
    stage = parser.parse_args().stage
    try:
        return STAGES[stage]()
    except (demo.Failed, demo.NoBake) as e:
        print(f"{demo.RED}e2e {stage} failed{demo.RESET}: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
