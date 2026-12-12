# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Golden demo state (T9.4): `make demo-bake` snapshots the running stack, `make demo-reset` restores it.

  uv run scripts/demo_state.py bake            (make demo-bake)
  uv run scripts/demo_state.py reset [--force] (make demo-reset [FORCE=1])

A bake is one folder, `infra/backups/demo/golden/` (git-ignored: the dumps hold password hashes and the Plane
API token). The bake before it is kept in `previous/`. A bake is written to `golden.new/` first and only
replaces `golden/` once complete, so a failed bake never destroys the last good one.

  copilot.dump         pg_dump of the copilot database: feedback, themes, runs, scores, stories, LLM call log,
                       the assistant's conversation list (chat_thread), the knowledge index (knowledge_chunk),
                       LangGraph's checkpoint tables, the sign-in's accounts (auth_account, ADR-122); never
                       its sessions nor its attempts (their rows are left out: a reset signs everyone out)
  plane.dump           pg_dump of Plane's database (plane-db, Postgres 15): projects, work items, intake,
                       comments, the API token the copilot uses, the webhook
  mailpit.tar          the mailpitdata volume (Mailpit keeps every message in one SQLite file)
  silo.tar             the silodata volume: our `po-copilot` bucket and Plane's `uploads` bucket, so Plane's
                       attachments always match plane-db
  copilot-storage.tar  the volume of the `local` storage backend
  manifest.json        when, the demo clock (DEMO_NOW), image versions, file sizes and checksums, and the
                       counts a reset must bring back

Not snapshotted, on purpose: Plane's valkey (a cache: flushed on reset) and rabbitmq (its task queue is
purged, so no webhook queued after the bake fires into the restored state), the embedding model (a cache).
Prefect has no service yet (TS.1): its database goes in PG_PARTS when it lands.

A reset keeps the accounts of the moment (a password changed since the bake stays changed): they are copied
out before the restore and put back over the bake's.

Reset checks everything it can BEFORE stopping anything (bake present and intact, same images, same clock,
no graph run in progress) and fails loudly with the fix. Then: stop the services that write the data, replace
both databases (drop + create + pg_restore, never a merge), replace the volumes, flush Plane's cache and
queue, start the services again, and compare the counts with the bake. Never prints a secret value.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEMO_DIR = Path(os.environ.get("DEMO_DIR", ROOT / "infra" / "backups" / "demo"))
ENV_FILE = ROOT / ".env"
# Bump when the content of a bake changes: reset refuses a bake of another format. 2: the checkpoint writes
# and blobs are counted too, since the golden state holds a story paused at the PO's review (T6.2/T6.3).
# 3: the assistant's conversation list (`chat_thread`, migration 0010) is in the dump and counted.
# 4: TU.8's rename of `feature_request` to `request` (migration 0011).
# 5: the knowledge index (`knowledge_chunk`, migration 0012, ADR-052) is in the dump and counted.
# 6: the needs (`feedback_need`, 0014) and the PO's changes (`change_proposal`, `change_log`, 0016, ADR-063).
# 7: the model chosen per graph in the console (`model_assignment`, 0017, ADR-062).
# 10: the step evals' runs (`eval_run`, 0024, TC.32, ADR-095) are counted (the dump always held every table).
FORMAT = 10
BUDGET_S = 180  # exit criterion E2: reset in under 3 minutes
# A run is alive while its process holds its Postgres advisory lock (ADR-056, `api/app/db/runs.py`): keys
# (RUN_LOCK_SPACE, run id); a process that died, whatever killed it, holds nothing.
RUN_LOCK_SPACE = 0x52554E
START_TIMEOUT_S = 240
Config = dict[str, Any]  # `docker compose config --format json`
GREEN, RED, YELLOW, DIM, RESET = "\033[32m", "\033[31m", "\033[33m", "\033[2m", "\033[0m"


