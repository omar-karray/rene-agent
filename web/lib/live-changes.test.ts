import assert from "node:assert/strict";
import { test } from "node:test";
import type { ChangeView, ProposalView } from "./changes";
import type { Heard } from "./heard";
import {
  draftsOfChange,
  draftsOfHeard,
  draftsOfProposal,
  EMPTY_MEMORY,
  flipShifts,
  KEEP_MS,
  listPhases,
  MOUNT_GRACE_MS,
  nextExpiry,
  pickPlay,
  playMode,
  prune,
  remember,
  rewriteView,
  SETTLE_MS,
  sheetKey,
  startRewrite,
  stepRewrite,
  type LiveEntry,
  type Rewrite,
  type TextQuery,
} from "./live-changes.ts";

const DETAIL = { before: "", after: "", subject: null, source: null, destination: null, need: null, needs: null };

function change(over: Partial<ChangeView> = {}): ChangeView {
  return {
    id: 41,
    at: "2026-12-12T10:00:00Z",
    actor: "po",
    via: "screen",
    operation: "rename",
    target: { key: "REQ-272", type: "request", id: 272 },
    before: "Export CSV",
    after: "Exporter les factures en CSV",
    detail: { ...DETAIL, before: "Export CSV", after: "Exporter les factures en CSV" },
    proposal_id: null,
    thread_id: null,
    undoes_id: null,
    undone_by: null,
    undo: { possible: true, refused: null },
    ...over,
  };
}

function proposal(over: Partial<ProposalView> = {}): ProposalView {
  return {
    id: 9,
    status: "applied",
    operation: "rename",
    target: { key: "REQ-272", type: "request", id: 272 },
    before: "Export CSV",
    after: "Exporter les factures en CSV",
    generated: "2026-12-12T09:59:00Z",
    applied: "Exporter les factures en CSV",
    detail: { ...DETAIL },
    annex: null,
    entry_id: 41,
    thread_id: "t1",
    created_at: "2026-12-12T09:59:00Z",
    decided_at: "2026-12-12T10:00:00Z",
    ...over,
  };
}

function heard(over: Partial<Heard> = {}): Heard {
  return {
    id: 700,
    type: "change.applied",
    refs: ["REQ-272"],
    operation: "rename",
    status: null,
    proposed: true,
    planeRef: null,
    kind: "story",
    priority: null,
    detail: null,
    proposalId: 9,
    at: "2026-12-12T10:00:00Z",
    ...over,
  };
}

const query = (over: Partial<TextQuery> = {}): TextQuery => ({
  key: "REQ-272",
  field: "title",
  text: "Exporter les factures en CSV",
  prev: "Export CSV",
  played: new Set(),
  mountedAt: 0,
  ...over,
});

// ── The two sources ───────────────────────────────────────────────────────────────────────────────────

test("a rename the page applied: the title's words, the PO as writer", () => {
  const [d] = draftsOfChange(change());
  assert.deepEqual(d.keys, ["REQ-272"]);
  assert.equal(d.field, "title");
  assert.equal(d.kind, "rewrite");
  assert.equal(d.before, "Export CSV");
  assert.equal(d.after, "Exporter les factures en CSV");
  assert.equal(d.writer, "po");
  assert.equal(d.entryId, 41);
});

test("a proposal applied as René wrote it is his; edited first, the PO's", () => {
  assert.equal(draftsOfProposal(proposal())[0].writer, "rene");
  const edited = draftsOfProposal(proposal({ applied: "Factures en CSV" }))[0];
  assert.equal(edited.writer, "po");
  assert.equal(edited.after, "Factures en CSV");
  assert.deepEqual(draftsOfProposal(proposal({ status: "waiting", applied: null })), []);
});

test("the stream carries no words: the PO's own change, or René's proposal by what the proposal says", () => {
  const own = draftsOfHeard(heard({ proposed: false, proposalId: undefined }))[0];
  assert.equal(own.before, null);
  assert.equal(own.after, null);
  assert.equal(own.writer, "po");
  assert.equal(draftsOfHeard(heard())[0].writer, null, "not known until the proposal is read");
  assert.equal(draftsOfHeard(heard(), proposal())[0].writer, "rene");
  assert.equal(draftsOfHeard(heard(), proposal({ applied: "Autre" }))[0].writer, "po");
  assert.deepEqual(draftsOfHeard(heard({ type: "story.drafted" })), []);
});

