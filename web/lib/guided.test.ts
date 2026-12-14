// The guided analysis's pure rules (lib/guided.ts): what the chat lists, when it moves on by itself, which answers an
// entry offers, and every line René says of a step (conversation map §3.10, verbatim in French; the English twin
// walked beside it). `node --test` strips the types; no network, no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  analyseCommand,
  askChoices,
  betweenOf,
  endParts,
  finalRoute,
  routedCounts,
  routeWhere,
  stageCard,
  stageLines,
  askLine,
  askOpen,
  canStart,
  startedLines,
  isCurrent,
  movedLine,
  notesShown,
  progressShare,
  replacedCard,
  rereadCard,
  refusalLine,
  resumesItself,
  saidOf,
  stateLines,
  stepButtons,
  storyLines,
  passedItems,
  tallyItems,
  type CardAnswer,
  type GuidedAsked,
  type GuidedStep,
  type GuidedStory,
  type GuidedTook,
  type GuidedView,
  type GuidedWords,
  type NeedRoute,
  type Routed,
} from "./guided.ts";
import { GUIDED_EN } from "./i18n/guided-en.ts";
import { GUIDED_FR } from "./i18n/guided-fr.ts";

const FR: GuidedWords = GUIDED_FR;
const EN: GuidedWords = GUIDED_EN;

function view(over: Partial<GuidedView>): GuidedView {
  return {
    status: "waiting",
    unread: 4,
    partial: 0,
    progress: { total: 4, taken: 1, left: 3 },
    feedback_id: 1,
    proposal_id: 10,
    step: 1,
    steps: 1,
    notes: [],
    reread_failed: false,
    seen: [],
    tally: {},
    claimed: [],
    pause: null,
    run_id: 7,
    ...over,
  };
}

test("the tally lists only what happened, in a fixed order", () => {
  assert.deepEqual(tallyItems({ stale: 1, applied: 2, rejected: 0, skipped: 3 }), [
    { outcome: "applied", n: 2 },
    { outcome: "skipped", n: 3 },
  ]);
  assert.deepEqual(tallyItems({}), []);
});

test("« Vos décisions » counts only the PO's: a card passed over is said apart, a replaced one not at all", () => {
  // the analysis changed under a card, or another person took its feedback: code passed it, the PO decided nothing
  assert.deepEqual(tallyItems({ stale: 2 }), []);
  assert.deepEqual(passedItems({ stale: 2 }), [{ outcome: "stale", n: 2 }]);
  // René's card replaced the session's, and the PO validated his: one click, one decision (not « 1 remplacée » beside)
  assert.deepEqual(tallyItems({ applied: 1, replaced: 1 }), [{ outcome: "applied", n: 1 }]);
  assert.deepEqual(passedItems({ applied: 1, replaced: 1 }), []);
  // « déjà faite par vous »: the PO made the change on a page, their decision
  assert.deepEqual(tallyItems({ done: 1 }), [{ outcome: "done", n: 1 }]);
  assert.equal(FR.passedLabel, "Sans votre décision");
  assert.equal(EN.passedLabel, "Without your decision");
});

test("only a quiet pause resumes by itself, and never once the PO asked to stop", () => {
  const quiet = view({ status: "paused", pause: { reason: "quiet", detail: null } });
  assert.equal(resumesItself(quiet, false), true);
  assert.equal(resumesItself(quiet, true), false);
  assert.equal(resumesItself(view({ status: "paused", pause: { reason: "po", detail: null } }), false), false);
  assert.equal(resumesItself(view({ status: "paused", pause: { reason: "provider", detail: "down" } }), false), false);
  assert.equal(resumesItself(view({}), false), false);
  assert.equal(resumesItself(undefined, false), false);
});

test("a session starts when none waits and something is unread", () => {
  assert.equal(canStart(view({ status: "idle" })), true);
  assert.equal(canStart(view({ status: "done" })), true);
  assert.equal(canStart(view({ status: "done", unread: 0 })), false);
  assert.equal(canStart(view({ status: "waiting" })), false);
  assert.equal(canStart(view({ status: "paused" })), false);
});

test("progress is the share of the queue taken", () => {
  assert.equal(progressShare({ total: 4, taken: 1, left: 3 }), 0.25);
  assert.equal(progressShare({ total: 0, taken: 0, left: 0 }), 0);
  assert.equal(progressShare(null), 0);
});

/** A chat entry (TC.37) showing the session as `view(over)` is. */
function step(over: Partial<GuidedView>): GuidedStep {
  return { move: "open", refused: null, detail: null, view: view(over) };
}

test("a chat entry offers its card, « Passer » and « Arrêter » while the session waits on its proposal", () => {
  assert.deepEqual(stepButtons(step({}), view({})), { decide: true, aside: ["skip", "stop"] });
});

test("a paused entry offers « Reprendre » only while the session is still paused there", () => {
  const paused = { status: "paused" as const, pause: { reason: "po" as const, detail: null } };
  assert.deepEqual(stepButtons(step(paused), view(paused)), { decide: false, aside: ["resume"] });
  assert.deepEqual(stepButtons(step(paused), view({})), { decide: false, aside: [] });
});