# ── What a bake holds ────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class PgPart:
    """A database dumped with pg_dump and restored by drop + create + pg_restore."""

    file: str
    service: str  # the Postgres container
    clients: tuple[str, ...]  # services stopped while the database is replaced
    database: str = "$POSTGRES_DB"  # expanded by the container's shell (the image's own setting)
    without_rows: tuple[str, ...] = ()  # tables dumped empty (their schema only)


@dataclass(frozen=True)
class VolumePart:
    """A docker volume archived with tar by a throwaway container."""

    file: str
    volume: str  # key under `volumes:` in docker-compose.yml
    writer: str  # the service that writes it: stopped while it is replaced
    stop_for_bake: bool  # stopped while it is copied too (a server with files open: Mailpit's SQLite, silo)


PG_PARTS = (
    # the sign-in's sessions and attempts are never baked: a reset signs everyone out, with no old lock-out
    PgPart("copilot.dump", "postgres", ("copilot-api",), without_rows=("auth_session", "auth_attempt")),
    PgPart("plane.dump", "plane-db", ("plane-api", "plane-worker", "plane-beat")),
    # TS.1 (Prefect): PgPart("prefect.dump", "postgres", ("prefect-server", "prefect-worker"), "prefect"),
)
VOLUME_PARTS = (
    VolumePart("mailpit.tar", "mailpitdata", "mailpit", stop_for_bake=True),
    VolumePart("silo.tar", "silodata", "silo", stop_for_bake=True),
    VolumePart("copilot-storage.tar", "copilot-storage", "copilot-api", stop_for_bake=False),
)
# Services whose image decides the restored data's format (Postgres major, Plane migrations, silo, Mailpit)
VERSIONED = ("postgres", "plane-db", "plane-api", "silo", "mailpit")
# Started again after a reset, dependencies first (compose orders them and waits for health)
RESTARTED = ("silo", "mailpit", "plane-api", "plane-worker", "plane-beat", "copilot-api")

COPILOT_TABLES = (
    "feedback",
    "feedback_need",  # the needs René read in each feedback (ADR-057), with their vectors
    "feedback_seen",  # who opened which feedback (Flux's « ouvert » mark, 0036): some seen, some not
    "theme",
    "request",
    "run",
    "score",
    "story",
    "checkpoints",
    "checkpoint_writes",  # a paused run (a story waiting at `interrupt()`) lives here too
    "checkpoint_blobs",
    "llm_call",
    "chat_thread",  # the assistant's history: one row per conversation, beside its checkpoint
    "knowledge_chunk",  # the wiki and docs site sections René searches, with their vectors
    "change_proposal",  # René's proposals waiting for the PO (ADR-063)
    "change_log",  # every change made to the analysis, and its undo
    "model_assignment",  # the provider chosen per graph in the console and its model (ADR-062, TC.14)
    "bench_session",  # the question workbench's sittings (TC.15): the PO's evaluation records
    "bench_question",
    "bench_answer",
    "activity_event",  # what happened and who did it (P4, ADR-064): the trace, kept by « Reset analysis »
    "eval_run",  # the step evals' runs (TC.32, ADR-095): the developer's records, from make and the console
)
# The knowledge index follows the repository's docs files, not the demo: the API brings it in step with them
# at start-up (ADR-052, B1.1), so after a restore it may hold more or fewer sections than the bake and add one
# `knowledge` run. Its section count is shown but not compared, and knowledge runs stay out of the run count.
FOLLOWS_THE_REPO = frozenset({"copilot.knowledge_chunk"})
COUNT_WHERE = {"run": " where graph <> 'knowledge'"}
COPILOT_COUNTS_SQL = "select json_build_object({})".format(
    ", ".join(f"'copilot.{t}', (select count(*) from {t}{COUNT_WHERE.get(t, '')})" for t in COPILOT_TABLES)
)
PLANE_COUNTS_SQL = """select json_build_object(
  'plane.work_items', (select count(*) from issues i where i.deleted_at is null and not exists
      (select 1 from intake_issues t where t.issue_id = i.id and t.deleted_at is null)),
  'plane.intake', (select count(*) from intake_issues where deleted_at is null),
  'plane.comments', (select count(*) from issue_comments where deleted_at is null),
  'plane.api_tokens', (select count(*) from api_tokens where is_active and deleted_at is null))"""
