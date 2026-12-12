// The backlog's guided cleanup in René's chat (rev 2 layer 4b, LT 5c): every line of a step in French (the API
// transcript's own words, api/tests/assistant/cleanup/test_cleanup_lines.py) and English, and the answers an entry
// offers. `node --test` strips the types; no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  cardOperation,
  cardShown,
  cleanupButtons,
  cleanupCardButtons,
  isCleanup,
  stepLines,
  type CleanupCandidate,
  type CleanupStep,
  type CleanupTold,
  type CleanupView,
} from "./cleanup.ts";
import { CLEANUP_EN } from "./i18n/cleanup-en.ts";
import { CLEANUP_FR } from "./i18n/cleanup-fr.ts";

const c = (kind: CleanupCandidate["kind"], subject: number, over: Partial<CleanupCandidate> = {}): CleanupCandidate => ({
  kind,
  subject,
  into: null,
  similarity: null,
  requests: null,
  aside: null,
  waited_days: null,
  ...over,
});

const WHY: [CleanupCandidate, string, string][] = [
  [
    c("duplicate", 35, { into: 34, similarity: 0.953 }),
    "REQ-35 et REQ-34 disent la même chose (proches à 95 %) : je propose de fusionner REQ-35 dans REQ-34.",
    "REQ-35 and REQ-34 say the same thing (95 % alike): I suggest merging REQ-35 into REQ-34.",
  ],
  [
    c("thin_request", 36),
    "REQ-36 ne porte qu'un seul besoin : je propose de la retirer des demandes. Son besoin : « Sans suite » ou « Plus tard » ?",
    "REQ-36 holds a single need: I suggest taking it out of the requests. Its need: « No follow-up » or « Later »?",
  ],
  [
    c("thin_theme", 14, { requests: 0 }),
    "TH-14 ne contient plus aucune demande : je propose de le supprimer.",
    "TH-14 no longer holds any request: I suggest deleting it.",
  ],
  [
    c("thin_theme", 13, { into: 12, requests: 1 }),
    "TH-13 ne contient qu'une demande : je propose de le fusionner dans TH-12, le thème le plus proche.",
    "TH-13 holds a single request: I suggest merging it into TH-12, the closest theme.",
  ],
  [
    c("homeless_need", 5),
    "Le besoin BES-5 n'est rangé dans aucune demande, et aucune ne lui ressemble : je propose d'en faire une nouvelle demande.",
    "The need BES-5 is in no request, and none looks like it: I suggest making it a new request.",
  ],
  [
    c("waiting_need", 6, { aside: "later", waited_days: 40 }),
    "Le besoin BES-6 est gardé pour plus tard depuis 40 jours : je propose d'en faire une nouvelle demande, ou vous le laissez de côté.",
    "The need BES-6 has been kept for later for 40 days: I suggest making it a new request, or you leave it aside.",
  ],
];

for (const [candidate, fr, en] of WHY) {
  test(`${candidate.kind}: why the card, in French and English`, () => {
    assert.equal(CLEANUP_FR.why(candidate), fr);
    assert.equal(CLEANUP_EN.why(candidate), en);
  });
}