test("an undo plays as the words' own provenance, both ways", () => {
  const [page] = draftsOfChange(change({ undoes_id: 40, before: "Exporter les factures en CSV", after: "Export CSV" }));
  assert.equal(page.writer, "shown");
  assert.equal(page.undo, true);
  assert.equal(page.after, "Export CSV");
  assert.equal(draftsOfHeard(heard({ type: "change.undone" }))[0].writer, "shown");
});

test("a merge: the absorbed row leaves, the kept one is touched; its undo brings it back", () => {
  const merge = change({
    operation: "merge",
    detail: {
      ...DETAIL,
      subject: { key: "REQ-35", title: "B" },
      destination: { key: "REQ-34", title: "A" },
    },
  });
  const [gone, kept] = draftsOfChange(merge);
  assert.deepEqual([gone.kind, gone.keys[0]], ["removed", "REQ-35"]);
  assert.deepEqual([kept.kind, kept.keys[0]], ["touched", "REQ-34"]);
  const [back] = draftsOfChange({ ...merge, undoes_id: 3 });
  assert.deepEqual([back.kind, back.keys[0], back.field], ["added", "REQ-35", "title"]);
});

test("a new request comes in, its title typed from nothing", () => {
  const [d] = draftsOfProposal(
    proposal({
      operation: "create",
      target: { key: "REQ-300", type: "request", id: 300 },
      applied: null,
      after: "Relances automatiques",
      detail: { ...DETAIL, subject: { key: "REQ-300", title: "Relances automatiques" } },
    }),
  );
  assert.deepEqual([d.kind, d.keys[0], d.before, d.after], ["added", "REQ-300", "", "Relances automatiques"]);
});

test("a need's place names the need and its feedback (Flux's chip knows only the feedback)", () => {
  const drafts = draftsOfHeard(
    heard({ operation: "release", refs: ["BES-7", "REQ-34"], detail: { need_feedback: "FB-382", source: "REQ-34" } }),
  );
  const chip = drafts.find((d) => d.field === "placement");
  assert.deepEqual(chip?.keys, ["BES-7", "FB-382"]);
  assert.ok(drafts.some((d) => d.keys[0] === "REQ-34" && d.kind === "touched"));
});

test("a priority change moves a row", () => {
  assert.equal(draftsOfChange(change({ operation: "reprioritize" }))[0].kind, "moved");
});

// ── The memory ────────────────────────────────────────────────────────────────────────────────────────

test("the same change from both sources is held once, its id kept, its missing words filled", () => {
  const streamFirst = remember(EMPTY_MEMORY, draftsOfHeard(heard()), "stream", 1000);
  const id = streamFirst.entries[0].id;
  const both = remember(streamFirst, draftsOfProposal(proposal()), "page", 1100);
  assert.equal(both.entries.length, 1);
  assert.equal(both.entries[0].id, id, "a text that played it does not play it again");
  assert.equal(both.entries[0].after, "Exporter les factures en CSV");
  assert.equal(both.entries[0].writer, "rene");

  const pageFirst = remember(EMPTY_MEMORY, draftsOfChange(change()), "page", 1000);
  const again = remember(pageFirst, draftsOfHeard(heard({ proposed: false })), "stream", 1200);
  assert.equal(again.entries.length, 1);
  assert.equal(again.entries[0].heard, true);
  assert.equal(again.entries[0].after, "Exporter les factures en CSV", "the page's words stay");
});

test("two renames in a row are two changes; a third stream copy is a new one", () => {
  let m = remember(EMPTY_MEMORY, draftsOfChange(change({ id: 41 })), "page", 0);
  m = remember(m, draftsOfChange(change({ id: 42, before: "B", after: "C" })), "page", 10);
  assert.equal(m.entries.length, 2);
  m = remember(m, draftsOfHeard(heard({ proposed: false })), "stream", 20);
  m = remember(m, draftsOfHeard(heard({ proposed: false })), "stream", 30);
  assert.equal(m.entries.length, 2, "each stream copy folds into one page entry");
  m = remember(m, draftsOfHeard(heard({ proposed: false })), "stream", 40);
  assert.equal(m.entries.length, 3);
});