OPEN_RUNS_SQL = f"""select coalesce(json_agg(json_build_object('id', id, 'graph', graph,
  'age_s', extract(epoch from now() - started_at)::int,
  'live', exists (select 1 from pg_locks l where l.locktype = 'advisory' and l.granted and l.objsubid = 2
      and l.classid = {RUN_LOCK_SPACE} and l.objid = run.id
      and l.database = (select oid from pg_database where datname = current_database()))) order by id), '[]')
  from run where finished_at is null"""
RUNS_SINCE_SQL = "select count(*) from run where started_at > '{since}'"
# What a bake must not freeze (ADR-055): feedback or needs (ADR-057) read while the model server was off,
# still without a vector, or vectors from two runtimes (the server's and the in-process model's), not
# comparable.
VECTORS_SQL = """select json_build_object(
  'unembedded', (select count(*) from feedback where processed_at is not null and embedding is null)
      + (select count(*) from feedback_need where embedding is null),
  'runtimes', (select coalesce(json_agg(distinct m), '[]') from (
      select embedding_model m from feedback where embedding is not null
      union select embedding_model from feedback_need where embedding is not null) v))"""
# Run inside copilot-api: both storage backends through the app's own client, and the clock the API runs with
APP_PROBE = """
import json
from app.core.settings import get_settings
from app.core.storage import BACKENDS, Storage
settings = get_settings()
storage = Storage.from_settings(settings)
counts = {}
for name in BACKENDS:
    storage.set_active(name)
    counts[f"storage.{name}"] = len(storage.backend.list_objects(""))
clock = settings.demo_now.isoformat() if settings.demo_now else None
print(json.dumps({"counts": counts, "demo_now": clock}))
"""
# René answers on the loopback entry point without the sign-in (ADR-122): the scripts act there as `local`
OPS_PORT = {"copilot.localhost": 8081}
HTTP_CHECKS = (  # (label, Host header, path), through Traefik like `make status`
    ("copilot api", "copilot.localhost", "/api/health/live"),
    ("copilot web", "copilot.localhost", "/"),
    ("plane api", "plane.localhost", "/api/instances/"),
    ("mailpit", "mail.localhost", "/api/v1/messages?limit=1"),
)


# ── Pure logic (unit-tested in api/tests/scripts/test_demo_state.py) ────────────────────────────────────────


class NoBake(Exception):
    """No usable bake: reset stops before touching anything."""


@dataclass
class Manifest:
    format: int
    baked_at: str  # UTC, ISO 8601
    demo_now: str | None  # the clock the API ran with when the data was made; None = real clock
    images: dict[str, str]  # service -> image
    counts: dict[str, int]  # what a reset must bring back
    files: dict[str, dict[str, int | str]] = field(default_factory=dict)  # name -> {bytes, sha256}

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2, sort_keys=True) + "\n"


def load_bake(folder: Path) -> Manifest:
    path = folder / "manifest.json"
    if not path.is_file():
        raise NoBake(f"no golden demo state in {folder}: run `make demo-bake` first")
    try:
        manifest = Manifest(**json.loads(path.read_text()))
    except (ValueError, TypeError) as exc:
        raise NoBake(f"unreadable manifest {path} ({exc}): run `make demo-bake` again") from exc
    if manifest.format != FORMAT:
        raise NoBake(f"bake format {manifest.format}, this script reads {FORMAT}: run `make demo-bake` again")
    return manifest


def describe_file(path: Path) -> dict[str, int | str]:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return {"bytes": path.stat().st_size, "sha256": digest.hexdigest()}


def file_problems(manifest: Manifest, folder: Path) -> list[str]:
    expected = {p.file for p in PG_PARTS} | {p.file for p in VOLUME_PARTS}
    problems = [f"{name}: not in the manifest" for name in sorted(expected - manifest.files.keys())]
    for name, meta in sorted(manifest.files.items()):
        path = folder / name
        if not path.is_file():
            problems.append(f"{name}: missing")
        elif describe_file(path) != meta:
            problems.append(f"{name}: size or checksum differs from the bake (corrupted or edited)")
    return problems


