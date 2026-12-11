"""The step evals' one record (TC.32, ADR-095): the catalogue, each runner's JSON read into the record, a
run's headlines, cases and comparison, the console's launch (one local job at a time, stop, a runner that
dies), the runner's own recording (attached, under make, refused, unreachable), the import of the kept runs,
the routes, and what « Reset analysis » and the demo bake do with the table.

Offline: the store is in memory on the SQL store's protocol (its locks emulated: a row whose owner is gone
reads `interrupted`), the processes are fakes (`FakeSpawner`), and the kept runs read are the repository's
own.
"""

import asyncio
import itertools
import json
import os
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Table

from app.console.reset import DELETED, KEPT_ROWS, READING_ROWS
from app.db.models import Base, EvalSource, EvalStatus
from app.evalruns import __main__ as cli
from app.evalruns.cases import READERS as CASE_READERS
from app.evalruns.cases import case_list
from app.evalruns.importer import FOLDERS, kind_of_file, plan
from app.evalruns.kept import READERS, Unreadable, read_kept
from app.evalruns.kinds import BY_ID, KINDS, Params, Refused, checked, command, kind_of, make_command
from app.evalruns.launcher import Busy, EvalLauncher, Exit, Ports, local_jobs
from app.evalruns.model import (
    INTERRUPTED,
    KeptRun,
    NewRun,
    RunEnd,
    RunRow,
    Started,
    case_outcomes,
    compare,
    headlines,
    run_detail,
    value_at,
)
from app.evalruns.record import Recording, begin, recorded
from app.evalruns.routes import get_eval_launcher, get_eval_store, get_occupancy, get_repo_dir, get_spawner
from app.main import app
from tests.support import paths

REPO = paths.REPO
T0 = datetime(2026, 12, 8, 9, 0, tzinfo=UTC)


# ── Fakes ───────────────────────────────────────────────────────────────────────────────────────────


class MemoryEvalRuns:
    """`eval_run` in memory, on the same rules as `SqlEvalRunStore`. `held`: the rows whose owner holds the
    lock (`open` takes it in this process; `drop_owner` is the owner's process going away)."""

    def __init__(self) -> None:
        self.rows: dict[int, RunRow] = {}
        self.held: set[int] = set()
        self._ids = itertools.count(1)
        self._ticks = itertools.count(1)

    def now(self) -> datetime:
        return T0 + timedelta(seconds=next(self._ticks))

    def drop_owner(self, run_id: int) -> None:
        self.held.discard(run_id)

    async def open(self, new: NewRun) -> int:
        run_id = next(self._ids)
        self.rows[run_id] = RunRow(
            id=run_id,
            **new.model_dump(),
            status=EvalStatus.RUNNING,
            started_at=self.now(),
            finished_at=None,
            summary={},
            results=[],
            usage={},
            error=None,
        )
        self.held.add(run_id)
        return run_id

    async def attach(self, run_id: int, started: Started) -> bool:
        row = self.rows.get(run_id)
        if row is None or row.status != EvalStatus.RUNNING:
            return False
        self.rows[run_id] = row.model_copy(update=started.model_dump(exclude_none=True))
        return True

    async def close(self, run_id: int, end: RunEnd) -> bool:
        row = self.rows.get(run_id)
        try:
            if row is None or row.status != EvalStatus.RUNNING:
                return False
            update: dict[str, Any] = end.model_dump(exclude={"model", "prompts"}) | {
                "finished_at": self.now()
            }
            update |= {k: v for k, v in (("model", end.model), ("prompts", end.prompts)) if v is not None}
            self.rows[run_id] = row.model_copy(update=update)
            return True
        finally:
            await self.release(run_id)

    async def release(self, run_id: int) -> None:
        self.held.discard(run_id)

    async def settle(self) -> int:
        dead = [r for r in self.rows.values() if r.status == EvalStatus.RUNNING and r.id not in self.held]
        for r in dead:
            self.rows[r.id] = r.model_copy(
                update={"status": EvalStatus.INTERRUPTED, "finished_at": self.now(), "error": INTERRUPTED}
            )
        return len(dead)

    async def runs(self, kind: str | None = None, limit: int = 200) -> list[RunRow]:
        found = [r for r in self.rows.values() if kind is None or r.kind == kind]
        return sorted(found, key=lambda r: (r.started_at, r.id), reverse=True)[:limit]

    async def run(self, run_id: int) -> RunRow | None:
        return self.rows.get(run_id)

    async def running(self) -> list[RunRow]:
        return [r for r in self.rows.values() if r.status == EvalStatus.RUNNING]

    async def exports(self) -> set[str]:
        return {r.export for r in self.rows.values() if r.export is not None}

    async def keep(self, rows: Sequence[KeptRun]) -> int:
        known = await self.exports()
        written = 0
        for kept in rows:
            if kept.export is not None and kept.export in known:
                continue
            run_id = next(self._ids)
            self.rows[run_id] = RunRow(id=run_id, **kept.model_dump())
            written += 1
        return written


