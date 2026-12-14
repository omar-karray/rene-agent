// The Stories screen's pure helpers (lib/stories.ts): states, the review list (views, « Pour vous » groups, board,
// layout, filters, row facts), the check strip, batch progress, edited fields.
import assert from "node:assert/strict";
import { test } from "node:test";
import type { SheetListItem } from "./bugs.ts";
import type { InvestCriterion, StoryListItem, UserStory } from "./product.ts";
import {
  NO_REVIEW_FILTERS,
  applyFilters,
  batchProgress,
  batchRunning,
  boardColumns,
  checkStrip,
  editedFields,
  filterChips,
  filterFacets,
  inView,
  landingView,
  parseStoryLayout,
  reviewItems,
  reviewState,
  rowFacts,
  stateOf,
  storyCommand,
  storyState,
  viewCounts,
  viewGroups,
  viewOf,
  withoutChip,
  type ReviewItem,
} from "./stories.ts";

function row(id: number, extra: Partial<StoryListItem> = {}): StoryListItem {
  return { story_id: id, status: "draft", waiting: false, push_error: null, batch_run_id: null, ...extra } as StoryListItem;
}

const story: UserStory = {
  title: "Exporter les factures",
  as_a: "comptable",
  i_want: "exporter",
  so_that: "clôturer",
  acceptance_criteria: [{ given: "a", when: "b", then: "c" }],
  out_of_scope: [],
  dependencies: [],
  open_questions: [],
} as unknown as UserStory;

test("storyState: waiting first, then an approved story whose push failed, else its status", () => {
  assert.equal(storyState({ status: "draft", waiting: true }), "waiting");
  assert.equal(storyState({ status: "approved", push_error: "502" }), "push_failed");
  assert.equal(storyState({ status: "approved", push_error: null }), "approved");
  assert.equal(storyState({ status: "pushed" }), "pushed");
  assert.equal(storyState({ status: "set_aside" }), "set_aside");
});

test("storyState: a deleted story reads deleted, whatever its status (rev 2, ADR-114)", () => {
  const at = "2026-12-11T09:00:00+01:00";
  assert.equal(storyState({ status: "draft", waiting: true, deleted_at: at }), "deleted");
  assert.equal(storyState({ status: "set_aside", deleted_at: at }), "deleted");
  assert.equal(storyState({ status: "draft", deleted_at: null }), "draft");
});

test("batchProgress counts drafted and failed, never past the N asked; skips do not count", () => {
  assert.deepEqual(batchProgress({ drafted: 2, failed: 1, requested: 5 }), { done: 3, total: 5 });
  assert.deepEqual(batchProgress({ drafted: 5, failed: 1, requested: 5 }), { done: 5, total: 5 });
  assert.equal(batchRunning({ status: "running" }), true);
  assert.equal(batchRunning({ status: "done" }), false);
  assert.equal(batchRunning(null), false);
});

test("editedFields marks the fields that differ from the draft, lists compared whole", () => {
  assert.deepEqual([...editedFields(story, { ...story })], []);
  const edits = { ...story, title: "Exporter les factures en CSV", acceptance_criteria: [{ given: "a", when: "b", then: "d" }] };
  assert.deepEqual([...editedFields(story, edits)].sort(), ["acceptance_criteria", "title"]);
});

// ── The review list (rev 2) ──────────────────────────────────────────────────────────────────────────

function storyItem(id: number, extra: Partial<StoryListItem> = {}): ReviewItem {
  return { kind: "story", row: { ...row(id), request_id: 200 + id, title: `Story ${id}`, points: null, invest_passed: null, ...extra } };
}

function sheet(id: number, extra: Partial<SheetListItem> = {}): ReviewItem {
  const base: SheetListItem = { sheet_id: id, request_id: 300 + id, title: `Bug ${id}`, status: "draft", waiting: false, accounts: 0 };
  return { kind: "bug", row: { ...base, ...extra } };
}

const waiting = storyItem(1, { waiting: true });
const drafting = storyItem(2);
const failed = storyItem(3, { status: "approved", push_error: "502" });
const sent = storyItem(4, { status: "pushed" });
const aside = storyItem(5, { status: "set_aside" });
const bugWaiting = sheet(6, { waiting: true });
const bugFixed = sheet(7, { status: "pushed", life: { stage: "fixed", fixed_at: null, new_reports: 0, accounts: ["ACC-1"] } });
const bugReopened = sheet(8, { status: "pushed", life: { stage: "reopened", fixed_at: null, new_reports: 2, accounts: [] } });
const ALL = [waiting, drafting, failed, sent, aside, bugWaiting, bugFixed, bugReopened];