def image_problems(baked: dict[str, str], running: dict[str, str]) -> list[str]:
    return [
        f"{service}: baked with {image}, running {running.get(service, 'nothing')}"
        f" (restore needs the same image: data format and migrations)"
        for service, image in sorted(baked.items())
        if running.get(service) != image
    ]


def parse_clock(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def clock_problem(baked: str | None, current: str | None) -> str | None:
    """The bake's data was made under `baked`; the API will run with `current` (the value in .env)."""
    if parse_clock(baked) == parse_clock(current):
        return None
    return (
        f"DEMO_NOW is {current or 'empty (real clock)'} in .env but the bake was made with "
        f"{baked or 'the real clock (empty)'}: set `DEMO_NOW={baked or ''}` in .env, or bake again"
    )


def vector_problem(vectors: dict[str, Any]) -> str | None:
    """Why the feedback vectors are not fit to bake (`VECTORS_SQL`'s answer), or None."""
    if unembedded := vectors["unembedded"]:
        return (
            f"{unembedded} feedback or needs read without a vector (the model server was off): "
            "`make embeddings-reembed` (or `make analysis`) embeds them, then bake again"
        )
    if len(runtimes := vectors["runtimes"]) > 1:
        return (
            f"feedback vectors from {len(runtimes)} runtimes ({', '.join(map(str, runtimes))}): "
            "`make embeddings-reembed`, then bake again"
        )
    return None


def env_value(text: str, key: str) -> str | None:
    """One key of a .env file, without reading the others into memory; None if absent or empty."""
    for line in text.splitlines():
        name, sep, value = line.partition("=")
        if sep and name.strip() == key:
            return value.strip().strip("'\"") or None
    return None


def default_switches(env_text: str) -> list[tuple[str, dict[str, object]]]:
    """The API's runtime switch (Réglages) as the stack starts: the storage backend of .env. It is process
    state, so a restarted API already has it; reset puts it back explicitly anyway, through the API's own PUT
    route, so a reset never leaves the demo on local storage. The model chosen per graph is data
    (`model_assignment`, ADR-062): the bake restores it with the tables."""
    backend = env_value(env_text, "STORAGE_BACKEND") or "s3"
    return [("/api/storage/active", {"backend": backend})]


def blocking_runs(open_runs: list[dict[str, object]]) -> list[str]:
    """Unfinished graph runs still in progress: their lock is held (a run without one, its process died)."""
    live = [r for r in open_runs if r.get("live") is True]
    return [f"run {r['id']} ({r['graph']}, started {r['age_s']} s ago)" for r in live]


def count_problems(expected: dict[str, int], actual: dict[str, int]) -> list[str]:
    """Counts that moved since the bake; the knowledge index is left out (`FOLLOWS_THE_REPO`)."""
    return [
        f"{key}: baked {value}, now {actual.get(key, 'missing')}"
        for key, value in sorted(expected.items())
        if key not in FOLLOWS_THE_REPO and actual.get(key) != value
    ]


def promote(new: Path, golden: Path, previous: Path) -> None:
    """Make a complete bake the golden one; the bake it replaces becomes `previous` (one level kept)."""
    if previous.exists():
        shutil.rmtree(previous)
    if golden.exists():
        golden.rename(previous)
    new.rename(golden)


# ── Running commands ─────────────────────────────────────────────────────────────────────────────────────


class Failed(Exception):
    pass


def run(
    cmd: list[str], *, into: Path | None = None, source: Path | None = None, text: str | None = None
) -> str:
    """Run a command: stdout into a file (`into`) or returned, stdin from a file or text; raise on failure."""
    out = into.open("wb") if into else None
    inp = source.open("rb") if source else None
    feed: dict[str, Any] = {"stdin": inp or subprocess.DEVNULL} if text is None else {"input": text.encode()}
    try:
        proc = subprocess.run(
            cmd,
            **feed,
            stdout=out or subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=ROOT,
            check=False,
        )
    finally:
        for f in (out, inp):
            if f:
                f.close()
    if proc.returncode != 0:
        what = " ".join(c for c in cmd[:5] if "\n" not in c)
        error = proc.stderr.decode(errors="replace").strip()[-800:]
        raise Failed(f"`{what} …` exited {proc.returncode}: {error}")
    return proc.stdout.decode() if proc.stdout else ""


def compose(*args: str, into: Path | None = None, source: Path | None = None, text: str | None = None) -> str:
    return run(["docker", "compose", *args], into=into, source=source, text=text)


def compose_config() -> Config:
    config: Config = json.loads(compose("config", "--format", "json"))
    return config


def running_images() -> dict[str, str]:
    rows = (json.loads(line) for line in compose("ps", "--format", "json").splitlines() if line.strip())
    return {r["Service"]: r["Image"] for r in rows if r["State"] == "running"}


def up(services: tuple[str, ...] | list[str]) -> None:
    """Start services, wait until healthy (recreated only if their config changed, as `make up` would)."""
    compose("up", "-d", "--no-deps", "--wait", "--wait-timeout", str(START_TIMEOUT_S), *services)


def psql_json(service: str, sql: str, database: str = "$POSTGRES_DB") -> Any:
    cmd = f'psql -U "$POSTGRES_USER" -d {database} -tA -v ON_ERROR_STOP=1 -f -'
    return json.loads(compose("exec", "-T", service, "sh", "-c", cmd, text=sql))


def http(
    host: str, path: str, patience_s: float = 15, *, put: dict[str, object] | None = None
) -> tuple[int, bytes]:
    """GET (or PUT `put` as JSON) through Traefik; retried for a few seconds (Traefik re-registers a
    restarted container)."""
    headers = {"Host": host}
    data = None
    if put is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(put).encode()
    port = OPS_PORT.get(host, 80)
    method = "PUT" if put is not None else "GET"
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=data, headers=headers, method=method)
    deadline = time.monotonic() + patience_s
    while True:
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status, resp.read()
        except urllib.error.HTTPError as exc:
            status = exc.code
        except OSError:
            status = 0
        if time.monotonic() > deadline:
            return status, b""
        time.sleep(1)