test("a step that crashed offers « Reprendre », and a step under way offers nothing", () => {
  const crashed = { status: "crashed" as const };
  assert.deepEqual(stepButtons(step(crashed), view(crashed)), { decide: false, aside: ["resume"] });
  const running = { status: "running" as const };
  assert.deepEqual(stepButtons(step(running), view(running)), { decide: false, aside: [] });
});

test("an entry the session moved past offers nothing: another proposal, another feedback, the panel's step", () => {
  const none = { decide: false, aside: [] };
  assert.deepEqual(stepButtons(step({}), view({ proposal_id: 11 })), none);
  assert.deepEqual(stepButtons(step({}), view({ progress: { total: 4, taken: 2, left: 2 } })), none);
  assert.deepEqual(stepButtons(step({}), view({ feedback_id: 2 })), none);
  assert.deepEqual(stepButtons(step({}), undefined), none);
});

test("a finished entry, or a refusal with no session, offers nothing", () => {
  const done = { status: "done" as const, proposal_id: null, step: 0 };
  assert.deepEqual(stepButtons(step(done), view(done)), { decide: false, aside: [] });
  assert.equal(isCurrent({ move: "open", refused: "unavailable", detail: null, view: null }, view({})), false);
});

// ── Rev 2 layer 4a: the tally, the card's answers, René's question ──────────────────────────────────

test("the tally lists « plus tard » and « sans suite » after the outcomes before them", () => {
  assert.deepEqual(tallyItems({ excluded: 1, applied: 1, replaced: 2, later: 3 }), [
    { outcome: "applied", n: 1 },
    { outcome: "later", n: 3 },
    { outcome: "excluded", n: 1 },
  ]);
  assert.equal(FR.tally.later(1), "1 gardé pour plus tard");
  assert.equal(FR.tally.later(2), "2 gardés pour plus tard");
  assert.equal(FR.tally.excluded(2), "2 sans suite");
  assert.equal(FR.tally.replaced(2), "2 remplacées");
});

test("each card answer says the PO's words: the five buttons, and the need they rewrote", () => {
  const said = (answer: CardAnswer) => saidOf(answer, FR);
  assert.equal(said({ action: "apply" }), "Valider");
  assert.equal(said({ action: "later" }), "Plus tard");
  assert.equal(said({ action: "excluded" }), "Sans suite");
  assert.equal(said({ action: "reread" }), "Réanalyser");
  assert.equal(said({ action: "edit", title: "Export PDF" }), "Modifier : « Export PDF »");
  assert.equal(said({ action: "edit_need", statement: "Exporter le Gantt" }), "Modifier le besoin : « Exporter le Gantt »");
  assert.equal(said({ action: "edit_need", statement: "Exporter le Gantt", kind: "bug" }), "Modifier le besoin : « Exporter le Gantt » (bug)");
  assert.equal(said({ action: "edit_need", kind: "feature" }), "Modifier le besoin : fonctionnalité");
  assert.equal(saidOf({ action: "later" }, EN), "Later");
});

test("René's question about the card (a typed « non ») shows no second card: its two answers stand for it", () => {
  const asked: GuidedAsked = { kind: "ask_aside", new: [], partial: [], feedback_ids: [], need: null, proposal_id: 10 };
  const entry = { ...step({}), asked };
  assert.deepEqual(stepButtons(entry, view({})), { decide: false, aside: [] });
  assert.equal(askLine(asked, FR), "Souhaitez-vous le garder pour plus tard, ou le classer sans suite ?");
  assert.deepEqual(
    askChoices(asked, FR).map((c) => [c.label, c.said, c.button]),
    [
      ["Plus tard", "Plus tard", { action: "later", proposal_id: 10 }],
      ["Sans suite", "Sans suite", { action: "excluded", proposal_id: 10 }],
    ],
  );
  assert.equal(askOpen(entry, view({})), true);
  assert.equal(askOpen(entry, view({ status: "paused", pause: { reason: "po", detail: null } })), false);
});

test("the bare « analyse » asks new or partial, with code's counts and the first five listed", () => {
  const asked: GuidedAsked = {
    kind: "ask_scope",
    new: Array.from({ length: 12 }, (_, i) => 100 + i),
    partial: [2, 3, 5, 8],
    feedback_ids: [],
    need: null,
    proposal_id: null,
  };
  assert.equal(
    askLine(asked, FR),
    "12 nouveaux retours et 4 retours partiels attendent (FB-100, FB-101, FB-102, FB-103, FB-104…). Je commence par les nouveaux, ou je reprends d'abord les partiels ?",
  );
  assert.equal(
    askLine({ ...asked, new: [1], partial: [2] }, FR),
    "1 nouveau retour et 1 retour partiel attendent (FB-1, FB-2). Je commence par les nouveaux, ou je reprends d'abord les partiels ?",
  );
  // Two choices with code's counts, each a typed button: « Ouvrir » on its scope.
  assert.deepEqual(
    askChoices(asked, FR).map((c) => [c.label, c.said, c.button]),
    [
      ["Les 12 nouveaux", "Les nouveaux", { action: "open", scope: "new" }],
      ["Les 4 partiels", "Les partiels", { action: "open", scope: "partial" }],
    ],
  );
  const idle = { status: "idle" as const, progress: null, feedback_id: null, proposal_id: null, step: 0, steps: 0 };
  const entry: GuidedStep = { ...step(idle), asked };
  assert.equal(askOpen(entry, view(idle)), true);
  assert.equal(askOpen(entry, view({})), false); // the session started since: the question is answered
  assert.equal(askOpen({ ...entry, view: null }, undefined), true);
  // A later message answered it, or moved on: the question no longer waits.
  assert.equal(askOpen(entry, view(idle), false), false);
});