test("reviewState: a waiting draft, a draft René writes now, a failed send, a sent bug's life", () => {
  assert.deepEqual(ALL.map(reviewState), ["waiting", "drafting", "push_failed", "sent", "set_aside", "waiting", "fixed", "reopened"]);
  assert.equal(reviewState(storyItem(9, { status: "approved", push_error: null })), "approved");
});

test("viewOf: « Pour vous » holds what waits for the PO and what must be sent again; a fixed or reopened bug is sent", () => {
  assert.deepEqual(ALL.map(viewOf), ["forYou", "forYou", "forYou", "sent", "set_aside", "forYou", "sent", "sent"]);
  assert.deepEqual(viewCounts(ALL), { forYou: 4, sent: 3, set_aside: 1, all: 8 });
});

test("viewGroups: « Pour vous » in its order (drafting, waiting, resend), empty groups out; other views one group", () => {
  const groups = viewGroups(ALL, "forYou").map((g) => [g.group, g.items.map((i) => i.row.title)]);
  assert.deepEqual(groups, [
    ["drafting", ["Story 2"]],
    ["waiting", ["Story 1", "Bug 6"]],
    ["resend", ["Story 3"]],
  ]);
  assert.deepEqual(viewGroups([waiting], "forYou").map((g) => g.group), ["waiting"]);
  assert.deepEqual(viewGroups(ALL, "sent").map((g) => [g.group, g.items.length]), [[null, 3]]);
  assert.deepEqual(viewGroups([], "set_aside"), []);
});

test("« De côté » lists the set-aside bug sheets beside the stories (ADR-127, the stories' rule)", () => {
  const bugAside = sheet(9, { status: "set_aside" }); // kept, waiting for « Reprendre », not for a decision
  assert.equal(reviewState(bugAside), "set_aside");
  assert.deepEqual(inView([...ALL, bugAside], "set_aside").map((i) => i.row.title), ["Story 5", "Bug 9"]);
  assert.deepEqual(boardColumns([aside, bugAside]).set_aside.map((i) => i.row.title), ["Story 5", "Bug 9"]);
  assert.equal(viewCounts([...ALL, bugAside]).set_aside, 2);
});

test("landingView: « Pour vous » while something waits there, else « Toutes »", () => {
  assert.equal(landingView(ALL), "forYou");
  assert.equal(landingView([sent, aside]), "all");
});

test("reviewItems: stories and sheets in one list, newest drafted first, then by id", () => {
  const a = { ...row(1), drafted_at: "2026-12-12T09:00:00Z" } as StoryListItem;
  const b = { ...row(2), drafted_at: "2026-12-12T08:00:00Z" } as StoryListItem;
  const s: SheetListItem = { sheet_id: 3, request_id: 9, title: "x", status: "draft", waiting: true, accounts: 0, drafted_at: "2026-12-12T08:30:00Z" };
  assert.deepEqual(reviewItems([b, a], [s]).map((i) => i.kind + (i.kind === "story" ? i.row.story_id : i.row.sheet_id)), [
    "story1",
    "bug3",
    "story2",
  ]);
});

test("boardColumns: a draft René writes waits with the others; a fixed or reopened bug stays with the sent", () => {
  const columns = boardColumns(ALL);
  assert.deepEqual(columns.waiting.map((i) => i.row.title), ["Story 1", "Story 2", "Bug 6"]);
  assert.deepEqual(columns.resend.map((i) => i.row.title), ["Story 3"]);
  assert.deepEqual(columns.sent.map((i) => i.row.title), ["Story 4", "Bug 7", "Bug 8"]);
  assert.deepEqual(columns.set_aside.map((i) => i.row.title), ["Story 5"]);
});

test("parseStoryLayout: the list unless the board was stored; anything else falls back", () => {
  assert.equal(parseStoryLayout(null), "list");
  assert.equal(parseStoryLayout(JSON.stringify("board")), "board");
  assert.equal(parseStoryLayout(JSON.stringify("kanban")), "list");
  assert.equal(parseStoryLayout("{broken"), "list");
});