@contextmanager
def step(label: str) -> Iterator[None]:
    print(f"  {label} …", end="", flush=True)
    start = time.monotonic()
    try:
        yield
    except BaseException:
        print(f" {RED}failed{RESET}")
        raise
    print(f" {DIM}{time.monotonic() - start:.1f} s{RESET}")


# ── Reading the live state ───────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class AppState:
    counts: dict[str, int]  # objects per storage backend
    demo_now: str | None  # the clock the running API uses


def app_probe() -> AppState:
    return AppState(**json.loads(compose("exec", "-T", "copilot-api", "python", "-c", APP_PROBE)))


def mailpit_count() -> int:
    status, body = http("mail.localhost", "/api/v1/messages?limit=1")
    if status != 200:
        raise Failed(f"Mailpit API answered HTTP {status}")
    return int(json.loads(body)["total"])


def live_counts(app: AppState | None = None) -> dict[str, int]:
    return {
        **psql_json("postgres", COPILOT_COUNTS_SQL),
        **psql_json("plane-db", PLANE_COUNTS_SQL),
        "mailpit.messages": mailpit_count(),
        **(app or app_probe()).counts,
    }


def open_runs() -> list[dict[str, object]]:
    runs: list[dict[str, object]] = psql_json("postgres", OPEN_RUNS_SQL)
    return runs


def env_clock() -> str | None:
    return env_value(ENV_FILE.read_text(), "DEMO_NOW") if ENV_FILE.exists() else None


# ── Volumes and databases ────────────────────────────────────────────────────────────────────────────────


def helper(config: Config, volume: str, *cmd: str, read_only: bool) -> list[str]:
    """A throwaway container on the volume: the stack's own Postgres image (already pulled), no network."""
    name = config["volumes"][volume]["name"]
    mount = f"{name}:/v{':ro' if read_only else ''}"
    image = config["services"]["postgres"]["image"]
    return ["docker", "run", "--rm", "-i", "--pull", "never", "--network", "none", "-v", mount, image, *cmd]