const DECIDED: [CleanupCandidate, Parameters<typeof CLEANUP_FR.decided>[1], string, string][] = [
  [c("duplicate", 35, { into: 34 }), "applied", "C'est fait : REQ-35 a rejoint REQ-34.", "Done: REQ-35 joined REQ-34."],
  [
    c("thin_request", 36),
    "later",
    "C'est fait : REQ-36 est retirée, son besoin gardé pour plus tard.",
    "Done: REQ-36 is taken out, its need kept for later.",
  ],
  [
    c("thin_request", 36),
    "excluded",
    "C'est fait : REQ-36 est retirée, son besoin classé sans suite.",
    "Done: REQ-36 is taken out, its need closed with no follow-up.",
  ],
  [c("thin_theme", 14, { requests: 0 }), "applied", "C'est fait : TH-14 est supprimé.", "Done: TH-14 is deleted."],
  [c("thin_theme", 13, { into: 12 }), "applied", "C'est fait : TH-13 a rejoint TH-12.", "Done: TH-13 joined TH-12."],
  [
    c("homeless_need", 5),
    "applied",
    "C'est fait : le besoin BES-5 a sa nouvelle demande.",
    "Done: the need BES-5 has its new request.",
  ],
  [
    c("homeless_need", 5),
    "edited",
    "C'est fait : le besoin BES-5 a sa nouvelle demande, avec votre titre.",
    "Done: the need BES-5 has its new request, with your title.",
  ],
  [c("waiting_need", 6), "later", "C'est noté : le besoin BES-6 est gardé pour plus tard.", "Noted: the need BES-6 is kept for later."],
  [
    c("waiting_need", 6),
    "excluded",
    "C'est noté : le besoin BES-6 est classé sans suite.",
    "Noted: the need BES-6 is closed with no follow-up.",
  ],
  [
    c("duplicate", 35, { into: 34 }),
    "rejected",
    "Entendu, je laisse tout en l'état : rien n'a changé. Je ne vous le reproposerai pas.",
    "Understood, I leave everything as it is: nothing changed. I won't suggest it again.",
  ],
  [
    c("duplicate", 35, { into: 34 }),
    "skipped",
    "Point passé : il reviendra au prochain ménage.",
    "Point skipped: it comes back at the next cleanup.",
  ],
  [
    c("duplicate", 35, { into: 34 }),
    "stale",
    "Cette carte était périmée (le backlog a changé entre-temps) : rien n'a été appliqué.",
    "This card was stale (the backlog changed meanwhile): nothing was applied.",
  ],
  [
    c("duplicate", 35, { into: 34 }),
    "done",
    "Déjà fait par vous : rien de plus à appliquer.",
    "Already done by you: nothing more to apply.",
  ],
];

for (const [candidate, outcome, fr, en] of DECIDED) {
  test(`${candidate.kind} ${outcome}: what the answer did, in French and English`, () => {
    assert.equal(CLEANUP_FR.decided(candidate, outcome), fr);
    assert.equal(CLEANUP_EN.decided(candidate, outcome), en);
  });
}

test("the entry counts each kind found, in the fixed order", () => {
  const found = { duplicate: 2, thin_request: 1, thin_theme: 0, homeless_need: 1, waiting_need: 0 };
  assert.equal(
    CLEANUP_FR.entry(found),
    "Je fais le ménage dans le backlog : 4 points à revoir (2 doublons, 1 demande à un seul besoin, 1 besoin sans demande). Je vous les propose un par un : vous décidez de chacun.",
  );
  assert.equal(
    CLEANUP_EN.entry(found),
    "I'm tidying the backlog: 4 points to review (2 duplicates, 1 request with a single need, 1 need with no request). I'll show them to you one by one: you decide each.",
  );
});

test("the end says the tally and the points passed over", () => {
  assert.equal(CLEANUP_FR.done({ applied: 2, rejected: 1 }, 0), "Le ménage est fait. Vos décisions : 2 appliqués, 1 ignoré.");
  assert.equal(
    CLEANUP_FR.done({ later: 1 }, 1),
    "Le ménage est fait. Vos décisions : 1 gardé pour plus tard. 1 point n'était plus d'actualité : je l'ai passé.",
  );
  assert.equal(CLEANUP_FR.done({}, 2), "Le ménage est fait. 2 points n'étaient plus d'actualité : je les ai passés.");
  assert.equal(CLEANUP_EN.done({ applied: 2, rejected: 1 }, 0), "The cleanup is done. Your decisions: 2 applied, 1 ignored.");
  assert.equal(CLEANUP_EN.done({}, 1), "The cleanup is done. 1 point no longer applied: I skipped it.");
});