test("applyFilters: within a section any value, across sections all; the search reads titles and keys, accents ignored", () => {
  const items = [
    storyItem(1, { invest_passed: false, batch_run_id: 412, request_title: "Écran de planning" }),
    storyItem(2, { split_suggested: true }),
    sheet(3),
  ];
  const ids = (filters: Partial<typeof NO_REVIEW_FILTERS>) =>
    applyFilters(items, { ...NO_REVIEW_FILTERS, ...filters }).map((i) => i.row.title);
  assert.deepEqual(ids({ kinds: ["bug"] }), ["Bug 3"]);
  assert.deepEqual(ids({ checks: ["invest_review", "split"] }), ["Story 1", "Story 2"]);
  assert.deepEqual(ids({ checks: ["split"], kinds: ["story", "bug"] }), ["Story 2"]);
  assert.deepEqual(ids({ batches: ["alone"] }), ["Story 2", "Bug 3"]);
  assert.deepEqual(ids({ batches: [412] }), ["Story 1"]);
  assert.deepEqual(ids({ requests: [303] }), ["Bug 3"]);
  assert.deepEqual(ids({ q: "ecran" }), ["Story 1"]);
  assert.deepEqual(ids({ q: "us-2" }), ["Story 2"]);
  assert.deepEqual(ids({ q: "REQ-303" }), ["Bug 3"]);
});

test("filterFacets: each value's count; requests and batches newest first, « une à une » last", () => {
  const facets = filterFacets([storyItem(1, { invest_passed: false, batch_run_id: 412 }), storyItem(2, { batch_run_id: 430 }), storyItem(3), sheet(4)]);
  assert.deepEqual(facets.kinds, { story: 3, bug: 1 });
  assert.deepEqual(facets.checks, { invest_review: 1, split: 0 });
  assert.deepEqual(facets.requests.map((r) => [r.id, r.n]), [[304, 1], [203, 1], [202, 1], [201, 1]]);
  assert.deepEqual(facets.batches, [{ batch: 430, n: 1 }, { batch: 412, n: 1 }, { batch: "alone", n: 2 }]);
});

test("filterChips and withoutChip: one chip per value, each removable alone", () => {
  const filters = { ...NO_REVIEW_FILTERS, kinds: ["bug" as const], batches: [412, "alone" as const] };
  const chips = filterChips(filters);
  assert.deepEqual(chips, [
    { field: "kind", value: "bug" },
    { field: "batch", value: 412 },
    { field: "batch", value: "alone" },
  ]);
  assert.deepEqual(withoutChip(filters, chips[1]!).batches, ["alone"]);
});

test("rowFacts: a story's points, INVEST and batch; a sheet's priority and accounts, then its life once sent", () => {
  assert.deepEqual(rowFacts(storyItem(1, { points: 13, invest_passed: false, batch_run_id: 412 })), [
    { kind: "points", n: 13 },
    { kind: "invest", passed: false },
    { kind: "batch", run: 412 },
  ]);
  assert.deepEqual(rowFacts(storyItem(2, { status: "pushed", points: 5, invest_passed: true })), [{ kind: "points", n: 5 }]);
  assert.deepEqual(rowFacts(storyItem(3, { status: "approved", push_error: "502", points: 3 }))[0], { kind: "pushFailed" });
  assert.deepEqual(rowFacts(sheet(4, { severity: "S2", severity_po: "S1", accounts: 3 })), [
    { kind: "priority", severity: "S1" },
    { kind: "accounts", n: 3 },
  ]);
  assert.deepEqual(rowFacts(bugFixed), [{ kind: "toTell", n: 1 }]);
  assert.deepEqual(rowFacts(bugReopened), [{ kind: "newReports", n: 2 }]);
});

test("checkStrip: only fragile and KO criteria open, KO first; the OK ones fold", () => {
  const c = (key: InvestCriterion["key"], level: InvestCriterion["level"]): InvestCriterion => ({ key, level, reason: "r", fix: null });
  const strip = checkStrip([c("independent", "ok"), c("estimable", "fragile"), c("small", "ko"), c("testable", "ok")]);
  assert.deepEqual(strip.open.map((x) => x.key), ["small", "estimable"]);
  assert.deepEqual(strip.ok.map((x) => x.key), ["independent", "testable"]);
  assert.deepEqual(checkStrip([c("independent", "ok")]).open, []);
});

test("storyCommand: René's Story skill, on an item when one is named", () => {
  assert.equal(storyCommand(), "/story");
  assert.equal(storyCommand("US-30"), "/story US-30");
  assert.equal(storyCommand("REQ-317"), "/story REQ-317"); // the request panel's « Rédiger la story », composed in place
});

test("a story or sheet read whole has the state its row has", () => {
  assert.equal(stateOf({ status: "draft", waiting: true }), "waiting");
  assert.equal(stateOf({ status: "draft", waiting: false }), "drafting");
  assert.equal(stateOf({ status: "approved", waiting: false, push_error: "503" }), "push_failed");
  assert.equal(stateOf({ status: "pushed", waiting: false, life: { stage: "reopened" } }), "reopened");
  assert.equal(stateOf({ status: "pushed", waiting: false, life: null }), "sent");
});
