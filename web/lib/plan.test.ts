// The plan's pure helpers (lib/plan.ts): grouping, comparing and parsing, never a score. `node --test` strips the
// types; no network, no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  capacityBar,
  changeInputs,
  cutLineAfter,
  draftsOf,
  featureSections,
  hasOverride,
  moveKind,
  movementOf,
  overrideAfter,
  parseEffort,
  pinChoices,
  pinOf,
  placeOf,
  runReport,
  type Draft,
  type FeatureItem,
  type MoveView,
  type PlanView,
} from "./plan.ts";

/** A feature with only what the helpers read; the rest is cast away. */
function feature(id: number, category: "must" | "should" | "could" | "wont", extra: Partial<FeatureItem> = {}): FeatureItem {
  return {
    position: id,
    request_id: id,
    impact: { level: "medium" },
    effort: { points: 5, source: "rene" },
    moscow: { proposed: category, category },
    override: null,
    ...extra,
  } as unknown as FeatureItem;
}

function move(before: number | null, after: number | null): MoveView {
  return {
    request_id: 1,
    key: "REQ-1",
    title: "t",
    before_position: before,
    after_position: after,
    before_category: "must",
    after_category: "should",
  };
}

test("featureSections keeps the API's order and cuts consecutive runs of one category", () => {
  const sections = featureSections([feature(1, "must"), feature(2, "must"), feature(3, "should"), feature(4, "must")]);
  assert.deepEqual(
    sections.map((s) => [s.category, s.items.map((i) => i.request_id)]),
    [
      ["must", [1, 2]],
      ["should", [3]],
      ["must", [4]],
    ],
  );
  assert.deepEqual(featureSections([]), []);
});

test("cutLineAfter draws the line after the cut_line-th feature, never at 0", () => {
  const features = [feature(1, "must"), feature(2, "must"), feature(3, "should")];
  assert.equal(cutLineAfter(features, 1, 2), true);
  assert.equal(cutLineAfter(features, 0, 2), false);
  assert.equal(cutLineAfter(features, 0, 0), false);
});

test("movementOf reads the API's delta: new, up, down, same, or no previous run", () => {
  assert.equal(movementOf({ movement: null }), null);
  assert.deepEqual(movementOf({ movement: { previous_run_id: 7, delta: null } }), { kind: "new" });
  assert.deepEqual(movementOf({ movement: { previous_run_id: 7, delta: 3 } }), { kind: "up", n: 3 });
  assert.deepEqual(movementOf({ movement: { previous_run_id: 7, delta: -2 } }), { kind: "down", n: 2 });
  assert.deepEqual(movementOf({ movement: { previous_run_id: 7, delta: 0 } }), { kind: "same" });
});

test("moveKind: into or out of the plan, up, down, or only the category", () => {
  assert.equal(moveKind(move(null, 3)), "in");
  assert.equal(moveKind(move(3, null)), "out");
  assert.equal(moveKind(move(5, 2)), "up");
  assert.equal(moveKind(move(2, 5)), "down");
  assert.equal(moveKind(move(4, 4)), "category");
});

test("changeInputs drops fields equal to what the plan shows, empty drafts and requests not in the plan", () => {
  const features = [
    feature(1, "must"),
    feature(2, "should", { override: { impact_level: "high", effort_points: null, moscow: null, note: null } }),
  ];
  const drafts = new Map([
    [1, { impact_level: "medium" as const, effort_points: 8 }], // impact unchanged, effort changed
    [2, { impact_level: "high" as const }], // equal to the override: nothing left
    [9, { moscow: "must" as const }], // not in the plan
  ]);
  assert.deepEqual(changeInputs(drafts, features), [{ request_id: 1, effort_points: 8 }]);
});

test("changeInputs carries a tried pin (a card dropped on another column) unless it is the pin the PO holds", () => {
  const pin = (sprint: "in" | "out") => ({ override: { impact_level: null, effort_points: null, moscow: null, sprint, note: null } });
  const features = [feature(1, "must"), feature(2, "must", pin("in")), feature(3, "should", pin("out"))];
  const drafts = new Map<number, Draft>([
    [1, { sprint: "in" }], // no pin now: tried
    [2, { sprint: "in" }], // already pinned in: nothing left
    [3, { sprint: "none" }], // takes the pin away
  ]);
  assert.deepEqual(changeInputs(drafts, features), [
    { request_id: 1, sprint: "in" },
    { request_id: 3, sprint: "none" },
  ]);
  assert.deepEqual(changeInputs(new Map<number, Draft>([[1, { sprint: "none" }]]), features), [], "no pin to take away");
});

test("overrideAfter lays the tried fields over the current override, an empty note keeps the current one", () => {
  const current = { impact_level: "high" as const, effort_points: 3, moscow: null, note: "contrat Q3" };
  assert.deepEqual(overrideAfter(current, { request_id: 1, moscow: "must" }, "  "), {
    impact_level: "high",
    effort_points: 3,
    moscow: "must",
    sprint: null,
    note: "contrat Q3",
  });
  assert.deepEqual(overrideAfter(null, { request_id: 1, effort_points: 2 }, " vu avec l'équipe "), {
    impact_level: null,
    effort_points: 2,
    moscow: null,
    sprint: null,
    note: "vu avec l'équipe",
  });
});

