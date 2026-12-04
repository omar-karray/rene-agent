"""`python -m app.e2e <command>`, inside copilot-api: one JSON document on stdout, progress on stderr.

  guard      the local model is active and answers
  snapshot   themes, requests, top 5 and triage, as the screens read them (the golden state, before the wipe)
  wipe       our pushed stories out of Plane, the pipeline tables emptied (seeded, never analysed)
  run        the chain through the API (~20 min of model time), then the idempotency and refusal checks
  check      stdin {"record": …, "golden": …} → {"facts": …, "verdict": …}; read-only, rerunnable

The host script `scripts/e2e.py` (`make e2e STAGE=…`) sequences them and keeps the JSON in `evals/runs/`.
"""

from __future__ import annotations

import asyncio
import json
import sys
from dataclasses import asdict
from typing import Any

from app.e2e import stack
from app.e2e.checks import judge
from app.e2e.facts import RunRecord, Snapshot
from app.e2e.labels import load_labels

COMMANDS = ("guard", "snapshot", "wipe", "run", "check")


async def main(command: str) -> Any:
    settings, sessions, api = stack.clients()
    async with api:
        if command == "guard":
            return await stack.guard(api)
        if command == "snapshot":
            return (await stack.snapshot(api)).model_dump(mode="json")
        if command == "wipe":
            return await stack.wipe(settings, sessions)
        if command == "run":
            return (await stack.drive(api, settings, sessions)).model_dump(mode="json")
        given = json.load(sys.stdin)
        record = RunRecord.model_validate(given["record"])
        golden = Snapshot.model_validate(given["golden"]) if given.get("golden") else None
        facts = await stack.collect(api, settings, sessions, record, golden)
        verdict = judge(facts, load_labels(settings.repo_dir / "seed"))
        return {
            "facts": facts.model_dump(mode="json"),
            "verdict": {
                "passed": verdict.passed,
                "checks": [asdict(c) for c in verdict.checks],
                "metrics": verdict.metrics,
            },
        }


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in COMMANDS:
        sys.exit(f"usage: python -m app.e2e {{{'|'.join(COMMANDS)}}}")
    print(json.dumps(asyncio.run(main(sys.argv[1])), ensure_ascii=False, default=str))
