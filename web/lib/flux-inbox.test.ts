// Flux as the PO's inbox (lib/flux-inbox.ts): the chips, the row's René mark, the demo clock's relative time, the
// keyboard's cursor and selection, the stored layout.
import assert from "node:assert/strict";
import { test } from "node:test";
import type { FeedFilters, FeedItem, FeedNeed } from "./flux";
import {
  DEFAULT_PREFS,
  agoOf,
  batches,
  chipsOf,
  clearFilters,
  extendSelection,
  isNarrowed,
  isReadingNow,
  looseRequests,
  moveCursor,
  NEED_CHIPS_MAX,
  needChipState,
  needChips,
  parseInboxPrefs,
  rowOf,
  rowMark,
  selectionState,
  toAnalyse,
  toggleChecked,
  toggled,
  toggledSide,
  withoutChip,
} from "./flux-inbox.ts";

const NONE: FeedFilters = {
  view: "all",
  q: "",
  channels: [],
  kinds: [],
  analysis: [],
  segments: [],
  days: null,
  linked: null,
  inPlane: null,
  s1: false,
  backlogItem: null,
};

type Row = Pick<FeedItem, "id" | "reading" | "status" | "claimed_by">;
const row = (id: number, analysed: boolean, status: FeedItem["status"], claimed_by: string | null = null): Row => ({
  id,
  status,
  claimed_by,
  reading: { analysed } as FeedItem["reading"],
});

test("every applied filter is one chip, in the menu's order, and each comes off alone", () => {
  const f: FeedFilters = { ...NONE, channels: ["email"], analysis: ["pending"], kinds: ["mixed"], days: 30, linked: false, s1: true };
  const chips = chipsOf(f);
  assert.deepEqual(
    chips.map((c) => c.field),
    ["analysis", "channel", "kind", "period", "linked", "s1"],
  );
  for (const chip of chips) assert.equal(chipsOf(withoutChip(f, chip)).length, chips.length - 1, chip.field);
  assert.deepEqual(withoutChip(f, { field: "channel", value: "email" }).channels, []);
});

test("the search narrows the feed, the view does not; clearing keeps the view", () => {
  assert.equal(isNarrowed({ ...NONE, view: "to_read" }), false);
  assert.equal(isNarrowed({ ...NONE, q: " gantt " }), true);
  const cleared = clearFilters({ ...NONE, view: "flagged", q: "x", channels: ["intake"], inPlane: true });
  assert.deepEqual(cleared, { ...NONE, view: "flagged" });
});

test("a checkbox toggles one value; a yes/no pair keeps one side at most", () => {
  assert.deepEqual(toggled(["email"], "intake"), ["email", "intake"]);
  assert.deepEqual(toggled(["email", "intake"], "email"), ["intake"]);
  assert.equal(toggledSide(null, true), true);
  assert.equal(toggledSide(true, false), false);
  assert.equal(toggledSide(false, false), null);
});

test("René's mark on a row follows the panel's order: out, claimed, not read, to decide, partial, analysed", () => {
  assert.equal(rowMark(row(1, false, "new"), false), "unread");
  assert.equal(rowMark(row(1, true, "new"), false), "to_decide");
  assert.equal(rowMark(row(1, true, "partial"), false), "partial");
  assert.equal(rowMark(row(1, true, "analysed"), false), "done");
  assert.equal(rowMark(row(1, true, "excluded", "ines"), false), "out"); // out wins over a claim
  assert.equal(rowMark(row(1, false, "new", "ines"), false), "claimed");
  assert.equal(rowMark(row(1, true, "analysed"), true), "live");
});

test("René reads a row now when the chat's step is on it, or a run runs while it is unread", () => {
  assert.equal(isReadingNow(row(7, true, "analysed"), 7, false), true);
  assert.equal(isReadingNow(row(7, false, "new"), null, true), true);
  assert.equal(isReadingNow(row(7, true, "analysed"), null, true), false);
  assert.equal(isReadingNow(row(7, false, "new"), 8, false), false);
});

test("times count from the demo clock: minutes, hours the same day, yesterday, then the date", () => {
  const now = new Date(2026, 11, 4, 9, 0);
  assert.deepEqual(agoOf(new Date(2026, 11, 4, 8, 48), now), { unit: "minutes", n: 12 });
  assert.deepEqual(agoOf(new Date(2026, 11, 4, 9, 0, 20), now), { unit: "minutes", n: 1 }); // never « 0 min »
  assert.deepEqual(agoOf(new Date(2026, 11, 4, 6, 30), now), { unit: "hours", n: 2 });
  assert.deepEqual(agoOf(new Date(2026, 11, 3, 23, 30), now), { unit: "yesterday" });
  assert.deepEqual(agoOf(new Date(2026, 11, 1, 10, 0), now), { unit: "date" });
});

test("« Envoyer à l'analyse » sends only what still waits on the analysis", () => {
  const rows = [row(1, false, "new"), row(2, true, "partial"), row(3, true, "analysed"), row(4, true, "excluded")];
  assert.deepEqual(toAnalyse(rows), [1, 2]);
});

test("the seen marks go a hundred at a time", () => {
  const ids = Array.from({ length: 230 }, (_, i) => i + 1);
  assert.deepEqual(batches(ids).map((b) => b.length), [100, 100, 30]);
  assert.deepEqual(batches([]), []);
});

test("j and k move the cursor, from the first row, and stop at both ends", () => {
  const ids = [10, 11, 12];
  assert.equal(moveCursor(ids, null, 1), 10);
  assert.equal(moveCursor(ids, 10, 1), 11);
  assert.equal(moveCursor(ids, 12, 1), 12);
  assert.equal(moveCursor(ids, 10, -1), 10); // k on the first does nothing
  assert.equal(moveCursor(ids, 99, -1), 10); // a cursor on a row gone: back to the first
  assert.equal(moveCursor([], 10, 1), null);
});