def dump_pg(part: PgPart, dest: Path) -> None:
    empty = "".join(f" --exclude-table-data={table}" for table in part.without_rows)
    script = f'pg_dump -U "$POSTGRES_USER" -d {part.database} -Fc{empty}'
    compose("exec", "-T", part.service, "sh", "-c", script, into=dest)


ACCOUNTS = "auth_account"  # the sign-in's accounts (ADR-122): kept across a reset
HAS_ACCOUNTS_SQL = f"select to_json(to_regclass('{ACCOUNTS}') is not null)"


def save_accounts(dest: Path) -> bool:
    """The accounts of the moment, rows only; False when the database has no such table yet (before 0035)."""
    if not psql_json("postgres", HAS_ACCOUNTS_SQL):
        return False
    script = f'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc --data-only -t {ACCOUNTS}'
    compose("exec", "-T", "postgres", "sh", "-c", script, into=dest)
    return True


def put_accounts_back(source: Path) -> bool:
    """Over the bake's accounts (their sessions go with them); False when the bake predates the table."""
    if not psql_json("postgres", HAS_ACCOUNTS_SQL):
        return False
    clear = f'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -qv ON_ERROR_STOP=1 -c "TRUNCATE {ACCOUNTS} CASCADE"'
    load = 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --data-only --exit-on-error --single-transaction'
    serial = f"SELECT setval(pg_get_serial_sequence('{ACCOUNTS}', 'id'), coalesce(max(id), 0) + 1, false)"
    bump = f'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -qv ON_ERROR_STOP=1 -c "{serial} FROM {ACCOUNTS}"'
    compose("exec", "-T", "postgres", "sh", "-c", f"{clear} && {load} && {bump}", source=source)
    return True


def restore_pg(part: PgPart, source: Path) -> None:
    db = part.database
    script = (
        f'psql -U "$POSTGRES_USER" -d postgres -q -v ON_ERROR_STOP=1'
        f' -c "DROP DATABASE IF EXISTS {db} WITH (FORCE)" -c "CREATE DATABASE {db}"'
        f' && pg_restore -U "$POSTGRES_USER" -d {db} --exit-on-error --single-transaction'
    )
    compose("exec", "-T", part.service, "sh", "-c", script, source=source)


def archive_volume(config: Config, part: VolumePart, dest: Path) -> None:
    run(helper(config, part.volume, "tar", "-C", "/v", "-cf", "-", ".", read_only=True), into=dest)


def restore_volume(config: Config, part: VolumePart, source: Path) -> None:
    script = "find /v -mindepth 1 -delete && tar -C /v -xf -"
    run(helper(config, part.volume, "sh", "-c", script, read_only=False), source=source)


# ── Bake ─────────────────────────────────────────────────────────────────────────────────────────────────


