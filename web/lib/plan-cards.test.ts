// Priorisation « Cartes » (lib/plan-cards.ts): which column a feature stands in, a drop's one change, the heads'
// numbers as the API gives them. `node --test` strips the types; no network, no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import type { BugItem, FeatureItem, MoveView } from "./plan.ts";
import {
  bugCardColumns,
  cardColumnOf,
  cardColumns,
  cardHeads,
  cardSize,
  columnWidth,
  dropChange,
  dropVerdict,
  modelCeiling,
  SCROLL_COLUMN,
  type CardEntry,
} from "./plan-cards.ts";
import { planRows } from "./plan-rows.ts";

type Category = "must" | "should" | "could" | "wont";

/** A feature with only what the columns read; the rest is cast away. */
function feature(id: number, category: Category, next: boolean, extra: Partial<FeatureItem> = {}): FeatureItem {
  return {
    position: id,
    request_id: id,
    key: `REQ-${id}`,
    next_sprint: next,
    impact: { level: "high" },
    effort: { points: 5 },
    moscow: { proposed: category === "wont" ? "could" : category, model_proposed: category === "wont" ? "could" : category, category },
    override: null,
    judged_on_current_needs: true,
    ...extra,
  } as unknown as FeatureItem;
}

function move(id: number, before: number | null, after: number | null, from: Category, to: Category | null, crossed: MoveView["crossed"] = null): MoveView {
  return {
    request_id: id,
    key: `REQ-${id}`,
    title: "t",
    before_position: before,
    after_position: after,
    before_category: before === null ? null : from,
    after_category: to,
    crossed,
  };
}

// Board 1: three above the line, two more in the horizon, two in Won't.
const PLAN = [
  feature(1, "must", true),
  feature(2, "must", true),
  feature(3, "must", true),
  feature(4, "must", false),
  feature(5, "should", false),
  feature(6, "wont", false),
  feature(7, "wont", false),
];
const keys = (entries: CardEntry[]) => entries.map((e) => (e.kind === "card" ? e.row.item.key : `ghost:${e.key}`));

test("a feature's column: above code's line « next », Won't « wont », the rest of the horizon « then »", () => {
  assert.equal(cardColumnOf(PLAN[0]), "next");
  assert.equal(cardColumnOf(PLAN[3]), "then");
  assert.equal(cardColumnOf(PLAN[5]), "wont");
  // A Won't the PO pinned in stays above the line: next.
  assert.equal(cardColumnOf(feature(8, "wont", true)), "next");
});

test("under a what-if the column follows code's preview: its crossing, then its category after", () => {
  assert.equal(cardColumnOf(PLAN[3], move(4, 4, 2, "must", "must", "into_next_sprint")), "next");
  assert.equal(cardColumnOf(PLAN[2], move(3, 3, 4, "must", "must", "out_of_next_sprint")), "then");
  assert.equal(cardColumnOf(PLAN[4], move(5, 5, 6, "should", "wont")), "wont");
  assert.equal(cardColumnOf(PLAN[4], move(5, 5, null, "should", null)), "wont", "out of the plan: Won't");
  assert.equal(cardColumnOf(PLAN[5], move(6, 6, 5, "wont", "could")), "then");
  // A move that does not cross keeps the side of the line it had.
  assert.equal(cardColumnOf(PLAN[1], move(2, 2, 3, "must", "must")), "next");
});

test("the columns keep the rows' order, never sorted; no ghost without a what-if", () => {
  const columns = cardColumns(planRows(PLAN, new Map()), new Map());
  assert.deepEqual(keys(columns.next), ["REQ-1", "REQ-2", "REQ-3"]);
  assert.deepEqual(keys(columns.then), ["REQ-4", "REQ-5"]);
  assert.deepEqual(keys(columns.wont), ["REQ-6", "REQ-7"]);
});

test("board 3: REQ-4 enters the sprint, REQ-3 leaves it; each leaves a ghost at its former place", () => {
  const moves = new Map([
    [4, move(4, 4, 2, "must", "must", "into_next_sprint")],
    [2, move(2, 2, 3, "must", "must")],
    [3, move(3, 3, 4, "must", "must", "out_of_next_sprint")],
  ]);
  const columns = cardColumns(planRows(PLAN, moves), moves);
  assert.deepEqual(keys(columns.next), ["REQ-1", "REQ-4", "REQ-2", "ghost:REQ-3"]);
  assert.deepEqual(keys(columns.then), ["REQ-3", "ghost:REQ-4", "REQ-5"]);
  const ghost = columns.next.find((e) => e.kind === "ghost");
  assert.deepEqual(ghost, { kind: "ghost", requestId: 3, key: "REQ-3", position: 3 });
});

