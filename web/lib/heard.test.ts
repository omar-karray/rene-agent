// René's « after » lines (rev 2 layer 2, L7.2): the stream's `after` event parsed, and one line per event kind and
// outcome, in French and English (lib/i18n/heard-fr.ts, heard-en.ts). `node --test` strips the types; no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import { afterEntryOf, HEARD_TYPES, keyList, parseHeard, type Heard, type HeardType } from "./heard.ts";
import { HEARD_EN } from "./i18n/heard-en.ts";
import { HEARD_FR } from "./i18n/heard-fr.ts";

function heard(type: HeardType, refs: string[], over: Partial<Heard> = {}): Heard {
  return {
    id: 1,
    type,
    refs,
    operation: null,
    status: null,
    proposed: false,
    planeRef: null,
    kind: "story",
    priority: null,
    at: "",
    ...over,
  };
}

// Each kind and outcome the server sends, with its French line and its English twin.
const CASES: [Heard, string, string][] = [
  [
    heard("change.applied", ["REQ-34"], { operation: "rename" }),
    "C'est fait : renommage (REQ-34).",
    "Done: rename (REQ-34).",
  ],
  [
    heard("change.applied", ["BES-5", "REQ-34"], { operation: "place", proposed: true }),
    "C'est fait : rangement du besoin (BES-5 et REQ-34), comme je l'avais proposé.",
    "Done: need placed (BES-5 and REQ-34), as I proposed.",
  ],
  [
    heard("change.undone", ["REQ-34", "REQ-35", "TH-3"], { operation: "merge" }),
    "C'est annulé : fusion (REQ-34, REQ-35 et TH-3).",
    "Undone: merge (REQ-34, REQ-35 and TH-3).",
  ],
  [
    heard("proposal.decided", ["BES-5"], { operation: "place", status: "rejected" }),
    "Proposition ignorée : rien n'a changé (BES-5).",
    "Proposal ignored: nothing changed (BES-5).",
  ],
  [
    heard("proposal.decided", ["REQ-34"], { operation: "rename", status: "stale" }),
    "Proposition périmée : REQ-34 a changé entre-temps, rien n'a été appliqué.",
    "Proposal stale: REQ-34 changed meanwhile, nothing was applied.",
  ],
  [
    heard("story.drafted", ["US-7", "REQ-34"]),
    "La story US-7 est prête : elle attend votre validation.",
    "Story US-7 is ready: it awaits your approval.",
  ],
  [
    heard("story.rejected", ["US-7", "REQ-34"]),
    "Story US-7 rejetée : rien n'a été envoyé dans Plane.",
    "Story US-7 rejected: nothing was sent to Plane.",
  ],
  [
    heard("story.pushed", ["US-7", "REQ-34"], { planeRef: "CAD-12" }),
    "C'est envoyé : la story US-7 est dans Plane, CAD-12.",
    "Sent: story US-7 is in Plane, CAD-12.",
  ],
  [
    heard("story.pushed", ["US-7", "REQ-34"]),
    "C'est envoyé : la story US-7 est dans Plane.",
    "Sent: story US-7 is in Plane.",
  ],
  [
    heard("story.push_failed", ["US-7", "REQ-34"]),
    "L'envoi de US-7 dans Plane n'a pas abouti, mais rien n'est perdu : vous pouvez le relancer avec « Réessayer l'envoi ».",
    "Sending US-7 to Plane did not go through, but nothing is lost: you can try again with « Retry sending ».",
  ],
  [
    heard("story.edited", ["US-7", "REQ-34"]),
    "C'est noté : la story US-7 est modifiée, elle attend votre validation.",
    "Noted: story US-7 is edited, it awaits your approval.",
  ],
  [
    heard("story.deleted", ["US-7", "REQ-34"]),
    "C'est fait : la story US-7 est supprimée. Vous pouvez la remettre avec « Annuler ».",
    "Done: story US-7 is deleted. You can bring it back with « Undo ».",
  ],
  [heard("story.restored", ["US-7", "REQ-34"]), "C'est fait : la story US-7 est de retour.", "Done: story US-7 is back."],
];

for (const [event, fr, en] of CASES) {
  const outcome = event.status ?? (event.proposed ? "proposed" : (event.planeRef ?? ""));
  test(`${event.type} ${outcome}: René's line in French and English`, () => {
    assert.equal(HEARD_FR.line(event), fr);
    assert.equal(HEARD_EN.line(event), en);
  });
}

