// The feedback panel's pure rules (lib/feedback-panel.ts): the message's paragraphs and subject line, its fold, René's
// state on the panel's line, the live reading's decisions (when the panel waits, follows a run, reveals, fails), and
// the reveal of a reading at the chat's pace. `node --test` strips the types; no network, no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  FOLD_LINES,
  IDLE_LIVE,
  feedbackState,
  foldOf,
  giveUp,
  guidedFailed,
  nextLive,
  paragraphsOf,
  quoteField,
  readingFields,
  revealAt,
  runFollow,
  withSubject,
  type LiveInput,
  type LiveState,
} from "./feedback-panel.ts";

// ── The message ─────────────────────────────────────────────────────────────────────────────────────

test("paragraphs split on blank lines, each with its offset in the text", () => {
  const text = "Objet court\n\nPremier paragraphe,\nsur deux lignes.\n \n\nDernier.";
  const paragraphs = paragraphsOf(text);
  assert.deepEqual(
    paragraphs.map((p) => p.text),
    ["Objet court", "Premier paragraphe,\nsur deux lignes.", "Dernier."],
  );
  for (const p of paragraphs) assert.equal(text.slice(p.start, p.start + p.text.length), p.text);
});

test("Windows line ends split paragraphs too, their \\r left out", () => {
  const paragraphs = paragraphsOf("Objet\n\nBonjour Camille,\r\n\r\nJe me permets.\r\nMerci.");
  assert.deepEqual(
    paragraphs.map((p) => p.text),
    ["Objet", "Bonjour Camille,", "Je me permets.\r\nMerci."],
  );
});

test("an empty or blank text has no paragraph", () => {
  assert.deepEqual(paragraphsOf(""), []);
  assert.deepEqual(paragraphsOf("  \n\n "), []);
});

test("the first paragraph is a subject when it is one short line with no closing punctuation, and text follows", () => {
  const subject = withSubject(paragraphsOf("Ajouter les dépendances dans le Gantt\n\nBonjour, il nous manque…"));
  assert.equal(subject.subject?.text, "Ajouter les dépendances dans le Gantt");
  assert.equal(subject.body.length, 1);
  // a greeting, a sentence, a paragraph alone, two lines, a long line: no subject
  for (const text of [
    "Bonjour l'équipe,\n\nla suite.",
    "Le Gantt ne charge plus.\n\nla suite.",
    "Une seule ligne sans point",
    "Deux\nlignes\n\nla suite.",
    `${"x".repeat(130)}\n\nla suite.`,
  ]) {
    assert.equal(withSubject(paragraphsOf(text)).subject, null, text);
  }
});

test("the fold: 9 lines show, the rest is counted from the rendered height", () => {
  assert.equal(FOLD_LINES, 9);
  assert.deepEqual(foldOf(26 * 9, 26), { folds: false, more: 0 });
  assert.deepEqual(foldOf(26 * 9 + 4, 26), { folds: false, more: 0 }, "a paragraph's margin is no line");
  assert.deepEqual(foldOf(26 * 21, 26), { folds: true, more: 12 });
  assert.deepEqual(foldOf(0, 0), { folds: false, more: 0 }, "not measured yet");
});

// ── René's state on the panel's line (Flux spec § 0.2) ─────────────────────────────────────────────

const open = { request_id: null, resolution: null, flagged: false } as const;
const placed = { request_id: 7, resolution: "new", flagged: false } as const;
const documented = { request_id: null, resolution: "exists", flagged: false } as const;
const flaggedNeed = { request_id: null, resolution: null, flagged: true } as const;

test("one state, the first that applies: out, claimed, not read, to decide, partial, analysed", () => {
  assert.equal(feedbackState({ analysed: true, needs: [placed], status: "excluded", claimedBy: "léa" }), "out");
  assert.equal(feedbackState({ analysed: false, needs: [], claimedBy: "léa" }), "claimed");
  assert.equal(feedbackState({ analysed: false, needs: [] }), "unread");
  assert.equal(feedbackState({ analysed: true, needs: [placed], status: "new" }), "to_decide");
  assert.equal(feedbackState({ analysed: true, needs: [placed], status: "partial" }), "partial");
  assert.equal(feedbackState({ analysed: true, needs: [open], status: "analysed" }), "analysed", "the page's status wins");
});