const CARD = c("duplicate", 35, { into: 34, similarity: 0.95 });
function view(status: CleanupView["status"], over: Partial<CleanupView> = {}): CleanupView {
  return { status, progress: null, candidate: null, proposal_id: null, found: {}, tally: {}, moot: 0, last: null, ...over };
}
function told(line: CleanupTold["line"], over: Partial<CleanupTold> = {}): CleanupTold {
  return { line, candidate: null, outcome: null, at: null, of: null, found: {}, tally: {}, moot: 0, left: null, ...over };
}
function step(over: Partial<CleanupStep>): CleanupStep {
  return { flow: "cleanup", move: "open", refused: null, detail: null, told: [], view: null, ...over };
}
const WAITING = view("waiting", { progress: { total: 5, taken: 2, left: 3 }, candidate: CARD, proposal_id: 9 });

test("a step's lines, in order: the answer, a resume, the card; a stop, a crash, nothing to tidy", () => {
  const resumed = step({ move: "resume", told: [told("resumed", { at: 2, of: 5 }), told("card", { candidate: CARD, at: 2, of: 5 })], view: WAITING });
  assert.deepEqual(stepLines(resumed, CLEANUP_FR), [
    "Je reprends le ménage : point 2 sur 5.",
    "Point 2 sur 5 · REQ-35 et REQ-34 disent la même chose (proches à 95 %) : je propose de fusionner REQ-35 dans REQ-34.",
  ]);
  assert.deepEqual(stepLines(resumed, CLEANUP_EN), [
    "I'm resuming the cleanup: point 2 of 5.",
    "Point 2 of 5 · REQ-35 and REQ-34 say the same thing (95 % alike): I suggest merging REQ-35 into REQ-34.",
  ]);
  const stopped = step({ move: "stop", told: [told("stopped", { left: 4 })] });
  assert.deepEqual(stepLines(stopped, CLEANUP_FR), ["Je m'arrête là : il reste 4 points. « Reprendre » revient où vous en étiez."]);
  assert.deepEqual(stepLines(stopped, CLEANUP_EN), ["I'll stop here: 4 points are left. « Resume » goes back where you were."]);
  assert.deepEqual(stepLines(step({ told: [told("crashed")] }), CLEANUP_FR), [
    "Le ménage s'est interrompu sur une erreur de mon côté : rien n'est perdu. « Reprendre » repart du même point.",
  ]);
  assert.deepEqual(stepLines(step({ told: [told("nothing")] }), CLEANUP_EN), ["I see nothing to tidy: the backlog is in order."]);
  assert.deepEqual(stepLines(step({ told: [told("current")] }), CLEANUP_FR), [
    "Le ménage est en cours : voici le point où vous en étiez.",
  ]);
});

test("a refusal comes first; « choose » names the request whose need's fate is asked", () => {
  const thin = view("waiting", { candidate: c("thin_request", 36), proposal_id: 9 });
  const choose = step({ move: "apply", refused: "choose", view: thin });
  assert.deepEqual(stepLines(choose, CLEANUP_FR), ["Pour REQ-36, choisissez le sort de son besoin : « Sans suite » ou « Plus tard » ?"]);
  assert.deepEqual(stepLines(choose, CLEANUP_EN), ["For REQ-36, choose its need's fate: « No follow-up » or « Later »?"]);
  const busy = step({ move: "apply", refused: "busy", view: WAITING });
  assert.equal(
    stepLines(busy, CLEANUP_FR)[0],
    "Une étape du ménage est déjà en cours, ou une autre analyse modifie le backlog. Réessayez dans un instant.",
  );
  for (const refusal of ["not_on_screen", "nothing_waiting", "not_paused", "title", "choice", "unavailable"] as const) {
    assert.ok(stepLines(step({ refused: refusal }), CLEANUP_FR)[0]);
    assert.ok(stepLines(step({ refused: refusal }), CLEANUP_EN)[0]);
  }
});

