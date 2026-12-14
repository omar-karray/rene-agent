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
    detail: null,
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
    "Entendu, je laisse tout en l'état : rien n'a changé (BES-5).",
    "Understood, I leave everything as it is: nothing changed (BES-5).",
  ],
  [
    heard("proposal.decided", ["REQ-34"], { operation: "rename", status: "stale" }),
    "La proposition sur REQ-34 était périmée (l'analyse a changé entre-temps) : rien n'a été appliqué.",
    "The proposal on REQ-34 was stale (the analysis changed meanwhile): nothing was applied.",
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
    heard("story.drafted", ["US-7", "REQ-34"], { again: true }),
    "J'ai réécrit US-7 : elle attend votre validation.",
    "I rewrote US-7: it awaits your approval.",
  ],
  [
    heard("story.set_aside", ["US-7", "REQ-34"]),
    "US-7 est mise de côté : elle reste dans Stories, « De côté », et se reprend quand vous voulez.",
    "US-7 is set aside: it stays in Stories, “Set aside”, and you can take it back whenever you like.",
  ],
  [
    heard("story.taken_back", ["US-7", "REQ-34"]),
    "US-7 est reprise : elle attend votre validation.",
    "US-7 is taken back: it awaits your approval.",
  ],
  [
    heard("story.edited", ["US-7", "REQ-34"], { fields: ["title"] }),
    "Noté : vous avez changé le titre de US-7.",
    "Noted: you changed the title of US-7.",
  ],
  [
    heard("story.edited", ["US-7", "REQ-34"], { fields: ["title", "criteria", "points"] }),
    "Noté : vous avez changé le titre, les critères et les points de US-7.",
    "Noted: you changed the title, the criteria and the points of US-7.",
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
  // Rev 2 layer 4b (LB.5): an analysis that made a bug S1, heard by whoever ran it; one alarm each (lib/bug-lines.ts).
  [
    heard("run.finished", ["REQ-34", "REQ-36"], {
      kind: "bug",
      alarms: [
        { request: "REQ-34", feedback: "FB-29" },
        { request: "REQ-36", feedback: "FB-51" },
      ],
    }),
    "Attention : FB-29 signale un bug bloquant ; REQ-34 passe en S1. Attention : FB-51 signale un bug bloquant ; REQ-36 passe en S1.",
    "Heads up: FB-29 reports a blocking bug; REQ-34 moves to S1. Heads up: FB-51 reports a blocking bug; REQ-36 moves to S1.",
  ],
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
    heard("story.set_aside", ["REQ-34"], { kind: "bug" }),
    "La fiche du bug REQ-34 est mise de côté : elle reste dans Stories, « De côté », et se reprend quand vous voulez.",
    "The sheet of bug REQ-34 is set aside: it stays in Stories, “Set aside”, and you can take it back whenever you like.",
  ],
  [
    heard("story.taken_back", ["REQ-34"], { kind: "bug" }),
    "La fiche du bug REQ-34 est reprise : elle attend votre validation.",
    "The sheet of bug REQ-34 is taken back: it awaits your approval.",
  ],
  [
    heard("story.rejected", ["REQ-34"], { kind: "bug" }), // an event from before migration 0038
    "Fiche du bug REQ-34 rejetée : rien n'a été envoyé dans Plane.",
    "Sheet of bug REQ-34 rejected: nothing was sent to Plane.",
  ],
  [
    heard("story.push_failed", ["REQ-34"], { kind: "bug" }),
    "L'envoi du bug REQ-34 dans Plane n'a pas abouti, mais rien n'est perdu : vous pouvez le relancer avec « Réessayer l'envoi ».",
    "Sending bug REQ-34 to Plane did not go through, but nothing is lost: you can try again with « Retry sending ».",
  ],
  [
    heard("story.edited", ["REQ-34"], { kind: "bug" }), // waiting or set aside: the line says neither
    "C'est noté : la fiche du bug REQ-34 est modifiée.",
    "Noted: the sheet of bug REQ-34 is edited.",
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
  // the stories' rule (ADR-127): a sheet tells every story event, « Laisser de côté » and « Reprendre » included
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
    detail: null,
    at: "2026-12-11T09:00:00Z",
  });
  // A bug's sheet (rev 2 layer 4b): its kind, and the priority it was sent with.
  const bug = parseHeard(JSON.stringify({ id: 42, type: "story.pushed", refs: ["REQ-34"], plane_ref: "CAD-13", kind: "bug", priority: "urgent", at: "" }));
  assert.equal(bug?.kind, "bug");
  assert.equal(bug?.priority, "urgent");
  assert.equal(parseHeard(JSON.stringify({ id: 43, type: "story.pushed", refs: [], kind: "epic", at: "" }))?.kind, "story");
  // A run's end (rev 2 layer 4b, LB.5): heard for its S1 alarms only, each kept when both its keys are text.
  const alarm = parseHeard(
    JSON.stringify({ id: 44, type: "run.finished", refs: ["REQ-34"], kind: "bug", alarms: [{ request: "REQ-34", feedback: "FB-29" }, { request: 34 }], at: "" }),
  );
  assert.deepEqual(alarm?.alarms, [{ request: "REQ-34", feedback: "FB-29" }]);
  assert.equal(parseHeard(JSON.stringify({ id: 45, type: "run.finished", refs: [], alarms: [] })), null);
  assert.equal(parseHeard(JSON.stringify({ id: 46, type: "run.finished", refs: [] })), null);
  // a story edit's parts and a redraft (this lane): unknown parts dropped, `again` only when true
  const edited = parseHeard(JSON.stringify({ id: 47, type: "story.edited", refs: ["US-7"], fields: ["title", "persona", 3], at: "" }));
  assert.deepEqual(edited?.fields, ["title"]);
  assert.equal(parseHeard(JSON.stringify({ id: 48, type: "story.drafted", refs: ["US-7"], again: true, at: "" }))?.again, true);
  assert.equal(parseHeard(JSON.stringify({ id: 49, type: "story.drafted", refs: ["US-7"], again: "yes", at: "" }))?.again, undefined);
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

