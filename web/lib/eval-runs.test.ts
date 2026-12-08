// The step evals' pure helpers (lib/eval-runs.ts): the launch body, the planned calls, the local refusal, formats,
// compare picks. `node --test` strips the types; no network, no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  canStop,
  comparePair,
  formatDelta,
  formatValue,
  groupKinds,
  launchBody,
  localRefusal,
  plannedCalls,
  togglePick,
  usageLine,
  type EvalKind,
  type RunSummary,
} from "./eval-runs.ts";

function kind(id: string, extra: Partial<EvalKind> = {}): EvalKind {
  return {
    id,
    group: id.split(".")[0],
    calls_per_case: 1,
    providers: ["local", "mistral"],
    repeat: true,
    limit: true,
    default_limit: null,
    cases: 12,
    loads_local: true,
    ...extra,
  } as EvalKind;
}

const assess = kind("prioritization.assess");
const themes = kind("analysis.themes", { providers: [], calls_per_case: 0, cases: null, repeat: false, limit: false, loads_local: false });
const grounding = kind("analysis.grounding", { providers: [], calls_per_case: 0, repeat: false, limit: false, loads_local: true });

function run(id: number, started_at: string, extra: Partial<RunSummary> = {}): RunSummary {
  return { id, started_at, status: "done", source: "make", usage: {}, seconds: null, ...extra } as RunSummary;
}

test("the kinds keep the catalogue's order within and across groups", () => {
  const groups = groupKinds([kind("analysis.read"), kind("analysis.themes"), assess, kind("stories.draft")]);
  assert.deepEqual(
    groups.map((g) => [g.group, g.kinds.map((k) => k.id)]),
    [
      ["analysis", ["analysis.read", "analysis.themes"]],
      ["prioritization", ["prioritization.assess"]],
      ["stories", ["stories.draft"]],
    ],
  );
});

test("a launch sends only what the kind takes and leaves the defaults out", () => {
  assert.deepEqual(launchBody(assess, { provider: "mistral", repeat: "1", limit: "" }), {
    kind: "prioritization.assess",
    provider: "mistral",
  });
  assert.deepEqual(launchBody(assess, { provider: "local", repeat: "3", limit: "4" }), {
    kind: "prioritization.assess",
    provider: "local",
    repeat: 3,
    limit: 4,
  });
  assert.deepEqual(launchBody(themes, { provider: null, repeat: "5", limit: "2" }), { kind: "analysis.themes" });
  assert.deepEqual(launchBody(kind("analysis.read"), { provider: "local", repeat: "1", limit: "all" }), {
    kind: "analysis.read",
    provider: "local",
    limit: "all",
  });
  assert.deepEqual(launchBody(assess, { provider: null, repeat: "1", limit: "" }), { error: "Choose a provider." });
  assert.match(String((launchBody(assess, { provider: "local", repeat: "11", limit: "" }) as { error: string }).error), /1 to 10/);
  assert.match(String((launchBody(assess, { provider: "local", repeat: "1", limit: "x" }) as { error: string }).error), /all/);
});

test("the planned calls are cases × calls per case × rounds, the live-data kinds left to their cost line", () => {
  assert.equal(plannedCalls(assess, { kind: assess.id, repeat: 3, limit: 4 }), 12);
  assert.equal(plannedCalls(assess, { kind: assess.id, limit: 40 }), 12);
  assert.equal(plannedCalls(kind("stories.draft", { calls_per_case: 2 }), { kind: "stories.draft" }), 24);
  assert.equal(plannedCalls(kind("analysis.read", { cases: 273, default_limit: 40 }), { kind: "analysis.read" }), 40);
  assert.equal(plannedCalls(kind("analysis.read", { cases: 273, default_limit: 40 }), { kind: "analysis.read", limit: "all" }), 273);
  assert.equal(plannedCalls(themes, { kind: themes.id }), 0);
  assert.equal(plannedCalls(kind("match.v2", { cases: null }), { kind: "match.v2" }), null);
});

test("only a launch on the self-hosted server waits for it, Mistral never", () => {
  const busy = { jobs: ["run analyze #12"], refusal: "The self-hosted server is busy: run analyze #12." };
  assert.equal(localRefusal(assess, "local", busy), busy.refusal);
  assert.equal(localRefusal(assess, "mistral", busy), null);
  assert.equal(localRefusal(grounding, null, busy), busy.refusal);
  assert.equal(localRefusal(themes, null, busy), null);
  assert.equal(localRefusal(assess, "local", { jobs: [], refusal: null }), null);
});

test("headlines read as percent, ratios with their count, deltas in points", () => {
  assert.equal(formatValue(0.875, "rate"), "87.5 %");
  assert.equal(formatValue(0.75, "ratio", [9, 12]), "75.0 % (9/12)");
  assert.equal(formatValue(25, "number"), "25");
  assert.equal(formatValue(null, "rate"), "–");
  assert.equal(formatDelta(0.125, "rate"), "+12.5 pts");
  assert.equal(formatDelta(-0.05, "ratio"), "−5.0 pts");
  assert.equal(formatDelta(0, "number"), "±0");
  assert.equal(usageLine({ usage: { calls: 12 }, seconds: 41.2 }), "12 calls · 41 s");
  assert.equal(usageLine({ usage: {}, seconds: 600 }), "10.0 min");
});

test("two picks compare in time order, a third drops the oldest pick; only a console run stops here", () => {
  const runs = [run(3, "2026-12-08T10:00:00Z"), run(1, "2026-12-06T10:00:00Z"), run(2, "2026-12-07T10:00:00Z")];
  assert.deepEqual(togglePick(togglePick(togglePick([], 3), 1), 2), [1, 2]);
  assert.deepEqual(togglePick([1, 2], 1), [2]);
  assert.deepEqual(comparePair([3, 1], runs), { before: 1, after: 3 });
  assert.equal(comparePair([3], runs), null);
  assert.ok(canStop({ status: "running", source: "console" }));
  assert.ok(!canStop({ status: "running", source: "make" }));
  assert.ok(!canStop({ status: "done", source: "console" }));
});
