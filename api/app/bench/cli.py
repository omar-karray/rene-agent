"""The bench from the command line (TC.32, ADR-094, ADR-120): `make eval-assistant` and `make bench-resolve`.

    make bench-resolve [SOURCE=golden|golden:ranking|questions|focus|writes]
    make eval-assistant SET=golden|golden:<area>|questions|focus|writes|qs-… [MODELS=local,mistral[:model]] \
        [LIMIT=5] [REPEAT=3] [MODE=auto|alone|conversation] [WRITES=1] [STRICT=1]
    make eval-assistant SESSION=<id> [ONLY=not_pass|"q01 q05 q07-q09"] [WRITES=1] [STRICT=1]

Both run in copilot-api and talk to the API there (`BENCH_API_URL`, default the container's own uvicorn), so
there is one bench: a run launched here is a session of the console, live on its screen while it runs, scored
by the same code, compared with the sessions launched from the console.

- **`resolve`** posts `/console/question-sets/resolve`: each lead source resolved on today's state, written as
  its next version, refused while a pipeline run changes the state. It prints what was written, dropped and
  short, or « unchanged (vN) » for a source whose latest version already holds the same.
- **`run`** picks the sets (a lead source: the latest version of each of its sets; `qs-…`: that set), then
  creates the sessions (`POST /console/bench/sessions`): a session is one model, so each of `MODELS` gets
  its own on each set (`REPEAT` passes each). `MODE=auto` asks in conversation when the set has follow-ups or
  is a recording, alone otherwise. It waits for the sessions, reads each one's score and JSON export, prints
  the score and the target's gates on stderr and the bundle on stdout (the Makefile keeps it as
  `evals/runs/assistant-<time>.json`). Ctrl-C stops the sessions it made. `STRICT=1` exits 1 when a gate isn't
  met; without it, gates are reported and the run succeeds.
- **`run --session <id>`** asks again in a session (`POST /console/bench/sessions/{id}/relaunch`), on
  its own model: `ONLY` a selection the API resolves as the console's « Select » menu does (`selection.py`: a
  preset, `fail`, `not_pass`, or questions, `q01 q05 q07-q09`; `all` by default).

Every model call is the bench's: this module only reads, launches and waits.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, TextIO

import httpx

from app.core.llm import PROVIDERS
from app.db.models import BenchMode

API_URL = "http://127.0.0.1:8000"  # copilot-api's own uvicorn, from inside the container
SETS = "/console/question-sets"
BENCH = "/console/bench"
POLL_SECONDS = 5.0
LEAD_PREFIX = "qs-"


class BenchCliError(RuntimeError):
    """A run that cannot start or a call the API refused, said plainly (printed as is, exit 2)."""


@dataclass(frozen=True)
class Model:
    """A session's model: a provider and, optionally, one of its models (None: the provider's default)."""

    provider: str
    model: str | None = None


@dataclass(frozen=True)
class Launch:
    """One launch: a set, a model, the mode."""

    set_id: str
    model: Model
    mode: BenchMode


def parse_models(spec: str) -> list[Model]:
    """`local,mistral:mistral-small-latest` → the models, in order: a session each."""
    out = []
    for part in (p.strip() for p in spec.split(",")):
        if not part:
            continue
        provider, _, model = part.partition(":")
        if provider not in PROVIDERS:
            raise BenchCliError(f"unknown provider {provider!r}: {', '.join(PROVIDERS)}")
        out.append(Model(provider, model or None))
    if not out:
        raise BenchCliError("name at least one model: MODELS=local or MODELS=local,mistral")
    return out


def mode_of(qs: dict[str, Any], wanted: str) -> BenchMode:
    """`auto`: in conversation when a question follows another or the set is a recording, alone otherwise."""
    if wanted != "auto":
        return BenchMode(wanted)
    threaded = qs.get("from_thread") is not None or any(q.get("follows") for q in qs["questions"])
    return BenchMode.CONVERSATION if threaded else BenchMode.ALONE


def _ok(response: httpx.Response) -> Any:
    if response.is_success:
        return response.json() if response.content else None
    try:
        detail = response.json().get("detail", response.text)
    except ValueError:
        detail = response.text
    raise BenchCliError(
        f"{response.request.method} {response.request.url.path}: {response.status_code} {detail}"
    )


def latest_sets(client: httpx.Client, wanted: str) -> list[str]:
    """The sets a name means: `qs-…` itself; a lead source's key or kind, the latest version of each of its
    sets (none yet: resolve first)."""
    if wanted.startswith(LEAD_PREFIX):
        return [wanted]
    found = [s for s in _ok(client.get(f"{SETS}/sources")) if wanted in (s["key"], s["kind"])]
    if not found:
        raise BenchCliError(
            f"no source {wanted!r}: a source's key or kind ({SETS}/sources lists them) or qs-…"
        )
    missing = [s["key"] for s in found if not s["versions"]]
    if missing:
        raise BenchCliError(f"{', '.join(missing)} never resolved: run make bench-resolve first")
    return [s["versions"][-1]["set"] for s in found]


def launches(client: httpx.Client, set_ids: list[str], models: list[Model], mode: str) -> list[Launch]:
    out = []
    for set_id in set_ids:
        qs = _ok(client.get(f"{SETS}/sets/{set_id}"))
        out += [Launch(set_id, m, mode_of(qs, mode)) for m in models]
    return out


def launch(client: httpx.Client, plan: Launch, args: argparse.Namespace) -> dict[str, Any]:
    body = {
        "set_id": plan.set_id,
        "provider": plan.model.provider,
        "model": plan.model.model,
        "mode": plan.mode.value,
        "limit": args.limit,
        "repeat": args.repeat,
        "writes": args.writes,
        "description": f"make eval-assistant · {datetime.now(UTC):%Y-%m-%d %H:%M}",
    }
    return dict(_ok(client.post(f"{BENCH}/sessions", json=body)))


def wait(
    client: httpx.Client,
    session_ids: Sequence[int],
    poll: float = POLL_SECONDS,
    sleep: Callable[[float], None] = time.sleep,
    err: TextIO = sys.stderr,
) -> None:
    """Until nothing of the sessions is queued or running; a line on stderr when the count changes."""
    last = None
    while True:
        left = 0
        for sid in session_ids:
            progress = _ok(client.get(f"{BENCH}/sessions/{sid}"))["progress"]
            left += progress["queued"] + progress["running"]
        if left != last:
            print(f"  {left} turn(s) queued or running", file=err)
            last = left
        if not left:
            return
        sleep(poll)


def stop(client: httpx.Client, session_ids: Sequence[int]) -> None:
    for sid in session_ids:
        client.post(f"{BENCH}/sessions/{sid}/stop")


def _gates(score: dict[str, Any]) -> list[dict[str, Any]]:
    """The target's gates in a session's score (René's summary names them), none when it has none."""
    return list((score.get("target") or {}).get("gates") or [])


def score_lines(score: dict[str, Any]) -> list[str]:
    """A session's score as the console shows it: code's totals, the PO's grades, then the gates."""
    t, g = score["totals"], score["grades"]
    lines = [
        f"  {t['passed']} passed, {t['partial']} partial, {t['failed']} failed,"
        f" {t['unchecked']} for the PO, {t['unscored']} unscored; graded {g['graded']} of {g['answered']}"
    ]
    for gate in _gates(score):
        mark = {True: "ok ", False: "NOT", None: " - "}[gate["ok"]]
        lines.append(f"    [{mark}] {gate['name']}: {gate['value']} ({gate['threshold']})")
    return lines


def gates_met(scores: list[dict[str, Any]]) -> bool:
    return all(gate["ok"] is not False for s in scores for gate in _gates(s))


def relaunch(client: httpx.Client, args: argparse.Namespace, err: TextIO) -> dict[str, Any]:
    """Asks the selection again in the session given (`--session`), on its own model."""
    if args.limit is not None or args.repeat != 1 or args.models:
        raise BenchCliError("a session runs on its own model: with SESSION, select with ONLY only")
    made = dict(
        _ok(
            client.post(
                f"{BENCH}/sessions/{args.session}/relaunch", json={"only": args.only, "writes": args.writes}
            )
        )
    )
    session = made["session"]
    followed = f", after {len(made['followed'])} it follows" if made["followed"] else ""
    asked = " ".join(made["questions"])
    print(f"{session['set_id']} · {session['name']}: {made['queued']} turn(s) ({asked}{followed})", file=err)
    for s in made["skipped"]:
        print(f"    skipped {s['question']}: {s['why']}", file=err)
    return {
        "set_id": session["set_id"],
        "mode": session["mode"],
        "skipped": made["skipped"],
        "ids": [args.session],
    }


def run(client: httpx.Client, args: argparse.Namespace, out: TextIO, err: TextIO) -> int:
    started = datetime.now(UTC)
    bundle: list[dict[str, Any]] = []
    launched: list[int] = []
    if args.session is None and args.set is None:
        raise BenchCliError("name a set (SET=golden, questions, qs-…) or a session (SESSION=<id>)")
    try:
        if args.session is not None:
            bundle.append(relaunch(client, args, err))
            launched = [args.session]
        else:
            for plan in launches(
                client, latest_sets(client, args.set), parse_models(args.models or "local"), args.mode
            ):
                made = launch(client, plan, args)
                ids = [s["id"] for s in made["sessions"]]
                launched += ids
                names = ", ".join(s["name"] for s in made["sessions"])
                skipped = f", skipped (they write): {', '.join(made['skipped'])}" if made["skipped"] else ""
                print(
                    f"{plan.set_id}: {made['queued']} turn(s) in {names}, {plan.mode.value}{skipped}",
                    file=err,
                )
                bundle.append(
                    {"set_id": plan.set_id, "mode": plan.mode.value, "skipped": made["skipped"], "ids": ids}
                )
        wait(client, launched, args.poll, err=err)
    except KeyboardInterrupt:
        stop(client, launched)
        print(f"stopped: session(s) {launched}", file=err)
        return 130
    scores = []
    for entry in bundle:
        entry["sessions"] = []
        for sid in entry.pop("ids"):
            score = _ok(client.get(f"{BENCH}/sessions/{sid}/score"))
            export = _ok(client.get(f"{BENCH}/sessions/{sid}/export", params={"format": "json"}))
            print(f"{entry['set_id']} · session {sid}", file=err)
            for line in score_lines(score):
                print(line, file=err)
            scores.append(score)
            entry["sessions"].append({"id": sid, "score": score, "export": export})
    doc = {
        "kind": "assistant-bench",
        "started_at": started.isoformat(),
        "finished_at": datetime.now(UTC).isoformat(),
        "set": args.set,
        "session": args.session,
        "only": args.only if args.session is not None else None,
        "models": args.models,
        "launches": bundle,
    }
    json.dump(doc, out, ensure_ascii=False, indent=2)
    out.write("\n")
    met = gates_met(scores)
    print("gates: all met" if met else "gates: NOT all met", file=err)
    return 1 if args.strict and not met else 0


def resolve(client: httpx.Client, source: str | None, err: TextIO) -> int:
    written = _ok(client.post(f"{SETS}/resolve", json={"source": source}))
    for r in written:
        s = r["set"]
        if r["unchanged"]:
            print(f"{r['source']} unchanged (v{r['version']}): {s['set']}, nothing written", file=err)
            continue
        was = f", supersedes {r['supersedes']}" if r["supersedes"] else ""
        print(f"{r['source']} v{r['version']}: {s['set']}, {s['questions']} question(s){was}", file=err)
        for d in r["dropped"]:
            print(f"    dropped {d['angle']}: {d['reason']}", file=err)
        for short in r["shortfall"]:
            print(f"    short in {short['layer']}: {short['asked']} asked, {short['got']} kept", file=err)
    return 0


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m app.bench.cli", description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="command", required=True)
    r = sub.add_parser("run", help="launch a set on the bench, wait, print its score")
    r.add_argument("--set", default=None, help="a source's key or kind (the target's lead sources) or qs-…")
    r.add_argument("--session", type=int, default=None, help="ask again in this session (no new session)")
    r.add_argument(
        "--only", default="all", help="with --session: a preset (not_pass…) or questions (q01 q05)"
    )
    r.add_argument("--models", default=None, help="local,mistral[:model]: a session each (default local)")
    r.add_argument("--limit", type=int, default=None, help="the set's first questions only")
    r.add_argument("--repeat", type=int, default=1, help="passes, a session each")
    r.add_argument("--mode", choices=["auto", *(m.value for m in BenchMode)], default="auto")
    r.add_argument(
        "--writes",
        action="store_true",
        help="ask the questions that write too (its refusal says how to allow it)",
    )
    r.add_argument("--strict", action="store_true", help="exit 1 when a gate is not met")
    r.add_argument("--poll", type=float, default=POLL_SECONDS, help=argparse.SUPPRESS)
    s = sub.add_parser("resolve", help="resolve the lead's sources on today's state")
    s.add_argument("--source", default=None, help="a key (golden:ranking), a kind (golden), or all")
    return p


def main(argv: Sequence[str] | None = None, client: httpx.Client | None = None) -> int:
    args = parser().parse_args(argv)
    http = client or httpx.Client(base_url=os.environ.get("BENCH_API_URL", API_URL), timeout=120.0)
    try:
        if args.command == "resolve":
            return resolve(http, args.source, sys.stderr)
        return run(http, args, sys.stdout, sys.stderr)
    except BenchCliError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    finally:
        if client is None:
            http.close()


if __name__ == "__main__":
    sys.exit(main())