@dataclass
class MemoryOccupancy:
    jobs: list[str] = field(default_factory=list)

    async def local_jobs(self) -> list[str]:
        return list(self.jobs)


class FakeChild:
    """A runner process: `finish` ends it with an exit code, after what it would have written (`on_end`)."""

    def __init__(self) -> None:
        self.terminated = False
        self._done: asyncio.Future[Exit] = asyncio.get_running_loop().create_future()

    def finish(self, code: int = 0, tail: str = "") -> None:
        if not self._done.done():
            self._done.set_result(Exit(code, tail))

    async def wait(self) -> Exit:
        return await self._done

    def terminate(self) -> None:
        self.terminated = True
        self.finish(-15)


@dataclass
class FakeSpawner:
    started: list[tuple[list[str], dict[str, str]]] = field(default_factory=list)
    children: list[FakeChild] = field(default_factory=list)
    fail: bool = False

    async def spawn(self, argv: Sequence[str], env: Mapping[str, str]) -> FakeChild:
        if self.fail:
            raise OSError("no such interpreter")
        self.started.append((list(argv), dict(env)))
        child = FakeChild()
        self.children.append(child)
        return child


def ports(store: MemoryEvalRuns, jobs: Sequence[str] = (), spawner: FakeSpawner | None = None) -> Ports:
    return Ports(store, MemoryOccupancy(list(jobs)), spawner or FakeSpawner())


def kept_body(kind: str) -> dict[str, Any]:
    """A kept run of `kind` from the repository's own folders (the newest of its kind)."""
    for folder in reversed(FOLDERS):
        for path in sorted((REPO / folder).glob("*.json"), reverse=True):
            body = json.loads(path.read_text(encoding="utf-8"))
            try:
                if kind_of_file(folder, path.name, body) == kind:
                    return dict(body)
            except ValueError:
                continue
    raise AssertionError(f"no kept run of {kind} in the repository")


def prioritization_body(items: list[dict[str, Any]], summary: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "kind": "assess",
        "provider": "local",
        "model": "gemma-test",
        "prompt": "assess_impact v3",
        "date": "2026-12-08T10:00:00+00:00",
        "repeat": 2,
        "summary": {"impact_ok_rate": 0.5, "stability": {"rate": 1.0}, "cost": {"calls": 4, "seconds": 8.0}}
        | (summary or {}),
        "items": items,
    }


# ── The catalogue ───────────────────────────────────────────────────────────────────────────────────


def test_every_kind_names_a_runner_that_exists_and_a_reader_for_its_json() -> None:
    assert len({k.id for k in KINDS}) == len(KINDS)
    for kind in KINDS:
        assert (REPO / kind.script).is_file(), kind.script
        assert kind.id in READERS, kind.id
        assert kind.headlines and kind.measures and kind.cost
        assert kind.exports in FOLDERS
        assert bool(kind.providers) == (kind.calls_per_case > 0), kind.id  # a model, or 0 calls


def test_every_case_file_lists_its_cases_each_with_a_why() -> None:
    for kind in KINDS:
        listed = case_list(kind, REPO)
        if kind.cases_file is None:
            assert listed.cases == [] and listed.file is None
            continue
        assert kind.id in CASE_READERS, kind.id
        assert listed.cases, kind.id
        assert all(c.id and c.why.strip() for c in listed.cases), kind.id
    assessed = case_list(kind_of("prioritization.assess"), REPO).cases
    assert all(len(c.why) > 20 for c in assessed)  # every case measured since the lead confirmed the samples
    critic = case_list(kind_of("stories.critic"), REPO).cases
    assert critic[0].id == "BL-01" and any("broken by hand on" in c.why for c in critic)


def test_a_launch_takes_only_what_its_kind_takes() -> None:
    assess, themes, read = (
        kind_of("prioritization.assess"),
        kind_of("analysis.themes"),
        kind_of("analysis.read"),
    )
    with pytest.raises(Refused, match="choose a provider"):
        checked(assess, Params())
    with pytest.raises(Refused, match="calls no model"):
        checked(themes, Params(provider="local"))
    with pytest.raises(Refused, match="local only"):
        checked(kind_of("match.v2"), Params(provider="mistral"))
    with pytest.raises(Refused, match="no rounds"):
        checked(read, Params(provider="local", repeat=3))
    with pytest.raises(Refused, match="no limit"):
        checked(kind_of("stories.estimate"), Params(provider="local", limit=2))
    with pytest.raises(Refused, match="unknown eval kind"):
        kind_of("prioritization.rank")
    # « all » is the default where every case runs anyway; one round is no repeat
    assert checked(assess, Params(provider="local", limit="all", repeat=1)).recorded() == {}
    assert checked(read, Params(provider="local", limit="all")).limit == "all"