test("entries expire after KEEP_MS", () => {
  const m = remember(EMPTY_MEMORY, draftsOfChange(change()), "page", 0);
  assert.equal(nextExpiry(m), KEEP_MS);
  assert.equal(prune(m, KEEP_MS - 1), m);
  assert.equal(prune(m, KEEP_MS).entries.length, 0);
  assert.equal(nextExpiry(EMPTY_MEMORY), null);
  assert.equal(remember(m, [], "page", KEEP_MS + 1).entries.length, 0);
});

// ── What a text plays ─────────────────────────────────────────────────────────────────────────────────

const entries = (drafts: ReturnType<typeof draftsOfChange>, at = 0): readonly LiveEntry[] =>
  remember(EMPTY_MEMORY, drafts, "page", at).entries;

test("a text plays once the refetch shows the entry's after, never before, never twice", () => {
  const list = entries(draftsOfChange(change()));
  assert.equal(pickPlay(list, query({ text: "Export CSV", prev: null })), null, "the refetch has not landed");
  const play = pickPlay(list, query());
  assert.deepEqual([play?.before, play?.after], ["Export CSV", "Exporter les factures en CSV"]);
  assert.equal(pickPlay(list, query({ played: new Set([play!.entry.id]) })), null);
  assert.equal(pickPlay(list, query({ key: "REQ-1" })), null);
  assert.equal(pickPlay(list, query({ field: "summary" })), null);
});

test("an entry without words plays from what the text showed to what it shows", () => {
  const list = remember(EMPTY_MEMORY, draftsOfHeard(heard({ proposed: false })), "stream", 0).entries;
  assert.equal(pickPlay(list, query({ prev: "Exporter les factures en CSV" })), null, "nothing changed yet");
  const play = pickPlay(list, query({ prev: "Avant", text: "Après" }));
  assert.deepEqual([play?.before, play?.after], ["Avant", "Après"]);
});

test("a text mounted well after the change shows it as it is", () => {
  const list = entries(draftsOfChange(change()), 0);
  assert.equal(pickPlay(list, query({ prev: null, mountedAt: MOUNT_GRACE_MS + 1 })), null);
  assert.ok(pickPlay(list, query({ prev: null, mountedAt: MOUNT_GRACE_MS - 1 })));
});

test("a new row's title is typed from nothing when it mounts", () => {
  const list = remember(
    EMPTY_MEMORY,
    draftsOfHeard(heard({ operation: "create", refs: ["REQ-300"], detail: { subject: "REQ-300" } })),
    "stream",
    0,
  ).entries;
  const play = pickPlay(list, query({ key: "REQ-300", prev: null, text: "Relances" }));
  assert.deepEqual([play?.before, play?.after], ["", "Relances"]);
});

test("who plays what: whoever wrote the final words", () => {
  assert.equal(playMode("rene", false, false), "type");
  assert.equal(playMode("rene", false, true), "flash-ai", "less motion: no typing");
  assert.equal(playMode("po", true, false), "flash-po");
  assert.equal(playMode("shown", true, false), "type", "an undo back to René's words");
  assert.equal(playMode("shown", false, false), "flash-po", "an undo back to the PO's words");
  assert.equal(playMode(null, true, false), "flash", "not known: never René's");
});

// ── René's rewrite ────────────────────────────────────────────────────────────────────────────────────

function run(r: Rewrite, ms: number, frame = 16): Rewrite {
  let s = r;
  for (let t = 0; t < ms && s.phase !== "done"; t += frame) s = stepRewrite(s, frame);
  return s;
}

/** Steps `r` frame by frame until it reaches `phase`. */
function until(r: Rewrite, phase: Rewrite["phase"], frame = 16): Rewrite {
  let s = r;
  for (let n = 0; n < 10_000 && s.phase !== phase; n++) s = stepRewrite(s, frame);
  return s;
}

