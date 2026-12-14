// René's bug lines (rev 2 layer 4b, lane B; conversation map §5.2): every line, in French and English, from keys and
// counts only (lib/bug-lines.ts, lib/i18n/bug-fr.ts, bug-en.ts); and the card's pure helpers (lib/bugs.ts).
// `node --test` strips the types; no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  alarmLine,
  askedToSendLine,
  draftingLine,
  fixedLine,
  readyLine,
  reclassifyAppliedLine,
  reclassifyCardLine,
  reopenedLine,
  sentLine,
  severityAppliedLine,
  severityCardLine,
  statusAppliedLine,
  statusCardLine,
  type BugWords,
} from "./bug-lines.ts";
import {
  cleanEdit,
  editValid,
  effectiveSeverity,
  outcomeSheetView,
  sheetEdited,
  sheetEditOf,
  withoutStep,
  withStepAction,
  type BugSheet,
  type SheetOutcome,
  type SheetView,
} from "./bugs.ts";
import { BUG_EN } from "./i18n/bug-en.ts";
import { BUG_FR } from "./i18n/bug-fr.ts";

/** One line, its French and its English. */
type Case = [name: string, line: (w: BugWords) => string, fr: string, en: string];

const R = "REQ-34";

const CASES: Case[] = [
  // ── The map (§5.2) ──
  [
    "alarm",
    (w) => alarmLine(w, "FB-118", R),
    "Attention : FB-118 signale un bug bloquant ; REQ-34 passe en S1.",
    "Heads up: FB-118 reports a blocking bug; REQ-34 moves to S1.",
  ],
  [
    "status card, to triage",
    (w) => statusCardLine(w, R, "to_triage"),
    "En attente de votre décision : passer le bug REQ-34 en « à trier ».",
    "Awaiting your decision: move bug REQ-34 to « to triage ».",
  ],
  [
    "status card, to fix",
    (w) => statusCardLine(w, R, "to_fix"),
    "En attente de votre décision : passer le bug REQ-34 en « à corriger ».",
    "Awaiting your decision: move bug REQ-34 to « to fix ».",
  ],
  [
    "status card, won't fix",
    (w) => statusCardLine(w, R, "wont_fix"),
    "En attente de votre décision : passer le bug REQ-34 en « ne sera pas corrigé ».",
    "Awaiting your decision: move bug REQ-34 to « won't fix ».",
  ],
  [
    "status applied, to fix",
    (w) => statusAppliedLine(w, R, "to_fix"),
    "C'est fait : REQ-34 est à corriger ; il prend sa place dans la réserve de bugs du sprint.",
    "Done: REQ-34 is to fix; it takes its place in the sprint's bug reserve.",
  ],
  [
    "status applied, won't fix",
    (w) => statusAppliedLine(w, R, "wont_fix"),
    "C'est fait : REQ-34 ne sera pas corrigé. Votre raison est gardée dans l'historique.",
    "Done: REQ-34 won't be fixed. Your reason is kept in the history.",
  ],
  [
    "severity card",
    (w) => severityCardLine(w, R, "S1", "S2"),
    "En attente de votre décision : passer REQ-34 en S1 (le calcul donne S2).",
    "Awaiting your decision: move REQ-34 to S1 (the computation gives S2).",
  ],
  [
    "severity applied",
    (w) => severityAppliedLine(w, R, "S1"),
    "C'est fait : REQ-34 est en S1, à votre demande.",
    "Done: REQ-34 is S1, at your request.",
  ],
  [
    "reclassify card",
    (w) => reclassifyCardLine(w, R),
    "En attente de votre décision : traiter REQ-34 comme une fonctionnalité.",
    "Awaiting your decision: treat REQ-34 as a feature.",
  ],
  [
    "reclassify applied",
    (w) => reclassifyAppliedLine(w, R),
    "C'est fait : REQ-34 est maintenant une fonctionnalité ; elle entre dans le classement.",
    "Done: REQ-34 is now a feature; it enters the ranking.",
  ],
  ["drafting", (w) => draftingLine(w, R), "Je rédige la fiche du bug REQ-34…", "I'm writing the sheet of bug REQ-34…"],
  [
    "ready",
    (w) => readyLine(w, R),
    "La fiche du bug REQ-34 est prête : elle attend votre validation.",
    "The sheet of bug REQ-34 is ready: it awaits your approval.",
  ],
  [
    "sent, urgent",
    (w) => sentLine(w, R, "CAD-12", "urgent"),
    "C'est envoyé : le bug REQ-34 est dans Plane, CAD-12 (priorité urgente).",
    "Sent: bug REQ-34 is in Plane, CAD-12 (priority urgent).",
  ],
  [
    "sent, high",
    (w) => sentLine(w, R, "CAD-12", "high"),
    "C'est envoyé : le bug REQ-34 est dans Plane, CAD-12 (priorité haute).",
    "Sent: bug REQ-34 is in Plane, CAD-12 (priority high).",
  ],
  [
    "sent, medium",
    (w) => sentLine(w, R, "CAD-12", "medium"),
    "C'est envoyé : le bug REQ-34 est dans Plane, CAD-12 (priorité moyenne).",
    "Sent: bug REQ-34 is in Plane, CAD-12 (priority medium).",
  ],
  [
    "sent, low",
    (w) => sentLine(w, R, "CAD-12", "low"),
    "C'est envoyé : le bug REQ-34 est dans Plane, CAD-12 (priorité basse).",
    "Sent: bug REQ-34 is in Plane, CAD-12 (priority low).",
  ],
  [
    "sent, none",
    (w) => sentLine(w, R, "CAD-12", "none"),
    "C'est envoyé : le bug REQ-34 est dans Plane, CAD-12 (priorité aucune).",
    "Sent: bug REQ-34 is in Plane, CAD-12 (priority none).",
  ],
  [
    "sent, without a reference",
    (w) => sentLine(w, R, null, "high"),
    "C'est envoyé : le bug REQ-34 est dans Plane (priorité haute).",
    "Sent: bug REQ-34 is in Plane (priority high).",
  ],
  [
    "sent, a priority this web does not know",
    (w) => sentLine(w, R, "CAD-12", "blocker"),
    "C'est envoyé : le bug REQ-34 est dans Plane, CAD-12.",
    "Sent: bug REQ-34 is in Plane, CAD-12.",
  ],
  [
    "asked to send, 3 steps",
    (w) => askedToSendLine(w, R, 3, "urgent"),
    "L'envoi dans Plane se fait par votre validation : cliquez sur « Valider et envoyer dans Plane ». La fiche du bug REQ-34 partira avec ses 3 étapes et la priorité urgente.",
    "Sending to Plane takes your approval: click « Approve and send to Plane ». The sheet of bug REQ-34 will go with its 3 steps and priority urgent.",
  ],
  [
    "asked to send, 1 step",
    (w) => askedToSendLine(w, R, 1, "medium"),
    "L'envoi dans Plane se fait par votre validation : cliquez sur « Valider et envoyer dans Plane ». La fiche du bug REQ-34 partira avec son étape et la priorité moyenne.",
    "Sending to Plane takes your approval: click « Approve and send to Plane ». The sheet of bug REQ-34 will go with its one step and priority medium.",
  ],
  [
    "fixed, 3 accounts",
    (w) => fixedLine(w, R, "CAD-12", ["ACC-01", "ACC-04", "ACC-07"]),
    "Le bug REQ-34 est corrigé dans Plane (CAD-12). 3 comptes l'avaient signalé : ACC-01, ACC-04, ACC-07 ; vous pouvez les prévenir.",
    "Bug REQ-34 is fixed in Plane (CAD-12). 3 accounts reported it: ACC-01, ACC-04, ACC-07; you can let them know.",
  ],
  [
    "fixed, 1 account",
    (w) => fixedLine(w, R, "CAD-12", ["ACC-04"]),
    "Le bug REQ-34 est corrigé dans Plane (CAD-12). Un compte l'avait signalé : ACC-04 ; vous pouvez le prévenir.",
    "Bug REQ-34 is fixed in Plane (CAD-12). One account reported it: ACC-04; you can let them know.",
  ],
  [
    "fixed, no account",
    (w) => fixedLine(w, R, "CAD-12", []),
    "Le bug REQ-34 est corrigé dans Plane (CAD-12).",
    "Bug REQ-34 is fixed in Plane (CAD-12).",
  ],
  [
    "fixed, without a reference",
    (w) => fixedLine(w, R, null, []),
    "Le bug REQ-34 est corrigé dans Plane.",
    "Bug REQ-34 is fixed in Plane.",
  ],
  [
    "reopened, 2 reports",
    (w) => reopenedLine(w, R, 2),
    "REQ-34 semble revenu : 2 nouveaux signalements depuis la correction. Je le repasse à trier.",
    "REQ-34 seems to be back: 2 new reports since the fix. I'm moving it back to triage.",
  ],
  [
    "reopened, 1 report",
    (w) => reopenedLine(w, R, 1),
    "REQ-34 semble revenu : un nouveau signalement depuis la correction. Je le repasse à trier.",
    "REQ-34 seems to be back: one new report since the fix. I'm moving it back to triage.",
  ],
  // ── Beyond the map ──
  [
    "status applied, back to triage",
    (w) => statusAppliedLine(w, R, "to_triage"),
    "C'est fait : REQ-34 est de nouveau à trier.",
    "Done: REQ-34 is back to triage.",
  ],
  [
    "set aside",
    (w) => w.setAside(R),
    "La fiche du bug REQ-34 est mise de côté : elle reste dans Stories, « De côté », et se reprend quand vous voulez.",
    "The sheet of bug REQ-34 is set aside: it stays in Stories, “Set aside”, and you can take it back whenever you like.",
  ],
  [
    "taken back",
    (w) => w.takenBack(R),
    "La fiche du bug REQ-34 est reprise : elle attend votre validation.",
    "The sheet of bug REQ-34 is taken back: it awaits your approval.",
  ],
  [
    "rejected, before migration 0038",
    (w) => w.rejected(R),
    "Fiche du bug REQ-34 rejetée : rien n'a été envoyé dans Plane.",
    "Sheet of bug REQ-34 rejected: nothing was sent to Plane.",
  ],
  [
    "edited",
    (w) => w.edited(R),
    "C'est noté : la fiche du bug REQ-34 est modifiée.",
    "Noted: the sheet of bug REQ-34 is edited.",
  ],
  [
    "regenerated",
    (w) => w.regenerated(R),
    "Voici une nouvelle rédaction de la fiche du bug REQ-34 : elle attend votre validation.",
    "Here is a new draft of the sheet of bug REQ-34: it awaits your approval.",
  ],
  [
    "deleted",
    (w) => w.deleted(R),
    "C'est fait : la fiche du bug REQ-34 est supprimée. Vous pouvez la remettre avec « Annuler ».",
    "Done: the sheet of bug REQ-34 is deleted. You can bring it back with « Undo ».",
  ],
  [
    "restored",
    (w) => w.restored(R),
    "C'est annulé : la fiche du bug REQ-34 est de retour.",
    "Undone: the sheet of bug REQ-34 is back.",
  ],
  [
    "send failed",
    (w) => w.sendFailed(R),
    "L'envoi du bug REQ-34 dans Plane n'a pas abouti, mais rien n'est perdu : vous pouvez le relancer avec « Réessayer l'envoi ».",
    "Sending bug REQ-34 to Plane did not go through, but nothing is lost: you can try again with « Retry sending ».",
  ],
  ["not waiting", (w) => w.notWaiting, "Cette fiche n'attend plus de décision.", "This sheet no longer awaits a decision."],
  // Flux: a feedback whose bug's sheet was sent leads to that work item (`via: bug`, ADR-123)
  ["backlog via", (w) => w.backlogVia, "fiche du bug envoyée par René", "bug sheet sent by René"],
];