def test_the_command_is_the_runner_with_its_arguments_and_make_says_the_same() -> None:
    assess = kind_of("prioritization.assess")
    params = checked(assess, Params(provider="mistral", repeat=3, limit=4))
    assert command(assess, params) == [
        "evals/prioritization/run.py",
        *("assess", "--provider", "mistral", "--repeat", "3", "--limit", "4"),
    ]
    assert (
        make_command(assess, params)
        == "make eval-prioritization PROVIDER=mistral KIND=assess REPEAT=3 LIMIT=4"
    )
    shortlist = kind_of("match.shortlist")
    assert command(shortlist, checked(shortlist, Params())) == ["evals/match.py", "shortlist"]
    assert make_command(kind_of("stories.estimate"), Params(provider="local")) == (
        "make eval-stories PROVIDER=local KIND=estimate"
    )
    read = kind_of("analysis.read")
    assert command(read, Params(provider="local", limit="all"))[-2:] == ["--limit", "all"]


def test_what_loads_the_shared_server_is_a_local_model_or_its_embeddings() -> None:
    assert kind_of("prioritization.assess").loads_local("local")
    assert not kind_of("prioritization.assess").loads_local("mistral")
    assert kind_of("analysis.grounding").loads_local(None)  # embeddings on the self-hosted server
    assert not kind_of("analysis.themes").loads_local(None)


# ── A runner's JSON read into the record ────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "kind",
    [
        "analysis.read",
        "analysis.grounding",
        "analysis.themes",
        "analysis.sweep",
        "match.shortlist",
        "match.v2",
        "prioritization.assess",
        "prioritization.moscow",
        "stories.draft",
        "stories.critic",
        "stories.estimate",
    ],
)
def test_each_kept_run_reads_into_the_record_with_its_headlines_and_cases(kind: str) -> None:
    kept = read_kept(kind, kept_body(kind))
    spec = kind_of(kind)

    assert kept.kind == kind and kept.date is not None and kept.results
    assert any(h.value is not None for h in headlines(spec, kept.summary)), kind
    outcomes = case_outcomes(spec, kept.results)
    assert outcomes and all(o.rounds >= 1 and o.of <= o.rounds for o in outcomes)
    if spec.providers:
        assert kept.provider in spec.providers and kept.model and kept.prompts
        assert kept.usage.get("calls", 0) > 0
    else:
        assert kept.usage.get("calls") == 0


def test_a_run_stopped_early_reads_failed_with_its_partial_numbers() -> None:
    body = prioritization_body([{"round": 1, "id": "a", "impact_ok": True}], {"stopped": "provider lost"})
    kept = read_kept("prioritization.assess", body)
    assert kept.error == "stopped early: provider lost" and kept.summary["impact_ok_rate"] == 0.5
    assert kept.usage == {"calls": 4, "seconds": 8.0}


def test_a_body_of_another_shape_or_kind_is_refused_never_guessed() -> None:
    with pytest.raises(Unreadable, match="no meta"):
        read_kept("analysis.read", {"rows": []})
    with pytest.raises(Unreadable, match=r"not prioritization\.moscow"):
        read_kept("prioritization.moscow", prioritization_body([]))


# ── Read from a run: headlines, cases, comparison ───────────────────────────────────────────────────


def row(kind: str, summary: dict[str, Any], results: list[dict[str, Any]], **more: Any) -> RunRow:
    base: dict[str, Any] = {
        "id": 1,
        "kind": kind,
        "provider": "local",
        "model": "gemma-test",
        "prompts": ["assess_impact v3"],
        "params": {},
        "source": EvalSource.MAKE,
        "status": EvalStatus.DONE,
        "started_at": T0,
        "finished_at": T0 + timedelta(seconds=42),
        "revision": None,
        "summary": summary,
        "results": results,
        "usage": {},
        "error": None,
        "export": None,
    }
    return RunRow.model_validate(base | more)