test("without the page's status, the reading says it: an open need waits on the PO", () => {
  assert.equal(feedbackState({ analysed: true, needs: [placed, open] }), "to_decide");
  assert.equal(feedbackState({ analysed: true, needs: [placed, documented] }), "analysed", "the documentation answers it");
  assert.equal(feedbackState({ analysed: true, needs: [flaggedNeed] }), "analysed", "a flagged need asks for no decision");
  assert.equal(feedbackState({ analysed: true, needs: [] }), "analysed", "nothing to decide");
});

test("without the page's status, a need kept « plus tard » is one to settle; one « sans suite » asks nothing", () => {
  const aside = (choice: "later" | "excluded") => ({ ...open, aside: { choice, at: "2026-12-13T10:00:00Z", by: "rene", why: null } }) as const;
  assert.equal(feedbackState({ analysed: true, needs: [placed, aside("later")] }), "partial");
  assert.equal(feedbackState({ analysed: true, needs: [placed, aside("excluded")] }), "analysed");
  assert.equal(feedbackState({ analysed: true, needs: [open, aside("later")] }), "to_decide", "an undecided need first");
});

// ── The live reading ────────────────────────────────────────────────────────────────────────────────

const at = (over: Partial<LiveInput>): LiveInput => ({
  guided: false,
  run: false,
  analysed: false,
  dataAt: 100,
  guidedAt: 0,
  guidedFailed: false,
  ...over,
});

function walk(steps: Partial<LiveInput>[], from: LiveState = IDLE_LIVE): LiveState {
  return steps.reduce<LiveState>((s, step) => nextLive(s, at(step)), from);
}

test("René reads this feedback in the chat: live, then the reading lands with the refetched detail", () => {
  const live = walk([{ guided: true, dataAt: 100, guidedAt: 90 }]);
  assert.equal(live.phase, "live");
  assert.equal(live.source, "guided");
  assert.deepEqual(live.since, { data: 100, guided: 90 });
  assert.equal(nextLive(live, at({ guided: true, dataAt: 100, guidedAt: 90 })), live, "nothing new: the same state");
  // the answer: the reading key is cleared before the refetches land
  const landing = nextLive(live, at({ dataAt: 100, guidedAt: 90 }));
  assert.equal(landing.phase, "landing");
  // the detail came back, the guided view not yet: still landing
  assert.equal(nextLive(landing, at({ dataAt: 1_200, guidedAt: 90, analysed: true })).phase, "landing");
  const done = nextLive(landing, at({ dataAt: 1_200, guidedAt: 1_250, analysed: true }));
  assert.equal(done.phase, "idle");
  assert.equal(done.landed, 1_200, "the reveal's key: the detail that brought the reading");
});

test("a guided reading that failed: the Failed frame, until René reads it again", () => {
  const failed = walk([{ guided: true }, {}, { dataAt: 1_200, guidedAt: 1_250, guidedFailed: true }]);
  assert.equal(failed.phase, "failed");
  assert.equal(nextLive(failed, at({ dataAt: 2_000, guidedAt: 2_000 })).phase, "failed", "it stays");
  assert.equal(nextLive(failed, at({ guided: true })).phase, "live", "« Réessayer »");
});

test("a run reaches it: live while unread, revealed as soon as a refetch brings the reading", () => {
  const live = walk([{ run: true, dataAt: 100 }]);
  assert.equal(live.source, "run");
  // a save_readings refetch brought it: the run no longer reads it (analysed) in the same render
  const done = nextLive(live, at({ run: false, analysed: true, dataAt: 1_500 }));
  assert.equal(done.phase, "idle");
  assert.equal(done.landed, 1_500);
});