test("« je le réanalyse ? »: the feedback already analysed, or the need the PO validated, answered Oui / Non", () => {
  const asked: GuidedAsked = { kind: "ask_reanalyse", new: [], partial: [], feedback_ids: [7], need: null, proposal_id: null };
  assert.equal(askLine(asked, FR), "FB-7 est déjà analysé. Souhaitez-vous que je le réanalyse ?");
  assert.equal(
    askLine({ ...asked, feedback_ids: [7, 9] }, FR),
    "FB-7 et FB-9 sont déjà analysés. Souhaitez-vous que je les réanalyse ?",
  );
  assert.equal(
    askLine({ ...asked, need: "Exporter le planning en CSV" }, FR),
    "Vous aviez validé le besoin « Exporter le planning en CSV » de FB-7. Souhaitez-vous que je le relise quand même ? Rien ne changera sans votre accord.",
  );
  // « Oui » reads them again (`open`, named, `again`); « Non » closes the question.
  assert.deepEqual(
    askChoices({ ...asked, feedback_ids: [7, 9] }, FR).map((c) => [c.label, c.said, c.button]),
    [
      ["Oui", "Oui", { action: "open", named: [7, 9], again: true }],
      ["Non", "Non", { action: "dismiss" }],
    ],
  );
});

test("« Non » to René's question moves nothing, and says so alone", () => {
  const idle = { status: "idle" as const, progress: null, feedback_id: null, proposal_id: null, step: 0, steps: 0 };
  const dismissed = told({}, { move: "dismiss" }, idle);
  assert.equal(movedLine(dismissed, FR), "Entendu : je n'y touche pas.");
  assert.equal(movedLine(dismissed, EN), "Understood: I leave it as it is.");
  assert.deepEqual(said(dismissed), []);
});

// ── Rev 2 layer 4a: the refusals about named feedback (§3.10 A, G) ─────────────────────────────────

function refused(refusal: GuidedStep["refused"], ids: number[] = [], detail: string | null = null): GuidedStep {
  return { move: "open", refused: refusal, detail, feedback_ids: ids, view: null };
}

test("a named feedback that cannot be taken is said by its key, one or several", () => {
  assert.equal(refusalLine(refused("not_found", [999]), FR), "Je ne trouve pas FB-999 : pouvez-vous vérifier le numéro ?");
  assert.equal(
    refusalLine(refused("not_found", [998, 999]), FR),
    "Je ne trouve pas FB-998 et FB-999 : pouvez-vous vérifier les numéros ?",
  );
  assert.equal(
    refusalLine(refused("claimed", [4]), FR),
    "FB-4 est en cours d'analyse par un autre utilisateur : réessayez quand il sera libéré.",
  );
  assert.equal(
    refusalLine(refused("hors_analyse", [4]), FR),
    "FB-4 est hors analyse. Souhaitez-vous que je le remette dans l'analyse pour l'analyser ?",
  );
  assert.equal(
    refusalLine(refused("hors_analyse", [4, 5, 6]), FR),
    "FB-4, FB-5 et FB-6 sont hors analyse. Souhaitez-vous que je les remette dans l'analyse pour les analyser ?",
  );
});

test("the other refusals say §3.10's lines, a refused title with its problem", () => {
  assert.equal(
    refusalLine(refused("busy"), FR),
    "Une étape de l'analyse est déjà en cours (ici, dans le panneau de Flux ou ailleurs). Réessayez dans un instant, quand elle sera terminée.",
  );
  assert.equal(
    refusalLine(refused("not_on_screen"), FR),
    "Cette proposition n'est plus celle à l'écran : la session a avancé depuis. Voici la proposition en cours.",
  );
  assert.equal(refusalLine(refused("not_paused"), FR), "La session n'est pas arrêtée : rien à reprendre.");
  assert.equal(
    refusalLine(refused("title", [], "empty"), FR),
    "Ce titre n'a pas pu être retenu : rien n'a été appliqué. le titre est vide.",
  );
  assert.equal(refusalLine(step({}), FR), null);
});

// ── Rev 2 layer 4a: René's story of a step (§3.10 B, C, E) ─────────────────────────────────────────

function took(over: Partial<GuidedTook> = {}): GuidedTook {
  return { feedback_id: 4, kind: "need", needs: 1, proposals: 1, joins: 1, creates: 0, flagged: false, read_failed: false, again: false, ...over };
}

function told(over: Partial<GuidedStory>, entry: Partial<GuidedStep> = {}, at: Partial<GuidedView> = {}): GuidedStep {
  const story: GuidedStory = { answered: null, queued: null, took: [], another: false, found: null, ...over };
  return { move: "open", refused: null, detail: null, story, view: view({ feedback_id: 4, ...at }), ...entry };
}

const said = (entry: GuidedStep, w: GuidedWords = FR) => storyLines(entry, w);