for (const [name, line, fr, en] of CASES) {
  test(`${name}: René's line in French and English`, () => {
    assert.equal(line(BUG_FR), fr);
    assert.equal(line(BUG_EN), en);
  });
}

test("the card's buttons say what the lines name", () => {
  assert.equal(BUG_FR.card.approve, "Valider et envoyer dans Plane");
  assert.equal(BUG_FR.card.retry, "Réessayer l'envoi");
  assert.equal(BUG_FR.card.restore, "Annuler");
  assert.equal(BUG_FR.card.setAside, "Laisser de côté");
  assert.equal(BUG_FR.card.takeBack, "Reprendre");
  assert.equal(BUG_EN.card.approve, "Approve and send to Plane");
  assert.equal(BUG_EN.card.retry, "Retry sending");
  assert.equal(BUG_EN.card.restore, "Undo");
  assert.equal(BUG_EN.card.setAside, "Set aside");
  assert.equal(BUG_EN.card.takeBack, "Take back");
});

test("French and English have the same words", () => {
  const shape = (value: unknown): unknown =>
    typeof value === "object" && value !== null
      ? Object.fromEntries(Object.entries(value).map(([k, v]) => [k, shape(v)]))
      : typeof value;
  assert.deepEqual(shape(BUG_EN), shape(BUG_FR));
});