test("a run ends without reading it: back to idle, nothing revealed", () => {
  const live = walk([{ run: true }]);
  const after = nextLive(live, at({ run: false, dataAt: 1_400 }));
  assert.equal(after.phase, "idle");
  assert.equal(after.landed, null, "not read: nothing to reveal");
});

test("a landing that never refetches gives up; giving up changes nothing else", () => {
  const landing = walk([{ guided: true }, {}]);
  assert.equal(landing.phase, "landing");
  assert.deepEqual(giveUp(landing), { ...landing, phase: "idle", landed: null });
  assert.equal(giveUp(IDLE_LIVE), IDLE_LIVE);
});

test("idle stays idle; a panel opened on a read feedback reveals nothing", () => {
  assert.deepEqual(nextLive(IDLE_LIVE, at({ analysed: true })), IDLE_LIVE);
});

test("a run is followed by its trace, by polling when the trace is lost, and not at all once read", () => {
  assert.equal(runFollow({ running: true, analysed: false, traceLost: false }), "trace");
  assert.equal(runFollow({ running: true, analysed: false, traceLost: true }), "poll");
  assert.equal(runFollow({ running: true, analysed: true, traceLost: false }), "none");
  assert.equal(runFollow({ running: false, analysed: false, traceLost: false }), "none");
});

test("the guided view says a reading failed: read_failed on its last pass, or a « Réanalyser » that failed", () => {
  const view = (over: object) => ({ reread_failed: false, feedback_id: null, seen: [], ...over });
  assert.equal(guidedFailed(undefined, 9), false);
  assert.equal(guidedFailed(view({ seen: [{ feedback_id: 9, proposals: 0, notes: ["read_failed"] }] }), 9), true);
  assert.equal(guidedFailed(view({ seen: [{ feedback_id: 8, proposals: 0, notes: ["read_failed"] }] }), 9), false);
  // newest first: a later pass that read it wins over an older failure
  const later = view({
    seen: [
      { feedback_id: 9, proposals: 1, notes: [] },
      { feedback_id: 9, proposals: 0, notes: ["read_failed"] },
    ],
  });
  assert.equal(guidedFailed(later, 9), false);
  assert.equal(guidedFailed(view({ reread_failed: true, feedback_id: 9 }), 9), true);
  assert.equal(guidedFailed(view({ reread_failed: true, feedback_id: 3 }), 9), false);
});

// ── The reveal ──────────────────────────────────────────────────────────────────────────────────────

const needs = [
  { statement: "Exporter en CSV", quote: "un export CSV" },
  { statement: "Lier les tâches", quote: null },
];

test("the reading's fields in reading order: the facts, then each need's statement, quote, where and route", () => {
  const fields = readingFields(needs);
  assert.deepEqual(
    fields.map((f) => [f.key, f.len]),
    [
      ["000", 0],
      ["001.001", 15],
      ["001.002", 13],
      ["001.003", 0],
      ["001.004", 0],
      ["002.001", 15],
      ["002.002", 0],
      ["002.003", 0],
      ["002.004", 0],
    ],
  );
  assert.equal(quoteField(0), "001.002");
});

test("the reveal at a budget: characters in order, a field reached once the ones before it are whole", () => {
  const fields = readingFields(needs);
  const start = revealAt(fields, 0);
  assert.ok(start.reached.has("000"), "the facts fade in first");
  assert.ok(start.reached.has("001.001"), "the first statement starts");
  assert.ok(!start.reached.has("001.002"));
  const mid = revealAt(fields, 20);
  assert.equal(mid.shown.get("001.001"), 15);
  assert.equal(mid.shown.get("001.002"), 5);
  assert.ok(mid.reached.has("001.002"), "the quote is being written: its mark grows in the message");
  assert.ok(!mid.reached.has("001.003"));
  assert.equal(mid.done, false);
  const end = revealAt(fields, Infinity);
  assert.equal(end.done, true);
  assert.equal(end.reached.size, fields.length);
});