def test_a_path_reads_mappings_and_list_indexes_and_a_ratio_is_found_over_total() -> None:
    summary = {
        "plateau": [0.21, 0.27],
        "needs_found": [3, 4],
        "shortlist_recall": {"top5+parent (v2)": {"all": [9, 12]}},
    }
    assert value_at(summary, "plateau.1") == 0.27 and value_at(summary, "nothing.here") is None
    (found,) = [h for h in headlines(kind_of("analysis.cases"), summary) if h.key == "needs_found"]
    assert (found.value, found.pair) == (0.75, [3, 4])
    (top5,) = headlines(kind_of("match.shortlist"), summary)[:1]
    assert top5.value == 0.75


def test_a_case_counts_its_rounds_and_a_failed_call_is_no_miss() -> None:
    results = [
        {"round": 1, "id": "a", "impact_ok": True},
        {"round": 2, "id": "a", "impact_ok": False},
        {"round": 1, "id": "b", "error": "invalid twice"},
        {"round": 2, "id": "b", "impact_ok": True},
    ]
    outcomes = {
        o.id: (o.ok, o.of, o.rounds) for o in case_outcomes(kind_of("prioritization.assess"), results)
    }
    assert outcomes == {"a": (1, 2, 2), "b": (1, 1, 2)}


def test_two_runs_compare_headline_by_headline_and_case_by_case() -> None:
    assess = kind_of("prioritization.assess")
    before = row(
        "prioritization.assess",
        {"impact_ok_rate": 0.5, "okr_ok_rate": 0.8},
        [{"id": "a", "impact_ok": False}, {"id": "b", "impact_ok": True}, {"id": "gone", "impact_ok": True}],
    )
    after = row(
        "prioritization.assess",
        {"impact_ok_rate": 0.75, "okr_ok_rate": 0.8},
        [{"id": "a", "impact_ok": True}, {"id": "b", "impact_ok": False}, {"id": "new", "impact_ok": True}],
        id=2,
        prompts=["assess_impact v4"],
    )
    diff = compare(assess, before, after)

    by_key = {h.key: h for h in diff.headlines}
    assert (by_key["impact_ok_rate"].delta, by_key["impact_ok_rate"].reading) == (0.25, "better")
    assert by_key["okr_ok_rate"].reading == "same" and by_key["twin_ok_rate"].delta is None
    assert {c.id: c.change for c in diff.cases} == {"a": "gained", "b": "lost", "new": "new", "gone": "gone"}
    assert diff.prompts_changed and not diff.model_changed


def test_a_lower_is_better_headline_reads_a_drop_as_better() -> None:
    critic = kind_of("stories.critic")
    diff = compare(
        critic,
        row("stories.critic", {"false_ko_rate": 0.4}, []),
        row("stories.critic", {"false_ko_rate": 0.2}, []),
    )
    (false_ko,) = [h for h in diff.headlines if h.key == "false_ko_rate"]
    assert false_ko.reading == "better"


def test_a_run_s_detail_lists_its_cases_and_its_wall_time() -> None:
    detail = run_detail(
        kind_of("stories.estimate"),
        row(
            "stories.estimate",
            {"exact_rate": 0.6},
            [{"round": 1, "id": "BL-01", "truth": 3, "estimate": {"points": 3}}],
        ),
    )
    assert detail.seconds == 42.0 and detail.cases == 1
    assert [(o.id, o.ok) for o in detail.outcomes] == [("BL-01", 1)]


# ── The console's launch ────────────────────────────────────────────────────────────────────────────


def run_async[T](make: Callable[[], Any]) -> Any:
    return asyncio.run(make())


def test_a_launch_opens_the_row_first_then_starts_the_same_runner() -> None:
    async def scenario() -> tuple[MemoryEvalRuns, FakeSpawner, int]:
        store, spawner = MemoryEvalRuns(), FakeSpawner()
        launcher = EvalLauncher(repo=Path("/repo"), app_root=Path("/app"))
        run_id = await launcher.launch(
            kind_of("prioritization.assess"),
            Params(provider="mistral", repeat=2),
            ports(store, spawner=spawner),
        )
        assert store.rows[run_id].status == EvalStatus.RUNNING and launcher.watching(run_id)
        spawner.children[0].finish(1, "Traceback …\nValueError: a case lies")
        await launcher.idle()
        return store, spawner, run_id

    store, spawner, run_id = run_async(scenario)
    argv, env = spawner.started[0]
    assert argv[1:] == [
        "/repo/evals/prioritization/run.py",
        "assess",
        "--provider",
        "mistral",
        "--repeat",
        "2",
    ]
    assert env["EVAL_RUN_ID"] == str(run_id) and env["PYTHONPATH"] == "/app"
    done = store.rows[run_id]
    assert (done.source, done.params, done.provider) == (EvalSource.CONSOLE, {"repeat": 2}, "mistral")
    assert done.status == EvalStatus.FAILED and "exited with code 1" in (done.error or "")
    assert "ValueError: a case lies" in (done.error or "") and run_id not in store.held