test("x checks and unchecks; Shift+j checks the row and the next one", () => {
  assert.deepEqual([...toggleChecked(new Set([1]), 2)], [1, 2]);
  assert.deepEqual([...toggleChecked(new Set([1, 2]), 1)], [2]);
  const ext = extendSelection([10, 11, 12], new Set(), 10, 1);
  assert.deepEqual([...ext.checked].sort(), [10, 11]);
  assert.equal(ext.cursor, 11);
  assert.equal(selectionState([10, 11, 12], new Set()), "none");
  assert.equal(selectionState([10, 11, 12], new Set([11])), "some");
  assert.equal(selectionState([10, 11, 12], new Set([10, 11, 12])), "all");
});

test("the layout read back defaults to the view bar and comfortable rows, field by field", () => {
  for (const raw of [null, "", "{", "[]", "42"]) assert.deepEqual(parseInboxPrefs(raw), DEFAULT_PREFS, String(raw));
  assert.deepEqual(parseInboxPrefs(JSON.stringify({ layout: "rail", density: "compact" })), { layout: "rail", density: "compact" });
  assert.deepEqual(parseInboxPrefs(JSON.stringify({ layout: "grid", density: "compact" })), { layout: "bar", density: "compact" });
});

// ── René's line: one chip per need ──────────────────────────────────────────────────────────────────

const REQ_272 = { id: 272, title: "Option de réception", kind: "feature" as const };
const need = (position: number, state: FeedNeed["state"], extra: Partial<FeedNeed> = {}): FeedNeed => ({
  position,
  statement: `Besoin ${position}`,
  state,
  resolution: null,
  request: state === "placed" ? REQ_272 : null,
  ...extra,
});
const read = (needs: FeedNeed[], flagged = false, analysed = true): Pick<FeedItem, "reading" | "requests"> => ({
  reading: { analysed, needs, suspicious_instruction: flagged } as unknown as FeedItem["reading"],
  requests: [REQ_272, { id: 9, title: "Export", kind: "bug" }],
});

test("a need's chip says where it stands; an open need the documentation answers waits on no one", () => {
  assert.equal(needChipState(need(0, "placed")), "placed");
  assert.equal(needChipState(need(0, "open")), "to_decide");
  assert.equal(needChipState(need(0, "open", { resolution: "known_limit" })), "to_decide");
  assert.equal(needChipState(need(0, "open", { resolution: "exists" })), "answered");
  assert.equal(needChipState(need(0, "open", { resolution: "shipped" })), "answered");
  assert.equal(needChipState(need(0, "later")), "later");
  assert.equal(needChipState(need(0, "excluded")), "excluded");
});

test("the chips follow the reading's order, whatever order the needs came in", () => {
  const chips = needChips(read([need(2, "later"), need(0, "placed"), need(1, "open")]));
  assert.deepEqual(
    chips.shown.map((n) => n.position),
    [0, 1, 2],
  );
});

test("one need: one chip and no count; two or more: the count", () => {
  assert.deepEqual(needChips(read([need(0, "open")])), { shown: [need(0, "open")], hidden: [], count: null });
  const two = needChips(read([need(0, "placed"), need(1, "open")]));
  assert.equal(two.shown.length, 2);
  assert.equal(two.count, 2);
});

test("past three chips the rest go behind « +N », in order", () => {
  assert.equal(NEED_CHIPS_MAX, 3);
  const four = needChips(read([need(3, "excluded"), need(0, "placed"), need(1, "open"), need(2, "later")]));
  assert.deepEqual(
    four.shown.map((n) => n.position),
    [0, 1, 2],
  );
  assert.deepEqual(
    four.hidden.map((n) => n.position),
    [3],
  );
  assert.equal(four.count, 4);
  assert.equal(needChips(read([need(0, "open"), need(1, "open"), need(2, "open")])).hidden.length, 0);
});

test("a flagged feedback, or one René has not read, shows no need chip", () => {
  assert.deepEqual(needChips(read([need(0, "placed")], true)), { shown: [], hidden: [], count: null });
  assert.deepEqual(needChips(read([], false, false)), { shown: [], hidden: [], count: null });
  assert.deepEqual(needChips(read([])), { shown: [], hidden: [], count: null });
});

test("a request a need names moves into its chip; the others stay apart, never twice", () => {
  assert.deepEqual(
    looseRequests(read([need(0, "placed"), need(1, "open")])).map((r) => r.id),
    [9],
  );
  assert.deepEqual(
    looseRequests(read([], true)).map((r) => r.id),
    [272, 9],
    "flagged: no need, its requests stay apart",
  );
});

test("the panel's row is read by id from the feed's pages: refetched, it follows; gone from the list, null", () => {
  const row = (id: number, status: FeedItem["status"]): FeedItem => ({ id, status }) as FeedItem;
  const before = [[{ items: [row(1, "new"), row(2, "new")] }, { items: [row(3, "partial")] }]];
  assert.equal(rowOf(before, 3)?.status, "partial");
  // a refetch after « Ranger » (or René's step) replaces the pages: the same id reads the new row
  const after = [[{ items: [row(1, "new"), row(2, "new")] }, { items: [row(3, "analysed")] }]];
  assert.equal(rowOf(after, 3)?.status, "analysed");
  // the filter dropped it, or the list is not read yet: the panel derives its state from its own detail
  assert.equal(rowOf([[{ items: [row(1, "new")] }]], 3), null);
  assert.equal(rowOf([undefined], 3), null);
  assert.equal(rowOf(after, null), null);
});