// ── The card's pure helpers ──

const SHEET: BugSheet = {
  title: "L'export PDF échoue au-delà de 50 pages",
  impact: "Les rapports mensuels ne partent plus.",
  steps: [
    { action: "Ouvrir un rapport de 60 pages", quote: "dès qu'on dépasse 50 pages", feedback_id: 118 },
    { action: "Cliquer sur Exporter en PDF", quote: "le bouton tourne sans fin", feedback_id: 121 },
  ],
  expected: "Le PDF se télécharge.",
  actual: "Le chargement ne finit jamais.",
  module: "reporting",
  severity: "S2",
  accounts: ["ACC-01", "ACC-04"],
  evidence_ids: [118, 121],
  evidence_needs: [],
};

test("the edit starts from the sheet's texts; nothing changed, nothing to save", () => {
  const edit = sheetEditOf(SHEET);
  assert.equal(edit.steps.length, 2);
  assert.equal(sheetEdited(SHEET, edit), false);
  assert.equal(sheetEdited(SHEET, { ...edit, title: `  ${edit.title} ` }), false); // trimmed
  assert.equal(sheetEdited(SHEET, withStepAction(edit, 0, "Ouvrir un rapport de 80 pages")), true);
  assert.equal(SHEET.steps[0].action, "Ouvrir un rapport de 60 pages"); // the sheet is never changed in place
});