def test_a_runner_that_recorded_its_end_keeps_it() -> None:
    async def scenario() -> RunRow:
        store = MemoryEvalRuns()
        spawner = FakeSpawner()
        launcher = EvalLauncher(repo=Path("/repo"))
        run_id = await launcher.launch(kind_of("analysis.themes"), Params(), ports(store, spawner=spawner))
        await store.close(
            run_id, RunEnd(status=EvalStatus.DONE, summary={"themes": 25})
        )  # the runner wrote it
        spawner.children[0].finish(0)
        await launcher.idle()
        return store.rows[run_id]

    done = run_async(scenario)
    assert done.status == EvalStatus.DONE and done.summary == {"themes": 25}


def test_a_runner_that_exits_without_its_result_leaves_a_failed_row() -> None:
    async def scenario() -> RunRow:
        store, spawner = MemoryEvalRuns(), FakeSpawner()
        launcher = EvalLauncher(repo=Path("/repo"))
        run_id = await launcher.launch(kind_of("analysis.themes"), Params(), ports(store, spawner=spawner))
        spawner.children[0].finish(0)
        await launcher.idle()
        return store.rows[run_id]

    assert "without recording its result" in (run_async(scenario).error or "")


def test_one_local_job_at_a_time_and_mistral_is_never_held_back() -> None:
    async def scenario() -> None:
        store = MemoryEvalRuns()
        launcher = EvalLauncher(repo=Path("/repo"))
        assess = kind_of("prioritization.assess")
        with pytest.raises(Busy) as busy:
            await launcher.launch(assess, Params(provider="local"), ports(store, ["run analyze #12"]))
        assert busy.value.reasons == ["run analyze #12"] and store.rows == {}
        first = await launcher.launch(assess, Params(provider="local"), ports(store))
        with pytest.raises(Busy) as again:
            await launcher.launch(kind_of("stories.critic"), Params(provider="local"), ports(store))
        assert again.value.reasons == [f"eval prioritization.assess #{first}"]
        with pytest.raises(Busy):  # embeddings on the same server
            await launcher.launch(kind_of("analysis.grounding"), Params(), ports(store))
        await launcher.launch(assess, Params(provider="mistral"), ports(store, ["run analyze #12"]))
        await launcher.launch(kind_of("analysis.themes"), Params(), ports(store, ["run analyze #12"]))
        assert len(store.rows) == 3

    run_async(scenario)


def test_stop_writes_stopped_then_ends_the_runner_and_its_late_end_is_refused() -> None:
    async def scenario() -> tuple[RunRow, FakeChild, bool, bool]:
        store, spawner = MemoryEvalRuns(), FakeSpawner()
        launcher = EvalLauncher(repo=Path("/repo"))
        run_id = await launcher.launch(
            kind_of("stories.critic"), Params(provider="local"), ports(store, spawner=spawner)
        )
        stopped = await launcher.stop(run_id, store)
        late = await store.close(run_id, RunEnd(status=EvalStatus.DONE))  # the runner, a moment too late
        await launcher.idle()
        again = await launcher.stop(run_id, store)
        return store.rows[run_id], spawner.children[0], stopped and not late, again

    final, child, ok, again = run_async(scenario)
    assert ok and child.terminated and not again
    assert final.status == EvalStatus.STOPPED and final.error == "stopped from the console"


def test_a_runner_that_cannot_start_leaves_a_failed_row() -> None:
    async def scenario() -> RunRow:
        store = MemoryEvalRuns()
        with pytest.raises(OSError):
            await EvalLauncher(repo=Path("/repo")).launch(
                kind_of("analysis.themes"), Params(), ports(store, spawner=FakeSpawner(fail=True))
            )
        return store.rows[1]

    failed = run_async(scenario)
    assert failed.status == EvalStatus.FAILED and "could not start" in (failed.error or "")


def test_a_run_whose_owner_went_away_reads_interrupted_never_running() -> None:
    async def scenario() -> tuple[list[str], RunRow]:
        store = MemoryEvalRuns()
        run_id = await store.open(
            NewRun(kind="prioritization.assess", provider="local", source=EvalSource.MAKE)
        )
        store.drop_owner(run_id)  # `docker compose restart copilot-api` mid-run
        return await local_jobs(store, MemoryOccupancy()), store.rows[run_id]

    jobs, lost = run_async(scenario)
    assert jobs == [] and lost.status == EvalStatus.INTERRUPTED and lost.error == INTERRUPTED