test("what a feedback held is said when René takes it: needs, a bug, nothing, orders, a failed reading", () => {
  assert.deepEqual(said(told({ took: [took()] })), ["J'ai analysé FB-4 : j'y trouve 1 besoin."]);
  assert.deepEqual(said(told({ took: [took({ needs: 3, proposals: 3 })] })), [
    "J'ai analysé FB-4 : j'y trouve 3 besoins. Je commence par le premier.",
  ]);
  assert.deepEqual(said(told({ took: [took({ kind: "bug" })] })), ["J'ai analysé FB-4 : c'est un bug, j'y trouve 1 besoin."]);
  assert.deepEqual(said(told({ took: [took({ kind: "question", needs: 0, proposals: 0 })] })), [
    "J'ai analysé FB-4 : rien à vous proposer.",
  ]);
  assert.deepEqual(said(told({ took: [took({ kind: "flagged", flagged: true })] })), [
    "J'ai analysé FB-4 : j'y trouve 1 besoin. Attention : ce retour contient des consignes qui me sont adressées. Je les ignore.",
  ]);
  assert.deepEqual(said(told({ took: [took({ kind: "flagged", flagged: true, needs: 0, proposals: 0 })] })), [
    "J'ai analysé FB-4 : rien à vous proposer. Attention : ce retour contient des consignes qui me sont adressées. Je les ignore.",
  ]);
  assert.deepEqual(said(told({ took: [took({ kind: "question", needs: 0, proposals: 0, read_failed: true })] })), [
    "Je n'ai pas réussi à lire FB-4 correctement, même après un second essai : il reste nouveau, rien n'est perdu.",
  ]);
});

test("a compliment is completed with the account and the key sentence; an older entry lets the feedback's kind decide", () => {
  const [praise] = said(told({ took: [took({ kind: "compliment", needs: 0, proposals: 0 })] }));
  assert.deepEqual(praise, { praise: true, head: "J'ai analysé FB-4 : ", feedbackId: 4, warned: "", known: true });
  const [older] = said(told({ took: [{ ...took({ needs: 0, proposals: 0 }), kind: undefined }] }));
  assert.equal(typeof older === "object" && older.known, false);
});

test("the PO's answer is said first: Valider, Modifier, Plus tard, Sans suite, Réanalyser, Passer, « remplacée »", () => {
  const answered = (outcome: string, over: Record<string, unknown> = {}, entry: Partial<GuidedStep> = {}) =>
    said(
      told(
        { answered: { outcome, operation: null, need: null, request: null, title: null, ...over } as GuidedStory["answered"] },
        entry,
      ),
    );
  assert.deepEqual(answered("applied", { operation: "place", need: "Exporter en CSV", request: "REQ-272" }), [
    "C'est fait : le besoin « Exporter en CSV » rejoint REQ-272.",
  ]);
  assert.deepEqual(answered("edited", { operation: "create", title: "Export CSV" }), [
    "C'est fait : la demande « Export CSV » est créée avec votre titre.",
  ]);
  assert.deepEqual(answered("later"), ["C'est noté, je le garde pour plus tard : il reviendra avec les besoins en attente."]);
  assert.deepEqual(answered("excluded"), ["Entendu, ce besoin est classé sans suite : je ne vous le proposerai plus."]);
  assert.deepEqual(answered("replaced"), ["Je remplace cette proposition par la mienne :"]);
  assert.deepEqual(answered("skipped"), ["Retour passé : ses besoins restants sont gardés pour plus tard."]);
  assert.deepEqual(answered("reread"), ["Je relis FB-4…"]);
  assert.deepEqual(answered("stale"), ["La proposition était périmée (l'analyse a changé entre-temps) : rien n'a été appliqué."]);
  assert.deepEqual(answered("rejected"), ["Proposition ignorée."]); // « Ignorer » on a card parked before rev 2
  assert.deepEqual(answered("rejected", {}, { move: "edit_need" }), []); // the reworded need's card says it
  assert.equal(FR.answered.skipped(3), "Retour passé : ses 3 besoins restants sont gardés pour plus tard.");
  assert.equal(FR.answered.skipped(1), "Retour passé : son besoin restant est gardé pour plus tard.");
});

test("after an answer, the next feedback; after « Réanalyser », the feedback read again", () => {
  const answered = { outcome: "applied" as const, operation: null, need: null, request: null, title: null };
  assert.deepEqual(said(told({ answered, took: [took({ feedback_id: 5 })] })), [
    "Proposition appliquée.",
    "Retour suivant. J'ai analysé FB-5 : j'y trouve 1 besoin.",
  ]);
  const reread = { ...answered, outcome: "reread" as const };
  assert.deepEqual(said(told({ answered: reread, took: [took({ needs: 2, proposals: 2, again: true })] }, { move: "reread" })), [
    "Je relis FB-4…",
    "J'ai relu FB-4 : j'y trouve 2 besoins. Je commence par le premier.",
  ]);
  assert.deepEqual(said(told({ another: true })), ["Ce retour porte une autre proposition :"]);
  assert.deepEqual(said(told({ queued: 9 })), [
    "Une proposition sur FB-4 attend encore votre décision : FB-9 sera analysé juste après.",
  ]);
});