def bake() -> int:
    start = time.monotonic()
    golden, new = DEMO_DIR / "golden", DEMO_DIR / "golden.new"
    print(f"Baking the golden demo state into {golden.relative_to(ROOT)}")
    config = compose_config()
    images = running_images()
    needed = {p.service for p in PG_PARTS} | {p.writer for p in VOLUME_PARTS} | set(VERSIONED)
    if missing := sorted(needed - images.keys()):
        raise Failed(f"not running: {' '.join(missing)} (`make up`, then `make wait`)")
    if busy := blocking_runs(open_runs()):
        raise Failed(f"a graph run is in progress, wait for it to finish: {'; '.join(busy)}")
    app = app_probe()
    clock = app.demo_now
    if problem := clock_problem(clock, env_clock()):
        raise Failed(f"the API does not run with the clock in .env (`make up` to apply it). {problem}")
    if problem := vector_problem(psql_json("postgres", VECTORS_SQL)):
        raise Failed(problem)
    before = live_counts(app)

    if new.exists():
        shutil.rmtree(new)
    new.mkdir(parents=True)
    for pg in PG_PARTS:
        with step(f"dump {pg.service} → {pg.file}"):
            dump_pg(pg, new / pg.file)
    quiet = [v.writer for v in VOLUME_PARTS if v.stop_for_bake]
    with step(f"stop {' '.join(quiet)} (consistent copy of open files)"):
        compose("stop", *quiet)
    try:
        for vol in VOLUME_PARTS:
            with step(f"archive volume {vol.volume} → {vol.file}"):
                archive_volume(config, vol, new / vol.file)
    finally:
        with step(f"start {' '.join(quiet)}"):
            up(quiet)

    after = live_counts()
    if changed := count_problems(before, after):
        shutil.rmtree(new)
        raise Failed(f"the state changed during the bake, nothing replaced; bake again: {'; '.join(changed)}")
    manifest = Manifest(
        format=FORMAT,
        baked_at=datetime.now(UTC).isoformat(timespec="seconds"),
        demo_now=clock,
        images={s: images[s] for s in VERSIONED},
        counts=after,
        files={f.name: describe_file(f) for f in sorted(new.iterdir())},
    )
    (new / "manifest.json").write_text(manifest.to_json())
    promote(new, golden, DEMO_DIR / "previous")

    size = sum(int(m["bytes"]) for m in manifest.files.values())
    took = time.monotonic() - start
    print(f"{GREEN}baked{RESET} in {took:.0f} s, {size / 1e6:.1f} MB, at {manifest.baked_at}")
    print(f"  clock: DEMO_NOW={clock or '(empty)'}")
    if clock is None:
        print(f"  {YELLOW}warning{RESET}: DEMO_NOW is empty: 'last 2 weeks' windows and spikes move with the")
        print("  real clock between this bake and the demo (ADR-022). Set it in .env, `make up`, bake again.")
    print_counts(manifest.counts, {})
    return 0


# ── Reset ────────────────────────────────────────────────────────────────────────────────────────────────


def preflight(manifest: Manifest, folder: Path, force: bool) -> None:
    """Everything that can stop a reset is checked here, before any service is stopped."""
    problems = file_problems(manifest, folder)
    problems += image_problems(manifest.images, running_images())
    if clock := clock_problem(manifest.demo_now, env_clock()):
        problems.append(clock)
    if not force and (busy := blocking_runs(open_runs())):
        problems.append(f"a graph run is in progress ({'; '.join(busy)}): wait, or `make demo-reset FORCE=1`")
    if problems:
        raise NoBake("reset refused, nothing was touched:\n  - " + "\n  - ".join(problems))


def reset(force: bool) -> int:
    start = time.monotonic()
    folder = DEMO_DIR / "golden"
    manifest = load_bake(folder)
    print(f"Restoring the golden demo state baked at {manifest.baked_at}")
    preflight(manifest, folder, force)
    since = psql_json("postgres", RUNS_SINCE_SQL.format(since=manifest.baked_at))
    print(f"  {since} graph run(s) made since the bake will be discarded")
    config = compose_config()

    accounts = DEMO_DIR / "accounts.dump"  # the accounts of the moment, put back over the bake's
    with step("keep the sign-in's accounts (ADR-122)"):
        kept = save_accounts(accounts)
    stopped = sorted({c for p in PG_PARTS for c in p.clients} | {v.writer for v in VOLUME_PARTS})
    with step(f"stop {' '.join(stopped)}"):
        compose("stop", *stopped)
    try:
        for pg in PG_PARTS:
            with step(f"restore {pg.file} into {pg.service} (drop, create, pg_restore)"):
                restore_pg(pg, folder / pg.file)
        if kept:
            with step("put the accounts back, sign everyone out"):
                if not put_accounts_back(accounts):
                    print("  the bake predates the sign-in's tables: `make migrate` makes the .env accounts")
            accounts.unlink(missing_ok=True)
        for vol in VOLUME_PARTS:
            with step(f"restore volume {vol.volume} from {vol.file}"):
                restore_volume(config, vol, folder / vol.file)
        with step("flush Plane's cache (valkey) and purge its task queue (rabbitmq)"):
            compose("exec", "-T", "plane-redis", "valkey-cli", "FLUSHALL")
            compose("exec", "-T", "plane-mq", "rabbitmqctl", "-q", "purge_queue", "-p", "plane", "celery")
    except Failed:
        print(f"\n{RED}reset failed{RESET}: starting the stopped services again; run `make demo-reset` again")
        up(RESTARTED)
        raise
    with step(f"start {' '.join(RESTARTED)} and wait until healthy"):
        up(RESTARTED)
    with step("restart plane-live (it caches in valkey)"):
        compose("restart", "plane-live")
    with step("put the storage back to its default (Réglages)"):
        for path, body in default_switches(ENV_FILE.read_text() if ENV_FILE.exists() else ""):
            status, answer = http("copilot.localhost", path, put=body)
            if status != 200:
                raise Failed(f"PUT {path} {body}: HTTP {status} {answer[:200]!r}")
    elapsed = time.monotonic() - start
    return summary(manifest, elapsed)