# ── The runner's own recording ──────────────────────────────────────────────────────────────────────


def test_under_make_the_runner_opens_its_row_and_records_what_it_measured() -> None:
    body = prioritization_body([{"round": 1, "id": "a", "impact_ok": True}])

    async def scenario() -> RunRow:
        store = MemoryEvalRuns()
        env = {"EVAL_EXPORT": "evals/prioritization/runs/x.json", "EVAL_REVISION": "abc1234"}
        async with recorded(
            "prioritization.assess",
            provider="local",
            model="gemma-test",
            prompts=["assess_impact v3"],
            params={"repeat": 2},
            store=store,
            occupancy=MemoryOccupancy(),
            env=env,
        ) as rec:
            assert store.rows[rec.run_id or 0].status == EvalStatus.RUNNING
            rec.keep(body)
        return store.rows[1]

    done = run_async(scenario)
    assert (done.source, done.status, done.export, done.revision) == (
        EvalSource.MAKE,
        EvalStatus.DONE,
        "evals/prioritization/runs/x.json",
        "abc1234",
    )
    assert (
        done.summary["impact_ok_rate"] == 0.5 and done.results == body["items"] and done.usage["calls"] == 4
    )


def test_launched_by_the_console_the_runner_writes_onto_its_row() -> None:
    async def scenario() -> RunRow:
        store = MemoryEvalRuns()
        run_id = await store.open(
            NewRun(kind="stories.critic", provider="mistral", source=EvalSource.CONSOLE)
        )
        recording = await begin(
            "stories.critic",
            provider="mistral",
            model="mistral-medium",
            prompts=["invest_critic v2"],
            params={},
            store=store,
            occupancy=MemoryOccupancy(["run analyze #3"]),  # the console already checked: never asked again
            env={"EVAL_RUN_ID": str(run_id)},
        )
        assert recording.run_id == run_id and len(store.rows) == 1
        return store.rows[run_id]

    attached = run_async(scenario)
    assert (attached.model, attached.prompts, attached.source) == (
        "mistral-medium",
        ["invest_critic v2"],
        EvalSource.CONSOLE,
    )


def test_under_make_a_local_run_is_refused_while_the_server_is_busy() -> None:
    async def scenario() -> MemoryEvalRuns:
        store = MemoryEvalRuns()
        with pytest.raises(Busy, match="the question bench"):
            async with recorded(
                "stories.draft",
                provider="local",
                store=store,
                occupancy=MemoryOccupancy(["the question bench (session 2, q05)"]),
                env={},
            ):
                raise AssertionError("never reached")
        return store

    assert run_async(scenario).rows == {}


@pytest.mark.parametrize(
    ("raised", "status", "said"),
    [
        (KeyboardInterrupt(), EvalStatus.STOPPED, "stopped"),
        (RuntimeError("boom"), EvalStatus.FAILED, "RuntimeError: boom"),
    ],
)
def test_an_interrupted_or_crashed_runner_closes_its_row_and_raises(
    raised: BaseException, status: EvalStatus, said: str
) -> None:
    async def scenario() -> RunRow:
        store = MemoryEvalRuns()
        with pytest.raises(type(raised)):
            async with recorded("analysis.themes", store=store, occupancy=MemoryOccupancy(), env={}):
                raise raised
        return store.rows[1]

    ended = run_async(scenario)
    assert ended.status == status and said in (ended.error or "")


def test_a_runner_with_nothing_to_measure_says_why_and_a_bad_json_is_named() -> None:
    nothing = Recording("analysis.read", 1)
    nothing.fail("the embeddings are unreachable")
    assert nothing.end().error == "the embeddings are unreachable"
    odd = Recording("analysis.read", 1)
    odd.keep({"rows": []})
    assert odd.end().status == EvalStatus.FAILED and "could not be read" in (odd.end().error or "")


def test_a_database_out_of_reach_never_stops_the_eval() -> None:
    class Unreachable(MemoryEvalRuns):
        async def open(self, new: NewRun) -> int:
            raise OSError("connection refused")

    async def scenario() -> Recording:
        async with recorded(
            "analysis.themes", store=Unreachable(), occupancy=MemoryOccupancy(), env={}
        ) as rec:
            rec.keep({"measure": "themes", "scores": {}})
        return rec

    assert run_async(scenario).run_id is None


# ── `make eval-import` ──────────────────────────────────────────────────────────────────────────────