test("the heads' numbers are the API's as given: the line's budget, the horizon's sprints, the counts", () => {
  const columns = cardColumns(planRows(PLAN, new Map()), new Map());
  const heads = cardHeads(columns, { sprints: 3, next_sprint_points: 32 });
  assert.deepEqual(heads, {
    next: { count: 3, budget: 32 },
    then: { count: 2, sprints: { from: 2, to: 3 } },
    wont: { count: 2 },
  });
  assert.equal(cardHeads(columns, { sprints: 1, next_sprint_points: 32 }).then.sprints, null, "one sprint: no « sprints 2 à n »");
  assert.equal(cardHeads(columns, { sprints: 4, next_sprint_points: 27.5 }).next.budget, 27.5, "never rounded here");
});

test("a ghost is not counted as a card", () => {
  const moves = new Map([[3, move(3, 3, 4, "must", "must", "out_of_next_sprint")]]);
  const heads = cardHeads(cardColumns(planRows(PLAN, moves), moves), { sprints: 3, next_sprint_points: 32 });
  assert.equal(heads.next.count, 2);
  assert.equal(heads.then.count, 3);
});

test("a drop's one change: next → pin in, next → then → pin out, wont → Won't ceiling, back from it → the model's", () => {
  const item = PLAN[3];
  assert.deepEqual(dropChange(item, "then", "next"), { sprint: "in" });
  assert.deepEqual(dropChange(item, "wont", "next"), { sprint: "in" });
  assert.deepEqual(dropChange(item, "next", "then"), { sprint: "out" });
  assert.deepEqual(dropChange(item, "next", "wont"), { moscow: "wont" });
  assert.deepEqual(dropChange(item, "then", "wont"), { moscow: "wont" });
  assert.deepEqual(dropChange(feature(9, "wont", false, { moscow: { proposed: "wont", model_proposed: "should", category: "wont" } as FeatureItem["moscow"] }), "wont", "then"), {
    moscow: "should",
  });
  assert.equal(dropChange(item, "then", "then"), null, "a drop never sets a rank");
});

test("the model's ceiling: its own, or Must when it failed twice", () => {
  assert.equal(modelCeiling({ moscow: { model_proposed: "could" } as FeatureItem["moscow"] }), "could");
  assert.equal(modelCeiling({ moscow: { model_proposed: null } as FeatureItem["moscow"] }), "must");
});

test("a column refuses a drop that changes nothing, or a new request when the simulation is full", () => {
  const room = { full: false, has: false };
  assert.equal(dropVerdict(PLAN[3], "then", "next", room), true);
  // Left out by the capacity, its ceiling already the model's: « Ensuite » gives it nothing.
  assert.equal(dropVerdict(PLAN[5], "wont", "then", room), "unchanged");
  // The PO set Won't: back to the model's ceiling is a change.
  const set = feature(10, "wont", false, {
    moscow: { proposed: "wont", model_proposed: "should", category: "wont" } as FeatureItem["moscow"],
    override: { impact_level: null, effort_points: null, moscow: "wont", note: null },
  });
  assert.equal(dropVerdict(set, "wont", "then", room), true);
  // Already pinned in: pinning it in again changes nothing.
  const pinned = feature(11, "must", false, { override: { impact_level: null, effort_points: null, moscow: null, sprint: "in", note: null } });
  assert.equal(dropVerdict(pinned, "then", "next", room), "unchanged");
  assert.equal(dropVerdict(PLAN[3], "then", "next", { full: true, has: false }), "full");
  assert.equal(dropVerdict(PLAN[3], "then", "next", { full: true, has: true }), true, "already in the simulation");
});

test("card sizes: comfortable from 250 px, compact narrower and always in « Pas cet horizon »", () => {
  assert.equal(cardSize("next", 327), "comfortable");
  assert.equal(cardSize("then", 250), "comfortable");
  assert.equal(cardSize("then", 240), "compact");
  assert.equal(cardSize("wont", 327), "compact");
  assert.equal(cardSize("next", null), "comfortable");
});

test("column widths: three shares of the board, a fixed scrolling width under it", () => {
  assert.equal(columnWidth(null, 3), null);
  assert.equal(columnWidth(1030, 3), 327);
  assert.equal(columnWidth(870, 3), 274);
  assert.equal(columnWidth(614, 3), SCROLL_COLUMN);
});

test("the bugs in cards: by the severity that counts, code's order inside each column", () => {
  const bug = (id: number, severity: "S1" | "S2" | "S3") => ({ request_id: id, severity }) as BugItem;
  const columns = bugCardColumns([bug(1, "S1"), bug(2, "S3"), bug(3, "S1"), bug(4, "S2")]);
  assert.deepEqual(columns.S1.map((b) => b.request_id), [1, 3]);
  assert.deepEqual(columns.S2.map((b) => b.request_id), [4]);
  assert.deepEqual(columns.S3.map((b) => b.request_id), [2]);
});