test("a feedback another person analyses is passed over, said when the session starts", () => {
  const at = { claimed: [{ feedback_id: 9, by: "guided-analysis:bob" }] };
  assert.deepEqual(said(told({ took: [took()] }, {}, at)), [
    "FB-9 est en cours d'analyse par un autre utilisateur : je passe au suivant.",
    "J'ai analysé FB-4 : j'y trouve 1 besoin.",
  ]);
  assert.deepEqual(said(told({}, { move: "apply" }, at)), []);
});

test("the end: what was found, what was set aside, the feedback that held orders", () => {
  const found = { feedback: 3, needs: 4, joins: 3, creates: 1, flagged: [7] };
  const done = { status: "done" as const, proposal_id: null, step: 0, tally: { applied: 2, later: 2, excluded: 1 } };
  assert.deepEqual(said(told({ found }, {}, done)), [
    "J'ai analysé 3 retours et trouvé 4 besoins (3 rejoignent des demandes existantes, 1 nouvelle demande).",
    "Parmi eux : 2 gardés pour plus tard, 1 sans suite.",
    "FB-7 contenait des consignes qui m'étaient adressées : je les ai ignorées, et rien n'est rédigé à partir de ces mots.",
  ]);
  const one = { ...done, tally: { later: 1, excluded: 1 } };
  assert.equal(said(told({ found: { ...found, flagged: [] } }, {}, one))[1], "Parmi eux : 1 gardé pour plus tard, 1 sans suite.");
  assert.deepEqual(said(told({ found: { feedback: 2, needs: 0, joins: 0, creates: 0 } }, {}, done)), [
    "J'ai analysé 2 retours : rien à ranger.",
  ]);
  assert.deepEqual(stateLines(told({ found }, {}, done), FR), ["La file est terminée."]);
  assert.deepEqual(stateLines(told({}, {}, { ...done, progress: null }), FR), ["Aucun retour à analyser : tous sont analysés."]);
});

test("a refused step tells no story", () => {
  assert.deepEqual(said({ ...told({ took: [took()] }), refused: "busy" }), []);
});

// ── Rev 2 layer 4a: where the session stands (§3.10 C, G) ──────────────────────────────────────────

test("« Arrêter » says the feedback left in the queue", () => {
  const stopped = { status: "paused" as const, pause: { reason: "po" as const, detail: null } };
  assert.deepEqual(stateLines(told({}, { move: "stop", remaining: 3 }, stopped), FR), [
    "Session arrêtée : « Reprendre » revient où vous en étiez.",
    "Il reste 3 retours dans la file.",
  ]);
  assert.deepEqual(stateLines(told({}, { move: "stop", remaining: 1 }, stopped), FR)[1], "Il reste 1 retour dans la file.");
  const provider = { status: "paused" as const, pause: { reason: "provider" as const, detail: "down" } };
  assert.deepEqual(stateLines(told({}, { remaining: 3 }, provider), FR), [
    "Le serveur du modèle ne répond plus pour le moment : dès qu'il répond, « Reprendre » relit le même retour.",
  ]);
  const quiet = { status: "paused" as const, pause: { reason: "quiet" as const, detail: null } };
  assert.deepEqual(stateLines(told({}, {}, quiet), FR), [
    "Quelques retours passés sans rien à proposer : « Reprendre » continue la file.",
  ]);
});

test("a crashed step, a wait for the model, a reread that failed", () => {
  assert.deepEqual(stateLines(told({}, {}, { status: "crashed" }), FR), [
    "L'analyse de FB-4 s'est interrompue, mais rien n'est perdu : « Reprendre » la relance.",
  ]);
  assert.deepEqual(stateLines(told({}, {}, { status: "running", waiting_model: true }), FR), [
    "Le modèle termine l'analyse d'un autre utilisateur : je commence dès qu'il est libre.",
  ]);
  assert.deepEqual(stateLines(told({}, {}, { status: "running" }), FR), []);
  const failed = told({ rereading: 4, reread_failed: { feedback_id: 4, reason: "read_invalid" } }, { move: "reread" }, { reread_failed: true });
  assert.deepEqual(stateLines(failed, FR), [
    "La relecture de FB-4 n'a pas abouti : la lecture n'était pas valide, même après un second essai. Rien n'est perdu, la proposition précédente reste en attente.",
  ]);
  assert.deepEqual(said(failed), ["Je relis FB-4…"]);
  // An entry written before the story said why: the view's flag alone.
  assert.deepEqual(stateLines(told({}, { move: "reread" }, { reread_failed: true }), FR), [
    "La relecture de FB-4 n'a pas abouti. Rien n'est perdu, la proposition précédente reste en attente.",
  ]);
  assert.deepEqual(stateLines(told({}, {}, { status: "crashed", feedback_id: null }), FR), [
    "L'analyse de ce retour s'est interrompue, mais rien n'est perdu : « Reprendre » la relance.",
  ]);
});

test("a note the story already said is not listed again", () => {
  const failed = told({ took: [took({ read_failed: true })] }, {}, { notes: ["read_failed", "flagged_only"] });
  assert.deepEqual(notesShown(failed), ["flagged_only"]);
  assert.deepEqual(notesShown(told({}, {}, { notes: ["read_failed"] })), ["read_failed"]);
});