// Rev 2 layer 4b: a change the feed kept the detail of (keys, counts, choice, priority codes; never a title) says its
// own « C'est fait » line (conversation map §4.1 C, §2.2 D), the one a card applied in the chat says; without it, the
// generic line above.
const changed = (operation: Heard["operation"], detail: Heard["detail"], type: HeardType = "change.applied") =>
  heard(type, [], { operation, detail });

const DONE: [Heard, string, string][] = [
  [
    changed("merge", { subject: "REQ-35", destination: "REQ-34", needs: 1, total: 4 }),
    "C'est fait : REQ-35 est fusionnée dans REQ-34, qui regroupe maintenant 4 besoins.",
    "Done: REQ-35 is merged into REQ-34, which now holds 4 needs.",
  ],
  [
    changed("move", { subject: "REQ-35", source: "TH-1", destination: "TH-2" }),
    "C'est fait : REQ-35 est maintenant dans le thème TH-2.",
    "Done: REQ-35 is now in the theme TH-2.",
  ],
  [
    changed("delete", { subject: "REQ-36", needs: 2, choice: "later" }),
    "C'est fait : REQ-36 est supprimée ; ses 2 besoins reviendront avec les besoins en attente.",
    "Done: REQ-36 is deleted; its 2 needs will come back with the waiting needs.",
  ],
  [
    changed("delete", { subject: "REQ-36", needs: 1, choice: "excluded" }),
    "C'est fait : REQ-36 est supprimée ; son besoin est classé sans suite.",
    "Done: REQ-36 is deleted; its need is closed with no follow-up.",
  ],
  [
    changed("place", { need_feedback: "FB-102", source: "REQ-11", destination: "REQ-12" }),
    "C'est fait : le besoin de FB-102 passe de REQ-11 à REQ-12.",
    "Done: the need of FB-102 moves from REQ-11 to REQ-12.",
  ],
  [
    changed("create", { subject: "REQ-40", needs: 1 }),
    "C'est fait : la demande REQ-40 est créée, avec 1 besoin.",
    "Done: the request REQ-40 is created, with 1 need.",
  ],
  [
    changed("create_theme", { subject: "TH-5", requests: 2, members: ["REQ-34", "REQ-35"] }),
    "C'est fait : le thème TH-5 est créé, avec REQ-34 et REQ-35.",
    "Done: the theme TH-5 is created, with REQ-34 and REQ-35.",
  ],
  [
    changed("merge_theme", { subject: "TH-13", destination: "TH-12", requests: 1, total: 3 }),
    "C'est fait : TH-13 est fusionné dans TH-12, qui regroupe maintenant 3 demandes.",
    "Done: TH-13 is merged into TH-12, which now holds 3 requests.",
  ],
  [
    changed("delete_theme", { subject: "TH-14" }),
    "C'est fait : le thème TH-14 est supprimé.",
    "Done: the theme TH-14 is deleted.",
  ],
  [
    changed("reprioritize", { subject: "REQ-34", priority_before: {}, priority_after: { moscow: "must", impact_level: "high" } }),
    "C'est fait : REQ-34 passe en Must · Impact fort.",
    "Done: REQ-34 moves to Must · high impact.",
  ],
  [
    changed("reprioritize", { subject: "REQ-34", priority_before: {}, priority_after: { sprint: "in" } }),
    "C'est fait : REQ-34 est épinglée au prochain sprint, elle reste au-dessus de la ligne.",
    "Done: REQ-34 is pinned to the next sprint, it stays above the line.",
  ],
  [
    changed("reprioritize", { subject: "REQ-34", priority_before: {}, priority_after: { sprint: "out" } }),
    "C'est fait : REQ-34 est écartée de ce sprint, elle reste sous la ligne.",
    "Done: REQ-34 is kept out of this sprint, it stays below the line.",
  ],
  [
    changed("reprioritize", { subject: "REQ-34", priority_before: { sprint: "in" }, priority_after: {} }),
    "C'est fait : l'épingle de REQ-34 est retirée ; le code replace la ligne du prochain sprint.",
    "Done: the pin on REQ-34 is removed; code places the next sprint's line again.",
  ],
  [
    changed("merge", { subject: "REQ-35", destination: "REQ-34", needs: 2, total: 4 }, "change.undone"),
    "C'est annulé : REQ-35 est de retour, avec ses 2 besoins.",
    "Undone: REQ-35 is back, with its 2 needs.",
  ],
  [
    changed("reprioritize", { subject: "REQ-34", priority_before: { effort_points: 5 }, priority_after: {} }, "change.undone"),
    "C'est annulé : REQ-34 retrouve sa priorité d'avant (5 points).",
    "Undone: REQ-34 gets its earlier priority back (5 points).",
  ],
  [
    // an undone change with no line of its own: the generic one, by its keys
    heard("change.undone", ["REQ-35", "TH-2"], { operation: "move", detail: { subject: "REQ-35", destination: "TH-2" } }),
    "C'est annulé : déplacement (REQ-35 et TH-2).",
    "Undone: move (REQ-35 and TH-2).",
  ],
];

for (const [event, fr, en] of DONE) {
  test(`${event.type} ${event.operation} with its detail: the « C'est fait » line in French and English`, () => {
    assert.equal(HEARD_FR.line(event), fr);
    assert.equal(HEARD_EN.line(event), en);
  });
}

test("the feed's detail is kept field by field, by type; none, or nothing usable, is null", () => {
  const parsed = parseHeard(
    JSON.stringify({
      id: 7,
      type: "change.applied",
      refs: ["REQ-35", "REQ-34"],
      operation: "merge",
      detail: { subject: "REQ-35", destination: "REQ-34", needs: 1, total: "4", members: ["REQ-1", 3], choice: "maybe" },
      at: "",
    }),
  );
  assert.deepEqual(parsed?.detail, { subject: "REQ-35", destination: "REQ-34", needs: 1, members: ["REQ-1"] });
  assert.equal(parseHeard(JSON.stringify({ id: 8, type: "change.applied", refs: [], detail: { total: "x" } }))?.detail, null);
  assert.equal(parseHeard(JSON.stringify({ id: 9, type: "change.applied", refs: [] }))?.detail, null);
});
