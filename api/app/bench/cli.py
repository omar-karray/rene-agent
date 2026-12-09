"""The bench from the command line (TC.32, ADR-094): `make eval-assistant` and `make bench-resolve`.

    make bench-resolve [SOURCE=golden|golden:ranking|questions|focus|writes]
    make eval-assistant SET=golden|golden:<area>|questions|focus|writes|qs-… [MODELS=local,mistral] \
        [LIMIT=5] [REPEAT=3] [MODE=auto|alone|conversation] [TOOLS=v2] [WRITES=1] [STRICT=1]
    make eval-assistant SESSION=<id> [ONLY=not_pass|"q01:a q05:b q07-q09"] [CHAT=a|b] [MODELS=…] [MODE=…] \
        [WRITES=1] [STRICT=1]

Both run in copilot-api and talk to the API there (`BENCH_API_URL`, default the container's own uvicorn), so
there is one bench: a run launched here is a session of the workbench, live on its screen while it runs,
scored by the same code (`score.py`), compared with the sessions launched from the console. The old runner
(`evals/assistant/run.py`) asked René outside the bench, with its own scorer: two scores for one chat, which
never agreed. It is gone; its checks live in `score.py`.

- **`resolve`** posts `/console/question-sets/resolve`: each lead source resolved on today's state, written as
  its next version (`resolve.py`), refused while a pipeline run changes the state (the API knows its runs; a
  separate process would not). It prints what was written, dropped and short, or « unchanged (vN) » for a
  source whose latest version already holds the same.
- **`run`** picks the set (a lead source: the latest version of each of its sets; `qs-…`: that set), then
  launches it (`POST /console/bench/launch`): `MODELS` are the chats, René A then René B (one or two); on a
  thread set René A is the recording, so each model replays it alone in René B. `MODE=auto` asks in
  conversation when the set has follow-ups or is a recording, alone otherwise. It waits for the sessions,
  reads each one's score and JSON export, prints the score and the owner's gates on stderr and the bundle on
  stdout (the Makefile keeps it as `evals/runs/assistant-<time>.json`). Ctrl-C stops the sessions it
  launched. `STRICT=1` exits 1 when a gate is not met; without it, gates are reported and the run succeeds.
- **`run --session <id>`** asks again in an existing session (TC.34 part 3,
  `POST /console/bench/sessions/{id}/relaunch`): `ONLY` a selection the API resolves as the bench's
  « Select » menu and field do (`selection.py`: a preset, `fail`, `not_pass:a`, or cells, `q01:a q05 q07-q09`;
  `all` by default), `CHAT` one chat; each chat on the model of its latest answers in that session unless
  `MODELS` names them (René A then René B, or the one `CHAT` names). Then it waits and scores that session as
  a run does; the session's screen shows the turns live.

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

from app.bench.model import ModelChoice
from app.core.llm import PROVIDERS
from app.db.models import BenchMode, BenchSlot

API_URL = "http://127.0.0.1:8000"  # copilot-api's own uvicorn, from inside the container
SETS = "/console/question-sets"
BENCH = "/console/bench"
POLL_SECONDS = 5.0
LEAD_PREFIX = "qs-"


class BenchCliError(RuntimeError):
    """A run that cannot start or a call the API refused, said plainly (printed as is, exit 2)."""


@dataclass(frozen=True)
class Launch:
    """One launch: a set, its chats and their models, the mode."""

    set_id: str
    chats: dict[BenchSlot, ModelChoice]
    mode: BenchMode


def parse_models(spec: str, tools: str | None = None) -> list[ModelChoice]:
    """`local,mistral:mistral-small-latest` → the chats' models, in order; `tools` for each of them."""
    out = []
    for part in (p.strip() for p in spec.split(",")):
        if not part:
            continue
        provider, _, model = part.partition(":")
        if provider not in PROVIDERS:
            raise BenchCliError(f"unknown provider {provider!r}: {', '.join(PROVIDERS)}")
        out.append(ModelChoice.model_validate({"provider": provider, "model": model or None, "tools": tools}))
    if not out:
        raise BenchCliError("name at least one model: MODELS=local or MODELS=local,mistral")
    return out


def chats_of(models: list[ModelChoice], recording: bool) -> list[dict[BenchSlot, ModelChoice]]:
    """The launches the models make: one with René A then René B; on a thread set, René A is the recording,
    so each model replays it alone in René B, a launch each."""
    if recording:
        return [{BenchSlot.B: m} for m in models]
    if len(models) > 2:
        raise BenchCliError("the bench has two chats: name one or two models")
    return [dict(zip((BenchSlot.A, BenchSlot.B), models, strict=False))]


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
        raise BenchCliError(f"no source {wanted!r}: golden, golden:<area>, questions, focus, writes or qs-…")
    missing = [s["key"] for s in found if not s["versions"]]
    if missing:
        raise BenchCliError(f"{', '.join(missing)} never resolved: run make bench-resolve first")
    return [s["versions"][-1]["set"] for s in found]


def launches(client: httpx.Client, set_ids: list[str], models: list[ModelChoice], mode: str) -> list[Launch]:
    out = []
    for set_id in set_ids:
        qs = _ok(client.get(f"{SETS}/sets/{set_id}"))
        for chats in chats_of(models, qs.get("from_thread") is not None):
            out.append(Launch(set_id, chats, mode_of(qs, mode)))
    return out