test("an entry written before René told his steps says what the answer did", () => {
  const older = (move: GuidedStep["move"]) => movedLine({ move, refused: null, detail: null, view: null }, FR);
  assert.equal(older("apply"), "Proposition appliquée.");
  assert.equal(older("skip"), "Retour passé : ses besoins restants sont gardés pour plus tard.");
  assert.equal(older("open"), null);
  assert.equal(movedLine(told({}), FR), null);
});

// ── The English twin ────────────────────────────────────────────────────────────────────────────────

test("every line has its English twin, with the same keys and counts", () => {
  const stopped = { status: "paused" as const, pause: { reason: "po" as const, detail: null } };
  const cases: GuidedStep[] = [
    told({ took: [took({ kind: "bug" })] }),
    told({ took: [took({ read_failed: true })] }),
    told({ answered: { outcome: "later", operation: null, need: null, request: null, title: null } }),
    told({ answered: { outcome: "excluded", operation: null, need: null, request: null, title: null } }),
    told({}, { move: "stop", remaining: 2 }, stopped),
  ];
  for (const entry of cases) {
    const fr = [...said(entry), ...stateLines(entry, FR)];
    const en = [...said(entry, EN), ...stateLines(entry, EN)];
    assert.equal(en.length, fr.length);
    en.forEach((line, i) => assert.notEqual(line, fr[i]));
  }
  assert.deepEqual(said(told({ took: [took({ kind: "bug" })] }), EN), ["I analysed FB-4: it's a bug, I find 1 need in it."]);
  assert.equal(stateLines(told({}, { move: "stop", remaining: 2 }, stopped), EN)[1], "2 feedback are left in the queue.");
  assert.equal(refusalLine(refused("not_found", [998, 999]), EN), "I cannot find FB-998 and FB-999: could you check the numbers?");
  const asked: GuidedAsked = { kind: "ask_scope", new: [1, 2], partial: [3], feedback_ids: [], need: null, proposal_id: null };
  assert.equal(
    askLine(asked, EN),
    "2 new and 1 partial feedback are waiting (FB-1, FB-2, FB-3). Shall I start with the new ones, or take up the partial ones first?",
  );
});

// ── Rev 2 layer 4a, step 2: A's fields wired (the API's `guided.lines.payload`) ──────────────────────

test("a start says the named feedback left out as analysed, the order of several, and the scope it took", () => {
  const started = (entry: Partial<GuidedStep>, at: Partial<GuidedView> = {}) => startedLines(told({}, entry, at), FR);
  assert.deepEqual(started({ feedback_ids: [9], analysed: [7] }), ["FB-7 est déjà analysé : je m'occupe donc de FB-9."]);
  assert.deepEqual(started({ feedback_ids: [9, 12], analysed: [7, 8] }), [
    "FB-7 et FB-8 sont déjà analysés : je m'occupe donc de FB-9 et FB-12.",
  ]);
  assert.deepEqual(started({ feedback_ids: [9, 12, 3] }), ["J'analyse FB-9, FB-12 et FB-3, dans cet ordre."]);
  assert.deepEqual(started({ feedback_ids: [9] }), []);
  assert.deepEqual(started({ scope: "new" }), ["J'analyse les 4 nouveaux retours."]);
  assert.deepEqual(started({ scope: "new" }, { progress: { total: 1, taken: 1, left: 0 } }), ["J'analyse le 1 nouveau retour."]);
  assert.deepEqual(started({ scope: "partial" }, { progress: { total: 2, taken: 1, left: 1 } }), ["Je reprends les 2 retours partiels."]);
  assert.deepEqual(started({ scope: "partial" }, { progress: { total: 1, taken: 1, left: 0 } }), ["Je reprends le 1 retour partiel."]);
  // Not at a decision, nor when René asked or code refused.
  assert.deepEqual(started({ move: "apply", scope: "new" }), []);
  assert.deepEqual(started({ scope: "new", refused: "busy" }), []);
  // The story opens with them.
  assert.deepEqual(said(told({ took: [took({ feedback_id: 9 })] }, { feedback_ids: [9], analysed: [7] })), [
    "FB-7 est déjà analysé : je m'occupe donc de FB-9.",
    "J'ai analysé FB-9 : j'y trouve 1 besoin.",
  ]);
  assert.deepEqual(startedLines(told({}, { scope: "new" }), EN), ["I analyse the 4 new feedback."]);
});

test("the answer says another person decided first, a bug placed and where to find it, the needs « Passer » kept", () => {
  const base = { operation: null, need: null, request: null, title: null };
  const answered = (over: Record<string, unknown>) =>
    said(told({ answered: { ...base, ...over } as GuidedStory["answered"] }, { move: "apply" }));
  assert.deepEqual(answered({ outcome: "stale", by_other: true }), [
    "Un autre utilisateur vient de décider ce besoin : rien n'a été appliqué.",
  ]);
  assert.deepEqual(answered({ outcome: "applied", operation: "place", need: "L'export plante", request: "REQ-31", kind: "bug" }), [
    "C'est fait : le bug « L'export plante » rejoint REQ-31 ; vous le retrouverez trié par gravité dans Priorisation › Bugs.",
  ]);
  assert.deepEqual(answered({ outcome: "applied", operation: "place", need: "Exporter", request: "REQ-31", kind: "feature" }), [
    "C'est fait : le besoin « Exporter » rejoint REQ-31.",
  ]);
  assert.deepEqual(answered({ outcome: "skipped", aside: 1 }), ["Retour passé : son besoin restant est gardé pour plus tard."]);
  assert.deepEqual(answered({ outcome: "skipped", aside: 3 }), ["Retour passé : ses 3 besoins restants sont gardés pour plus tard."]);
  assert.deepEqual(answered({ outcome: "skipped", aside: 0 }), ["Retour passé : ses besoins restants sont gardés pour plus tard."]);
});