def test_the_import_maps_every_kept_step_run_and_lists_the_rest_without_guessing() -> None:
    found = plan(REPO, set())
    kinds = {r.kind for r in found.rows}
    assert {"analysis.read", "analysis.themes", "analysis.sweep", "analysis.grounding", "match.v2"} <= kinds
    assert {"prioritization.assess", "stories.draft", "stories.critic", "stories.estimate"} <= kinds
    assert all(r.source == EvalSource.IMPORT and r.export and r.started_at for r in found.rows)
    unmapped = dict(found.unmapped)
    assert all(
        any(name.startswith(f"evals/runs/{p}") for p in ("e2e-", "assistant-", "baseline-"))
        or name.endswith(".md")
        for name in unmapped
    ), unmapped
    assert any("a command, not a step eval" in why for why in unmapped.values())
    old_read = next(r for r in found.rows if r.export and r.export.endswith("_n40_b5.json"))
    assert old_read.params["batch_size"] == 5 and old_read.prompts == ["read_feedback v1"]


def test_the_import_is_idempotent() -> None:
    async def scenario() -> tuple[int, int, int]:
        store = MemoryEvalRuns()
        first = await store.keep(plan(REPO, await store.exports()).rows)
        again = plan(REPO, await store.exports())
        return first, len(again.rows), await store.keep(again.rows)

    first, left, written = run_async(scenario)
    assert first > 20 and left == 0 and written == 0


def test_a_run_kept_by_make_since_tc32_is_mapped_by_its_name() -> None:
    assert kind_of_file("evals/runs", "20261208T190000Z_analysis.read_local.json", {}) == "analysis.read"
    assert kind_of_file("evals/runs", "20261208T190000Z_match.shortlist.json", {}) == "match.shortlist"
    assert kind_of_file(
        "evals/stories/runs", "20261204T113801+0000_local_estimate_x.json", {"kind": "estimate"}
    ) == ("stories.estimate")


# ── make's entry point ──────────────────────────────────────────────────────────────────────────────


def test_make_s_entry_point_refuses_a_parameter_and_becomes_the_runner(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["run", "analysis.read", "--provider", "local", "--repeat", "2"]) == 2
    assert "no rounds to repeat" in capsys.readouterr().err

    became: list[list[str]] = []
    monkeypatch.setattr(os, "execv", lambda path, argv: became.append(list(argv)))
    cli.main(["run", "prioritization.explain", "--provider", "local", "--limit", "3"])
    (argv,) = became
    assert argv[1].endswith("evals/prioritization/run.py")
    assert argv[2:] == ["explain", "--provider", "local", "--limit", "3"]


# ── The routes ──────────────────────────────────────────────────────────────────────────────────────


@dataclass
class Console:
    client: TestClient
    store: MemoryEvalRuns
    occupancy: MemoryOccupancy
    spawner: FakeSpawner
    launcher: EvalLauncher


@pytest.fixture
def console() -> Iterator[Console]:
    store, occupancy, spawner = MemoryEvalRuns(), MemoryOccupancy(), FakeSpawner()
    launcher = EvalLauncher(repo=REPO)
    app.dependency_overrides.update(
        {
            get_eval_store: lambda: store,
            get_occupancy: lambda: occupancy,
            get_spawner: lambda: spawner,
            get_eval_launcher: lambda: launcher,
            get_repo_dir: lambda: REPO,
        }
    )
    try:
        with TestClient(app) as client:
            yield Console(client, store, occupancy, spawner, launcher)
    finally:
        app.dependency_overrides.clear()


def test_the_catalogue_lists_every_kind_with_its_cases_and_latest_run(console: Console) -> None:
    run_async(lambda: console.store.keep(plan(REPO, set()).rows))
    got = console.client.get("/console/evals/kinds")
    assert got.status_code == 200
    by_id = {k["id"]: k for k in got.json()}
    assert list(by_id) == [k.id for k in KINDS]
    assess = by_id["prioritization.assess"]
    assert assess["cases"] == len(case_list(kind_of("prioritization.assess"), REPO).cases)
    assert assess["make"] == "make eval-prioritization PROVIDER=local KIND=assess" and assess["loads_local"]
    assert assess["latest"]["kind"] == "prioritization.assess" and assess["latest"]["headlines"]
    assert by_id["analysis.themes"]["cases"] is None and not by_id["analysis.themes"]["loads_local"]
    cases = console.client.get("/console/evals/kinds/stories.draft/cases").json()
    assert cases["file"] == "evals/stories/draft_cases.yaml" and cases["cases"][0]["why"]
    assert console.client.get("/console/evals/kinds/nope/cases").status_code == 404