// A bug's sheet tells the story events (`kind: "bug"`, its request as its key): its own lines (lib/bug-lines.ts, §5.2).
const BUG_CASES: [Heard, string, string][] = [
  [
    heard("story.drafted", ["REQ-34"], { kind: "bug" }),
    "La fiche du bug REQ-34 est prête : elle attend votre validation.",
    "The sheet of bug REQ-34 is ready: it awaits your approval.",
  ],
  [
    heard("story.pushed", ["REQ-34"], { kind: "bug", planeRef: "CAD-12", priority: "urgent" }),
    "C'est envoyé : le bug REQ-34 est dans Plane, CAD-12 (priorité urgente).",
    "Sent: bug REQ-34 is in Plane, CAD-12 (priority urgent).",
  ],
  [
    heard("story.pushed", ["REQ-34"], { kind: "bug" }),
    "C'est envoyé : le bug REQ-34 est dans Plane.",
    "Sent: bug REQ-34 is in Plane.",
  ],
  [
    heard("story.rejected", ["REQ-34"], { kind: "bug" }),
    "Fiche du bug REQ-34 rejetée : rien n'a été envoyé dans Plane.",
    "Sheet of bug REQ-34 rejected: nothing was sent to Plane.",
  ],
  [
    heard("story.push_failed", ["REQ-34"], { kind: "bug" }),
    "L'envoi du bug REQ-34 dans Plane n'a pas abouti, mais rien n'est perdu : vous pouvez le relancer avec « Réessayer l'envoi ».",
    "Sending bug REQ-34 to Plane did not go through, but nothing is lost: you can try again with « Retry sending ».",
  ],
  [
    heard("story.edited", ["REQ-34"], { kind: "bug" }),
    "C'est noté : la fiche du bug REQ-34 est modifiée, elle attend votre validation.",
    "Noted: the sheet of bug REQ-34 is edited, it awaits your approval.",
  ],
  [
    heard("story.deleted", ["REQ-34"], { kind: "bug" }),
    "C'est fait : la fiche du bug REQ-34 est supprimée. Vous pouvez la remettre avec « Annuler ».",
    "Done: the sheet of bug REQ-34 is deleted. You can bring it back with « Undo ».",
  ],
  [
    heard("story.restored", ["REQ-34"], { kind: "bug" }),
    "C'est annulé : la fiche du bug REQ-34 est de retour.",
    "Undone: the sheet of bug REQ-34 is back.",
  ],
];

test("a bug's sheet event: its own line in French and English, never the story's", () => {
  for (const [event, fr, en] of BUG_CASES) {
    assert.equal(HEARD_FR.line(event), fr, event.type);
    assert.equal(HEARD_EN.line(event), en, event.type);
  }
  const storyTypes = HEARD_TYPES.filter((type) => type.startsWith("story."));
  assert.deepEqual(new Set(BUG_CASES.map(([e]) => e.type)), new Set(storyTypes));
  // A change event never carries the bug kind; if it did, it keeps its change line.
  assert.equal(HEARD_FR.line(heard("change.applied", ["REQ-34"], { operation: "rename", kind: "bug" })), "C'est fait : renommage (REQ-34).");
});

test("every kind the stream sends has its case", () => {
  assert.deepEqual(new Set(CASES.map(([e]) => e.type)), new Set(HEARD_TYPES));
});

test("an after event is parsed from the stream's data; anything malformed is dropped", () => {
  const data = JSON.stringify({
    id: 41,
    type: "story.pushed",
    refs: ["US-7", "REQ-34"],
    operation: null,
    status: null,
    proposed: false,
    plane_ref: "CAD-12",
    at: "2026-12-11T09:00:00Z",
  });
  assert.deepEqual(parseHeard(data), {
    id: 41,
    type: "story.pushed",
    refs: ["US-7", "REQ-34"],
    operation: null,
    status: null,
    proposed: false,
    planeRef: "CAD-12",
    kind: "story",
    priority: null,
    at: "2026-12-11T09:00:00Z",
  });
  // A bug's sheet (rev 2 layer 4b): its kind, and the priority it was sent with.
  const bug = parseHeard(JSON.stringify({ id: 42, type: "story.pushed", refs: ["REQ-34"], plane_ref: "CAD-13", kind: "bug", priority: "urgent", at: "" }));
  assert.equal(bug?.kind, "bug");
  assert.equal(bug?.priority, "urgent");
  assert.equal(parseHeard(JSON.stringify({ id: 43, type: "story.pushed", refs: [], kind: "epic", at: "" }))?.kind, "story");
  assert.equal(parseHeard("{"), null);
  assert.equal(parseHeard(JSON.stringify({ id: 1, type: "settings.changed", refs: [] })), null);
  assert.equal(parseHeard(JSON.stringify({ id: "1", type: "story.pushed", refs: [] })), null);
});

// A line kept in the conversation: the thread's read sends it as an entry (api/app/assistant/after_lines.py); after a
// reload, the same code writes the same line, in French and English.
test("a line the thread's read sends is written as the live one was", () => {
  const raw = {
    kind: "after",
    turn: 1,
    at: "2026-12-11T09:03:00+00:00",
    heard: {
      id: 51,
      type: "story.pushed",
      refs: ["US-7", "REQ-34"],
      operation: null,
      status: null,
      proposed: false,
      plane_ref: "CAD-12",
      at: "2026-12-11T09:03:00Z",
    },
  };
  const entry = afterEntryOf(raw);
  assert.ok(entry);
  assert.equal(entry.turn, 1);
  assert.equal(HEARD_FR.line(entry.heard), "C'est envoyé : la story US-7 est dans Plane, CAD-12.");
  assert.equal(HEARD_EN.line(entry.heard), "Sent: story US-7 is in Plane, CAD-12.");
  assert.equal(afterEntryOf({ ...raw, heard: { ...raw.heard, type: "settings.changed" } }), null);
  assert.equal(afterEntryOf({ ...raw, turn: "1" }), null);
  assert.equal(afterEntryOf(null), null);
});

test("keys read as a list", () => {
  assert.equal(keyList(["REQ-1"], "et"), "REQ-1");
  assert.equal(keyList(["REQ-1", "REQ-2"], "and"), "REQ-1 and REQ-2");
  assert.equal(keyList([], "et"), "");
});