test("« Réanalyser » says the feedback read again from `rereading`, before any decision", () => {
  const answered = { outcome: "reread" as const, operation: null, need: null, request: null, title: null };
  assert.deepEqual(said(told({ rereading: 6, answered }, { move: "reread" })), ["Je relis FB-6…"]);
  assert.deepEqual(said(told({ rereading: 6 }, { move: "reread" }), EN), ["I am reading FB-6 again…"]);
});

test("the feedback passed over are this step's own (`story.claimed`), at a decision too", () => {
  const claimed = [{ feedback_id: 11, by: "guided-analysis:bob" }];
  assert.deepEqual(said(told({ claimed, took: [took({ feedback_id: 12 })] }, { move: "apply" })), [
    "FB-11 est en cours d'analyse par un autre utilisateur : je passe au suivant.",
    "J'ai analysé FB-12 : j'y trouve 1 besoin.",
  ]);
  // The session's older ones are not this step's: said once, when they were passed over.
  const earlier = { claimed: [{ feedback_id: 9, by: "guided-analysis:bob" }] };
  assert.deepEqual(said(told({ claimed: [] }, {}, earlier)), []);
});

test("the end's aside line counts the needs found (`found.later`, `found.excluded`), not the session's tally", () => {
  const done = { status: "done" as const, proposal_id: null, step: 0, tally: { later: 5, excluded: 5 } };
  const found = { feedback: 2, needs: 3, joins: 3, creates: 0, later: 1, excluded: 0 };
  assert.deepEqual(said(told({ found }, {}, done))[1], "Parmi eux : 1 gardé pour plus tard.");
  assert.equal(said(told({ found: { ...found, later: 0 } }, {}, done)).length, 1);
});

test("a refused need edit says so; a named refusal with no key says « ce retour »", () => {
  assert.equal(
    refusalLine(refused("statement", [], "need 3 is not on this card"), FR),
    "Cette reformulation n'a pas pu être retenue : rien n'a été appliqué.",
  );
  assert.equal(
    refusalLine(refused("claimed"), FR),
    "Ce retour est en cours d'analyse par un autre utilisateur : réessayez quand il sera libéré.",
  );
  assert.equal(refusalLine(refused("statement"), EN), "This rewording could not be kept: nothing was applied.");
});

test("an edited need of a new request names which need (`need`)", () => {
  assert.equal(saidOf({ action: "edit_need", statement: "Exporter", need: 42 }, FR), "Modifier le besoin : « Exporter »");
});

test("the chat is sent the skill's command on the feedback the PO asked for (the feed's « Analyser », the panel)", () => {
  assert.equal(analyseCommand("FB-501"), "/analyser FB-501");
  assert.equal(analyseCommand("FB-501 FB-502"), "/analyser FB-501 FB-502");
});

test("« Modifier le besoin » is said in the thread: the edit taken into account, in both locales (René logic 2)", () => {
  const edited = told({ need_edited: true, took: [] }, { move: "edit_need" });
  assert.deepEqual(said(edited), ["J'ai pris en compte votre modification du besoin : je vous propose à nouveau où il va."]);
  assert.deepEqual(said(edited, EN), ["I have taken your edit of the need into account: here is where I propose it goes now."]);
  // an entry written before the line: nothing said, as before
  assert.deepEqual(said(told({ took: [] }, { move: "edit_need" })), []);
});

test("« Réanalyser » names the card it re-proposed in place of; the earlier card follows it (René logic 2)", () => {
  const first = told({}, {}, { proposal_id: 11 });
  const again = told({ rereading: 4, reread_card: 11 }, { move: "reread" }, { proposal_id: 12 });
  const twice = told({ rereading: 4, reread_card: 12 }, { move: "reread" }, { proposal_id: 13 });
  assert.equal(rereadCard(again), 11);
  assert.equal(rereadCard(first), null);
  assert.equal(rereadCard(told({ rereading: 4, reread_card: 11 }, { move: "reread", refused: "busy" })), null);
  const replaced = new Map([
    [11, again],
    [12, twice],
  ]);
  // the first card shows the newest proposal of the reread chain, with that step's view (its buttons, its bar)
  assert.equal(replacedCard(first, replaced), twice);
  assert.equal(replacedCard(again, replaced), twice);
  assert.equal(replacedCard(told({}, {}, { proposal_id: 99 }), replaced).view?.proposal_id, 99);
  // a reread that failed keeps the same card: no loop
  const failed = told({ rereading: 4, reread_card: 11 }, { move: "reread" }, { proposal_id: 11 });
  assert.equal(replacedCard(first, new Map([[11, failed]])), failed);
});

// ── The two-step analysis (ADR-127, board 5) ─────────────────────────────────────────────────────────