test("only the latest entry answers: a card waiting, its answers and Passer · Arrêter; stopped or crashed, Reprendre", () => {
  assert.deepEqual(cleanupButtons(step({ view: WAITING }), true), { decide: true, aside: ["skip", "stop"] });
  assert.deepEqual(cleanupButtons(step({ view: WAITING }), false), { decide: false, aside: [] });
  assert.deepEqual(cleanupButtons(step({ view: { ...WAITING, status: "paused" } }), true), { decide: false, aside: ["resume"] });
  assert.deepEqual(cleanupButtons(step({ view: view("crashed") }), true), { decide: false, aside: ["resume"] });
  assert.deepEqual(cleanupButtons(step({ view: view("done") }), true), { decide: false, aside: [] });
  assert.equal(cardShown(step({ view: WAITING })), 9);
  const paused = { ...WAITING, status: "paused" as const };
  assert.equal(cardShown(step({ move: "stop", told: [told("stopped", { left: 3 })], view: paused })), null);
  assert.equal(cardShown(step({ told: [told("card", { candidate: CARD, at: 2, of: 5 })], view: paused })), 9);
  assert.equal(cardShown(step({ view: view("done", { proposal_id: 9 }) })), null);
});

test("each card offers its answers: a need's fate where there is one to choose (LT 5b)", () => {
  assert.equal(cardOperation(c("duplicate", 35, { into: 34 })), "merge");
  assert.equal(cardOperation(c("thin_request", 36)), "delete");
  assert.equal(cardOperation(c("thin_theme", 14)), "delete_theme");
  assert.equal(cardOperation(c("thin_theme", 13, { into: 12 })), "merge_theme");
  assert.equal(cardOperation(c("waiting_need", 6)), "create");
  assert.deepEqual(cleanupCardButtons("delete"), ["excluded", "later", "reject"]);
  assert.deepEqual(cleanupCardButtons("create"), ["apply", "edit", "later", "excluded", "reject"]);
  assert.deepEqual(cleanupCardButtons("merge"), ["apply", "reject"]);
});

test("a cleanup step is told apart by its flow", () => {
  assert.ok(isCleanup({ flow: "cleanup" }));
  assert.ok(!isCleanup({}));
  assert.ok(!isCleanup({ flow: "analysis" }));
});

// The layer 4b join, « no double line »: the card the PO answered stays above, its footer saying « C'est fait … »; the
// next step does not say it again. What the card does not say stays the step's (a need set aside from a new request's
// card, « Ignorer », « Passer »).
test("a decided line the answered card already says is not repeated; the others are", () => {
  const next = told("card", { candidate: CARD, at: 3, of: 5 });
  const after = (outcome: CleanupTold["outcome"], candidate: CleanupCandidate) =>
    stepLines(step({ move: "apply", told: [told("decided", { candidate, outcome }), next], view: WAITING }), CLEANUP_FR);
  const card = "Point 3 sur 5 · REQ-35 et REQ-34 disent la même chose (proches à 95 %) : je propose de fusionner REQ-35 dans REQ-34.";
  for (const outcome of ["applied", "edited", "stale", "done"] as const) {
    assert.deepEqual(after(outcome, c("duplicate", 37, { into: 34 })), [card], outcome);
  }
  assert.deepEqual(after("later", c("thin_request", 36)), [card]); // « Pas une demande » applied, the need kept for later
  assert.deepEqual(after("later", c("homeless_need", 5)), ["C'est noté : le besoin BES-5 est gardé pour plus tard.", card]);
  assert.deepEqual(after("rejected", c("duplicate", 37, { into: 34 })), [
    "Entendu, je laisse tout en l'état : rien n'a changé. Je ne vous le reproposerai pas.",
    card,
  ]);
  assert.deepEqual(after("skipped", c("duplicate", 37, { into: 34 })), ["Point passé : il reviendra au prochain ménage.", card]);
});