test("overrideAfter keeps the PO's pin unless the change sets it; none takes it away", () => {
  const pinned = { impact_level: null, effort_points: 3, moscow: null, sprint: "in" as const, note: "promis" };
  assert.equal(overrideAfter(pinned, { request_id: 1, moscow: "must" }, "").sprint, "in");
  assert.equal(overrideAfter(pinned, { request_id: 1, sprint: "out" }, "").sprint, "out");
  assert.deepEqual(overrideAfter(pinned, { request_id: 1, sprint: "none" }, ""), {
    impact_level: null,
    effort_points: 3,
    moscow: null,
    sprint: null,
    note: "promis",
  });
});

test("pinOf and pinChoices: never the pin it already holds", () => {
  assert.equal(pinOf(feature(1, "must")), null);
  assert.equal(pinOf(feature(1, "must", { override: { impact_level: null, effort_points: null, moscow: null, sprint: "out", note: null } })), "out");
  assert.deepEqual(pinChoices(null), ["in", "out"]);
  assert.deepEqual(pinChoices("in"), ["out", "none"]);
  assert.deepEqual(pinChoices("out"), ["in", "none"]);
});

test("hasOverride: any of René's values or a note, never the pin alone", () => {
  assert.equal(hasOverride(null), false);
  assert.equal(hasOverride({ impact_level: null, effort_points: null, moscow: null, note: null }), false);
  assert.equal(hasOverride({ impact_level: null, effort_points: null, moscow: null, note: "x" }), true);
  assert.equal(hasOverride({ impact_level: null, effort_points: 4, moscow: null, note: null }), true);
  assert.equal(hasOverride({ impact_level: null, effort_points: null, moscow: null, sprint: "in", note: null }), false);
});

test("parseEffort accepts a French decimal in (0, 100], empty is no value", () => {
  assert.equal(parseEffort(""), null);
  assert.equal(parseEffort("  "), null);
  assert.equal(parseEffort("5,5"), 5.5);
  assert.equal(parseEffort("100"), 100);
  assert.equal(parseEffort("0"), "invalid");
  assert.equal(parseEffort("101"), "invalid");
  assert.equal(parseEffort("abc"), "invalid");
});

test("capacityBar orders Must, Should, Could, free, reserve; drops empty segments; shares clamp to [0, 1]", () => {
  const plan = {
    horizon: { total_points: 100, next_sprint_points: 20 },
    capacity: {
      budgets: [
        { category: "must", points: 30 },
        { category: "should", points: 0 },
        { category: "could", points: 10 },
      ],
      free: 40,
      reserve_points: 20,
    },
  } as unknown as Pick<PlanView, "horizon" | "capacity">;
  const bar = capacityBar(plan);
  assert.deepEqual(
    bar.segments.map((s) => [s.kind, s.points, s.share]),
    [
      ["must", 30, 0.3],
      ["could", 10, 0.1],
      ["free", 40, 0.4],
      ["reserve", 20, 0.2],
    ],
  );
  assert.equal(bar.cutShare, 0.2);
  const empty = capacityBar({ ...plan, horizon: { ...plan.horizon, total_points: 0 } });
  assert.equal(empty.cutShare, 0);
});

test("placeOf finds the lane that holds a request", () => {
  const plan = {
    features: [feature(1, "must")],
    bugs: [{ request_id: 2 }],
    unscored: [{ request_id: 3, reason: "not_judged" }],
  } as unknown as PlanView;
  assert.equal(placeOf(plan, 1)?.lane, "feature");
  assert.equal(placeOf(plan, 2)?.lane, "bug");
  assert.equal(placeOf(plan, 3)?.lane, "unscored");
  assert.equal(placeOf(plan, 4), null);
  assert.equal(placeOf(undefined, 1), null);
});

test("runReport reads the counts defensively", () => {
  assert.equal(runReport(undefined), null);
  assert.equal(runReport({ judged: 3 }), null);
  assert.deepEqual(runReport({ judged: 3, reused: 10, failed: 0 }), {
    judged: 3,
    reused: 10,
    failed: 0,
    stopped: null,
    stopped_limit: null,
  });
  assert.deepEqual(runReport({ judged: 1, reused: 0, failed: 2, stopped: "budget" }), {
    judged: 1,
    reused: 0,
    failed: 2,
    stopped: "budget",
    stopped_limit: null,
  });
  const limit = { provider: "g", label: "G", model: "m", kind: "day", retry_after: null, until: "2026-12-15T08:00:00+00:00" };
  assert.deepEqual(runReport({ judged: 1, reused: 0, failed: 0, stopped: "429", stopped_limit: limit })?.stopped_limit, limit);
});

test("draftsOf turns a what-if into the screen's drafts: only the fields it sets, the pin left out", () => {
  const drafts = draftsOf({
    lens: "croissance_enterprise",
    horizon_sprints: 2,
    changes: [
      { request_id: 7, impact_level: "massive", effort_points: null, moscow: null, sprint: null },
      { request_id: 9, effort_points: 3, moscow: "must" },
      { request_id: 4, sprint: "in" }, // the screen's simulation has no pin field: nothing left to try
    ],
  });
  assert.deepEqual(
    [...drafts],
    [
      [7, { impact_level: "massive" }],
      [9, { effort_points: 3, moscow: "must" }],
    ],
  );
  assert.equal(draftsOf({}).size, 0);
});