def test_run_refused_or_accepted_with_the_reason(console: Console) -> None:
    console.occupancy.jobs = ["run analyze #12"]
    assert console.client.get("/console/evals/local").json()["jobs"] == ["run analyze #12"]
    busy = console.client.post(
        "/console/evals/runs", json={"kind": "prioritization.assess", "provider": "local"}
    )
    assert busy.status_code == 409 and "run analyze #12" in busy.json()["detail"]
    bad = console.client.post(
        "/console/evals/runs", json={"kind": "analysis.read", "provider": "local", "repeat": 2}
    )
    assert bad.status_code == 422 and "no rounds" in bad.json()["detail"]
    started = console.client.post(
        "/console/evals/runs", json={"kind": "prioritization.assess", "provider": "mistral", "limit": 2}
    )
    assert started.status_code == 202
    run = started.json()
    assert (run["status"], run["source"], run["params"]) == ("running", "console", {"limit": 2})

    stop = console.client.post(f"/console/evals/runs/{run['id']}/stop")
    assert stop.status_code == 200 and stop.json()["status"] == "stopped"
    assert console.spawner.children[0].terminated


def test_a_make_run_is_stopped_in_its_terminal_not_from_the_console(console: Console) -> None:
    run_id = run_async(
        lambda: console.store.open(NewRun(kind="stories.critic", provider="local", source=EvalSource.MAKE))
    )
    refused = console.client.post(f"/console/evals/runs/{run_id}/stop")
    assert refused.status_code == 409 and "Ctrl-C" in refused.json()["detail"]


def test_history_detail_and_compare_read_the_one_record(console: Console) -> None:
    run_async(lambda: console.store.keep(plan(REPO, set()).rows))
    history = console.client.get("/console/evals/runs", params={"kind": "stories.estimate"}).json()
    assert len(history) >= 2 and all(r["kind"] == "stories.estimate" for r in history)
    assert history[0]["started_at"] >= history[-1]["started_at"]
    detail = console.client.get(f"/console/evals/runs/{history[0]['id']}").json()
    assert detail["outcomes"] and detail["results"] and "exact_rate" in detail["summary"]

    newer, older = history[0]["id"], history[-1]["id"]
    diff = console.client.get("/console/evals/compare", params={"before": older, "after": newer}).json()
    assert next(h["key"] for h in diff["headlines"]) == "exact_rate" and diff["cases"]
    other = next(
        r["id"] for r in console.client.get("/console/evals/runs").json() if r["kind"] != "stories.estimate"
    )
    assert (
        console.client.get("/console/evals/compare", params={"before": other, "after": newer}).status_code
        == 422
    )
    assert console.client.get("/console/evals/runs/999999").status_code == 404


def test_a_lost_run_reads_interrupted_on_the_next_read(console: Console) -> None:
    run_id = run_async(lambda: console.store.open(NewRun(kind="analysis.themes", source=EvalSource.MAKE)))
    console.store.drop_owner(run_id)
    got = console.client.get(f"/console/evals/runs/{run_id}").json()
    assert got["status"] == "interrupted"


# ── The table among the others ──────────────────────────────────────────────────────────────────────


def test_reset_analysis_never_touches_the_eval_runs_and_they_link_to_nothing() -> None:
    def name(target: Any) -> str:
        return str(target.name if isinstance(target, Table) else target.__tablename__)

    cleared = {name(t) for t in (*DELETED.values(), *READING_ROWS.values(), *KEPT_ROWS.values())}
    assert "eval_run" not in cleared
    assert not Base.metadata.tables["eval_run"].foreign_keys


def test_the_demo_bake_counts_the_eval_runs() -> None:
    text = (REPO / "scripts" / "demo_state.py").read_text(encoding="utf-8")
    assert '"eval_run",' in text and "FORMAT = 10" in text


def test_the_kinds_the_runners_record_are_the_catalogue_s() -> None:
    """Each runner records under a kind of the catalogue (a typo would be refused at the first run)."""
    named = {
        "evals/run.py": {"analysis.read", "analysis.cases", "analysis.grounding"},
        "evals/analysis/themes.py": {"analysis.themes", "analysis.sweep"},
        "evals/match.py": {"match.{args.variant}"},
        "evals/prioritization/run.py": {"prioritization.{args.kind}"},
        "evals/stories/run.py": {"stories.{args.kind}"},
        "evals/intent/run.py": {"assistant.intent", "assistant.phrasing"},
    }
    for script, kinds in named.items():
        text = (REPO / script).read_text(encoding="utf-8")
        assert "recorded(" in text, script
        for kind in kinds:
            assert kind in text, (script, kind)
    assert {k.split(".")[0] for k in BY_ID} == {"analysis", "match", "prioritization", "stories", "assistant"}