test("a step is dropped, never the last one", () => {
  const one = withoutStep(sheetEditOf(SHEET), 0);
  assert.deepEqual(
    one.steps.map((s) => s.feedback_id),
    [121],
  );
  assert.equal(withoutStep(one, 0), one);
  assert.equal(sheetEdited(SHEET, one), true);
});

test("an edit is sent only within the API's lengths; an empty module is none", () => {
  const edit = sheetEditOf(SHEET);
  assert.equal(editValid(edit), true);
  assert.equal(editValid({ ...edit, title: "Bug" }), false);
  assert.equal(editValid({ ...edit, expected: "x".repeat(301) }), false);
  assert.equal(editValid(withStepAction(edit, 1, "  ")), false);
  assert.equal(cleanEdit({ ...edit, module: "  " }).module, null);
});

test("the severity that counts is the PO's when they set one", () => {
  assert.equal(effectiveSeverity({ severity: "S2", override: null }), "S2");
  assert.equal(effectiveSeverity({ severity: "S2", override: "S1" }), "S1");
});

test("an outcome updates the view; the facts stay until the next read", () => {
  const view: SheetView = {
    sheet_id: 7,
    request_id: 34,
    status: "draft",
    waiting: true,
    sheet: SHEET,
    facts: null,
    plane_ref: null,
    push_error: null,
  };
  const outcome: SheetOutcome = {
    run_id: 3,
    sheet_id: 7,
    request_id: 34,
    status: "pushed",
    waiting: false,
    sheet: SHEET,
    plane_issue_id: "uuid-1",
    plane_ref: "CAD-12",
    priority: "high",
  };
  const after = outcomeSheetView(outcome, view);
  assert.equal(after.status, "pushed");
  assert.equal(after.waiting, false);
  assert.equal(after.plane_ref, "CAD-12");
  assert.equal(after.facts, null);
});