const routed = (n: number, to: Routed["to"], request: number | null, done = true): Routed => ({
  need: 100 + n,
  n,
  to,
  request,
  opened: to === "new",
  by: "rene",
  done,
});

test("the end line says each need, the placed ones first, then those that wait (board 5)", () => {
  const all = [routed(1, "request", 306), routed(2, "later", null), routed(3, "new", 372)];
  const told = { told: "routes_validated" as const, feedback_id: 931, routed: all };
  assert.deepEqual(stageLines(told, FR), [
    "C'est fait : le besoin 1 rejoint REQ-306, le besoin 3 ouvre REQ-372, le besoin 2 attend.",
  ]);
  assert.deepEqual(stageLines(told, EN), ["Done: need 1 joins REQ-306, need 3 opens REQ-372, need 2 waits."]);
  assert.deepEqual(endParts([routed(1, "request", 306, false)], FR), [
    "le besoin 1 avait changé entre-temps : rien n'est appliqué",
  ]);
  assert.deepEqual(routedCounts(all), { placed: 2, later: 1, excluded: 0, answered: 0, stale: 0 });
});

test("a need the documentation answers: « reste sans demande : déjà possible », last; nothing written says so", () => {
  const answered = { ...routed(2, "answered", null), resolution: "exists" as const };
  const all = [routed(1, "request", 306), answered];
  assert.deepEqual(stageLines({ told: "routes_validated", feedback_id: 931, routed: all }, FR), [
    "C'est fait : le besoin 1 rejoint REQ-306, le besoin 2 reste sans demande : déjà possible.",
  ]);
  const shipped = { ...routed(1, "answered", null), resolution: "shipped" as const };
  assert.deepEqual(stageLines({ told: "routes_validated", feedback_id: 931, routed: [shipped] }, FR), [
    "Rien à ranger : le besoin 1 reste sans demande : déjà livré.",
  ]);
  assert.deepEqual(stageLines({ told: "routes_validated", feedback_id: 931, routed: [shipped] }, EN), [
    "Nothing to place: need 1 stays without a request: already shipped.",
  ]);
  assert.equal(routeWhere({ to: "answered", request: null, kind: null, resolution: "exists" }, FR), "déjà possible");
  assert.deepEqual(routedCounts(all), { placed: 1, later: 0, excluded: 0, answered: 1, stale: 0 });
});

test("step 2 with nothing left to route: every need was placed on a page while step 1 waited", () => {
  assert.deepEqual(stageLines({ told: "settled_meanwhile", feedback_id: 931 }, FR), [
    "Plus rien à ranger pour FB-931 : ses besoins ont été rangés entre-temps.",
  ]);
});

test("a need's change is told back by code, its number as the card shows it", () => {
  const noted = (operation: string, extra: object = {}) =>
    stageLines({ told: "noted", feedback_id: 931, operation, n: 2, ...extra }, FR, { known_limit: "Limite connue" });
  assert.deepEqual(noted("edit_need", { after: "Exporter le Gantt" }), ["Noté : vous avez reformulé le besoin 2."]);
  assert.deepEqual(noted("edit_need", { after: "bug" }), ["Noté : le besoin 2 est maintenant un bug."]);
  assert.deepEqual(noted("delete_need"), ["Besoin 2 retiré."]);
  assert.deepEqual(noted("judge_need", { after: "known_limit" }), ["Noté : vous jugez le besoin 2 « Limite connue »."]);
  assert.deepEqual(noted("release", { choice: "later" }), [
    "Besoin 2 : plus tard, selon vous. Il revient avec les besoins à traiter de FB-931.",
  ]);
});

test("the PO's route is kept beside René's, and said as theirs", () => {
  const route: NeedRoute = {
    need: 7,
    n: 3,
    near: 290,
    suggested: { to: "request", request: 290, kind: null, title: null, draft: null, theme: null, why: null },
    chosen: { to: "new", request: null, kind: "feature", title: "Export PDF", draft: null, theme: null, why: null },
    why: null,
  };
  assert.equal(finalRoute(route).to, "new");
  const told = { told: "routed_one" as const, feedback_id: 931, route: { n: 3, to: "new" as const, request: null, kind: "feature" as const, title: "Export PDF", by_rene: false } };
  assert.deepEqual(stageLines(told, FR), [
    "Besoin 3 : une nouvelle demande, selon vous. Je propose le titre « Export PDF » ; il se modifie dans le panneau.",
  ]);
});

test("a step's card shows while its step waits; between two feedback, « Retour suivant » takes the next", () => {
  const needs: GuidedStep = { move: "open", refused: null, detail: null, view: view({ proposal_id: null, stage: "needs" }) };
  assert.deepEqual(stageCard(needs), { kind: "needs", feedbackId: 1 });
  assert.deepEqual(stepButtons(needs, view({ proposal_id: null, stage: "needs" })), { decide: false, aside: [] });
  const paused = view({ status: "paused", proposal_id: null, pause: { reason: "between", detail: null }, next_feedback: 2 });
  const between: GuidedStep = { move: "validate", refused: null, detail: null, view: paused };
  assert.equal(stageCard(between), null);
  assert.deepEqual(betweenOf(between, paused), { next: 2 });
  assert.deepEqual(stateLines(between, FR), []);
});