def launch(client: httpx.Client, plan: Launch, args: argparse.Namespace) -> dict[str, Any]:
    body = {
        "set_id": plan.set_id,
        "chats": {slot.value: m.model_dump(exclude_none=True) for slot, m in plan.chats.items()},
        "mode": plan.mode.value,
        "limit": args.limit,
        "repeat": args.repeat,
        "writes": args.writes,
        "label": f"make eval-assistant · {datetime.now(UTC):%Y-%m-%d %H:%M}",
    }
    return dict(_ok(client.post(f"{BENCH}/launch", json=body)))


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


def score_lines(score: dict[str, Any]) -> list[str]:
    """A session's score as the console shows it: each chat's totals, then its gates."""
    lines = []
    for slot, t in score["totals"].items():
        lines.append(
            f"  René {slot.upper()}: {t['passed']} passed, {t['partial']} partial, {t['failed']} failed,"
            f" {t['unchecked']} for the PO, {t['unscored']} unscored"
        )
        for g in score.get("gates", {}).get(slot, []):
            mark = {True: "ok ", False: "NOT", None: " - "}[g["ok"]]
            lines.append(f"    [{mark}] {g['name']}: {g['value']} ({g['threshold']})")
    return lines


def gates_met(scores: list[dict[str, Any]]) -> bool:
    return all(g["ok"] is not False for s in scores for gs in s.get("gates", {}).values() for g in gs)


def relaunch_chats(
    models: list[ModelChoice] | None, chat: BenchSlot | None, recording: bool
) -> dict[BenchSlot, ModelChoice]:
    """The chats a relaunch names: none (each chat on the model of its latest answers there, the API's
    default), or the models given, René A then René B; with `CHAT`, the one model is that chat's; on a thread
    set, René B's (René A is the recording)."""
    if not models:
        return {}
    slots = [chat] if chat is not None else [BenchSlot.B] if recording else [BenchSlot.A, BenchSlot.B]
    if len(models) > len(slots):
        named = f"René {chat.upper()} only" if chat else "René B only: René A is the recording"
        raise BenchCliError(f"{len(models)} models for {named}: name one")
    return dict(zip(slots, models, strict=False))


def relaunch(client: httpx.Client, args: argparse.Namespace, err: TextIO) -> dict[str, Any]:
    """Asks the selection again in the session given (`--session`): the API resolves it and runs it."""
    if args.limit is not None or args.repeat != 1:
        raise BenchCliError("LIMIT and REPEAT make new sessions: with SESSION, select with ONLY and CHAT")
    detail = _ok(client.get(f"{BENCH}/sessions/{args.session}"))
    set_id = detail["session"]["set_id"]
    qs = _ok(client.get(f"{SETS}/sets/{set_id}"))
    chat = BenchSlot(args.chat) if args.chat else None
    models = parse_models(args.models, args.tools) if args.models else None
    chats = relaunch_chats(models, chat, qs.get("from_thread") is not None)
    body = {
        "only": args.only,
        "chat": args.chat,
        "chats": {slot.value: m.model_dump(exclude_none=True) for slot, m in chats.items()},
        "mode": mode_of(qs, args.mode).value,
        "writes": args.writes,
    }
    made = dict(_ok(client.post(f"{BENCH}/sessions/{args.session}/relaunch", json=body)))
    cells = " ".join(f"{c['question']}:{c['slot']}" for c in made["cells"])
    followed = f", after {len(made['followed'])} it follows" if made["followed"] else ""
    print(
        f"{set_id} · session {args.session}: {made['queued']} turn(s) ({cells}{followed}), {body['mode']}",
        file=err,
    )
    for s in made["skipped"]:
        print(f"    skipped {s['question']}:{s['slot']}: {s['why']}", file=err)
    return {"set_id": set_id, "mode": body["mode"], "skipped": made["skipped"], "ids": [args.session]}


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
            models = parse_models(args.models or "local", args.tools)
            for plan in launches(client, latest_sets(client, args.set), models, args.mode):
                made = launch(client, plan, args)
                ids = [s["id"] for s in made["sessions"]]
                launched += ids
                skipped = f", skipped (they write): {', '.join(made['skipped'])}" if made["skipped"] else ""
                said = f"{made['queued']} turn(s) in session(s) {ids}, {plan.mode.value}{skipped}"
                print(f"{plan.set_id}: {said}", file=err)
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
    r.add_argument("--set", default=None, help="golden, golden:<area>, questions, focus, writes or qs-…")
    r.add_argument("--session", type=int, default=None, help="ask again in this session (no new session)")
    r.add_argument(
        "--only", default="all", help="with --session: a preset (not_pass:a…) or cells (q01:a q05)"
    )
    r.add_argument(
        "--chat", choices=[s.value for s in BenchSlot], default=None, help="with --session: one chat"
    )
    r.add_argument(
        "--models",
        default=None,
        help="one or two chats: local,mistral[:model]; a run's default local, a session's its latest models",
    )
    r.add_argument("--tools", default=None, help="the tool set each chat answers with: v1 or v2")
    r.add_argument("--limit", type=int, default=None, help="the set's first questions only")
    r.add_argument("--repeat", type=int, default=1, help="passes, a session each")
    r.add_argument("--mode", choices=["auto", *(m.value for m in BenchMode)], default="auto")
    r.add_argument("--writes", action="store_true", help="ask the questions that write (ASSISTANT_WRITES on)")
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