def summary(manifest: Manifest, elapsed: float) -> int:
    ok = True
    over = elapsed > BUDGET_S
    color = RED if over else GREEN
    print(f"\nrestored in {color}{elapsed:.0f} s{RESET} (budget {BUDGET_S} s, criterion E2)")
    app = app_probe()
    actual = live_counts(app)
    problems = count_problems(manifest.counts, actual)
    ok &= not problems
    print_counts(actual, manifest.counts)
    clock = app.demo_now
    print(f"  {mark(clock == manifest.demo_now)} clock    DEMO_NOW={clock or '(empty)'}")
    ok &= clock == manifest.demo_now
    for label, host, path in HTTP_CHECKS:
        status, _ = http(host, path)
        print(f"  {mark(status == 200)} http     {label:<12} http://{host}{path} {DIM}HTTP {status}{RESET}")
        ok &= status == 200
    try:  # the Plane API through the copilot's own client and API key, read-only (`make connectors-check`)
        out = compose("exec", "-T", "copilot-api", "python", "-m", "app.connectors").strip()
        print("\n".join(f"  {mark(True)} {line}" for line in out.splitlines()))
    except Failed as exc:
        ok = False
        print(f"  {mark(False)} connectors: {exc}")
    if problems:
        print(f"{YELLOW}counts differ{RESET}: {'; '.join(problems)}.")
        print("  If someone used the stack right after the restore (a run started from the UI), that is")
        print("  their work, not a failed restore: check the run table before resetting again.")
    if over:
        print(f"{YELLOW}warning{RESET}: over the {BUDGET_S} s budget")
    print(f"\ngolden state: {GREEN + 'restored' if ok else RED + 'NOT restored'}{RESET}")
    return 0 if ok else 1


def mark(ok: bool) -> str:
    return f"{GREEN}ok  {RESET}" if ok else f"{RED}FAIL{RESET}"


def print_counts(actual: dict[str, int], expected: dict[str, int]) -> None:
    groups: dict[str, list[str]] = {}
    for key, value in sorted(actual.items()):
        part, _, name = key.partition(".")
        want = value if key in FOLLOWS_THE_REPO else expected.get(key, value)
        groups.setdefault(part, []).append(f"{name} {value}" + ("" if want == value else f" (baked {want})"))
    for part, items in groups.items():
        ok = all(
            k in FOLLOWS_THE_REPO or actual[k] == expected.get(k, actual[k])
            for k in actual
            if k.startswith(part + ".")
        )
        print(f"  {mark(ok)} {part:<8} {', '.join(items)}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("bake", help="snapshot the running stack as the golden demo state")
    reset_cmd = sub.add_parser("reset", help="restore the golden demo state")
    reset_cmd.add_argument("--force", action="store_true", help="reset even if a graph run is in progress")
    args = parser.parse_args()
    try:
        return bake() if args.command == "bake" else reset(args.force)
    except (NoBake, Failed) as exc:
        print(f"\n{RED}ERROR{RESET}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