test("the rewrite erases back to what both say alike, then types the new words, then settles", () => {
  const r = startRewrite("Export CSV", "Exporter les factures en CSV", 120);
  assert.equal(r.prefix, 6);
  assert.equal(r.phase, "erase");
  const first = rewriteView(r);
  assert.equal(first.written, "Export CSV");
  assert.equal((first.written + first.rest).length, "Exporter les factures en CSV".length, "the longer text's room");
  const erasing = stepRewrite(r, 16);
  assert.ok(rewriteView(erasing).written.length < "Export CSV".length);
  assert.ok(rewriteView(erasing).written.startsWith("Export"));
  const typing = until(r, "type");
  assert.equal(rewriteView(typing).written, "Export", "erased back to what both say alike");
  const mid = run(typing, 60);
  const view = rewriteView(mid);
  assert.ok(view.written.length > 6 && view.written.length < 28);
  assert.equal(view.written + view.rest, "Exporter les factures en CSV", "the box holds the new text whole");
  const typed = run(mid, 5000);
  assert.equal(typed.phase, "done");
  assert.deepEqual(rewriteView(typed), { written: "Exporter les factures en CSV", rest: "", writing: false });
});

test("a text that only grows skips the erase; the settle holds the violet SETTLE_MS", () => {
  const r = startRewrite("", "Relances", 600);
  assert.equal(r.phase, "type");
  const typed = until(r, "settle", 1);
  assert.equal(typed.settled, 0);
  assert.equal(stepRewrite(typed, SETTLE_MS - 1).phase, "settle");
  assert.equal(stepRewrite(typed, SETTLE_MS).phase, "done");
});

// ── Rows ──────────────────────────────────────────────────────────────────────────────────────────────

test("a row a live change removed stays at its place to fade out; one it added fades in", () => {
  const live = [
    ...entries(draftsOfChange(change({ operation: "merge", detail: { ...DETAIL, subject: { key: "B", title: "" } } }))),
  ];
  const added = remember(EMPTY_MEMORY, draftsOfHeard(heard({ operation: "create", refs: ["D"], detail: { subject: "D" } })), "stream", 0).entries;
  const { keys, phase } = listPhases(["A", "B", "C"], ["A", "C", "D"], [...live, ...added]);
  assert.deepEqual(keys, ["A", "B", "C", "D"]);
  assert.equal(phase.get("B"), "leaving");
  assert.equal(phase.get("D"), "entering");
  assert.equal(phase.get("A"), "steady");
  const filtered = listPhases(["A", "X"], ["A"], []);
  assert.deepEqual(filtered.keys, ["A"], "a row a filter hid simply goes");
});

test("FLIP: each row's shift from its old top", () => {
  const shifts = flipShifts(new Map([["a", 0], ["b", 40], ["c", 80]]), new Map([["a", 40], ["b", 0], ["c", 80], ["d", 120]]));
  assert.deepEqual([...shifts], [["a", -40], ["b", 40]]);
});

test("a story heard: drafted comes in typed by René, deleted goes, edited is the PO's; a bug's sheet plays as its sheet", () => {
  const drafted = draftsOfHeard(heard({ type: "story.drafted", refs: ["US-14", "REQ-208"], operation: null }))[0];
  assert.deepEqual([drafted.kind, drafted.keys[0], drafted.writer, drafted.before], ["added", "US-14", "rene", ""]);
  assert.equal(draftsOfHeard(heard({ type: "story.deleted", refs: ["US-14"], operation: null }))[0].kind, "removed");
  assert.equal(draftsOfHeard(heard({ type: "story.edited", refs: ["US-14"], operation: null }))[0].writer, "po");
  const sheet = draftsOfHeard(heard({ type: "story.drafted", refs: ["REQ-263"], operation: null, kind: "bug" }))[0];
  assert.deepEqual([sheet.keys, sheet.writer], [[sheetKey("REQ-263")], "rene"]); // never the request's own title
  const edited = draftsOfHeard(heard({ type: "story.edited", refs: ["REQ-263"], operation: null, kind: "bug" }))[0];
  assert.deepEqual([edited.keys[0], edited.writer, edited.kind], ["REQ-263/sheet", "po", "rewrite"]);
  assert.deepEqual(draftsOfHeard(heard({ type: "story.pushed", refs: ["US-14"], operation: null })), []);
});
