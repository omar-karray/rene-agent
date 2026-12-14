// A story edited in place (ADR-127 rule 5): the base each marked field is marked against (René's last words, field by
// field), the API's lengths, the story with one field changed, the PO's points beside René's estimate, and what a save
// sends. `node --test`, no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import type { UserStory } from "./product.ts";
import {
  POINT_SCALE,
  TEXT_LENGTHS,
  canAddCriterion,
  canAddItem,
  canRemoveCriterion,
  criterionBase,
  criterionProblem,
  editBody,
  listItemBase,
  partByPo,
  pointsOf,
  reneStory,
  storyByPo,
  textBase,
  textProblem,
  withCriterion,
  withListItem,
  withText,
  withoutCriterion,
  withoutListItem,
} from "./story-edit.ts";

const RENE: UserStory = {
  title: "Exporter le rapport en PDF",
  persona_id: "po",
  as_a: "responsable d'équipe",
  i_want: "exporter le rapport mensuel en PDF",
  so_that: "je le partage sans retouche",
  acceptance_criteria: [
    { given: "un rapport prêt", when: "je clique sur Exporter", then: "un PDF se télécharge" },
    { given: "un rapport vide", when: "je clique sur Exporter", then: "un message le dit" },
  ],
  out_of_scope: ["l'export Excel"],
  dependencies: [],
  open_questions: ["Quel format de page ?"],
  evidence_ids: [3, 7],
} as unknown as UserStory;

const PO: UserStory = { ...RENE, title: "Exporter le rapport mensuel en PDF" } as UserStory;

test("René's last words: the story itself while it is his, his kept text while the PO's words stand", () => {
  assert.equal(reneStory({ story: RENE }), RENE);
  assert.equal(reneStory({ story: RENE, story_rene: null }), RENE);
  assert.equal(reneStory({ story: PO, story_rene: RENE }), RENE);
  assert.equal(storyByPo({ story: RENE, story_rene: null }), false);
  assert.equal(storyByPo({ story: PO, story_rene: RENE }), true);
  // the API sends `story_rene` only when it differs; equal, nothing is the PO's
  assert.equal(storyByPo({ story: RENE, story_rene: RENE }), false);
});

test("each field's base, per field: René's text, a criterion's part, a list's item; '' where René wrote nothing", () => {
  assert.equal(textBase(RENE, "title"), "Exporter le rapport en PDF");
  assert.equal(textBase(RENE, "so_that"), "je le partage sans retouche");
  assert.equal(criterionBase(RENE, 1, "then"), "un message le dit");
  assert.equal(criterionBase(RENE, 2, "given"), ""); // a criterion the PO added: every word theirs
  assert.equal(listItemBase(RENE, "out_of_scope", 0), "l'export Excel");
  assert.equal(listItemBase(RENE, "dependencies", 0), "");
});

test("the points: the PO's beside René's estimate, the PO's only when they differ", () => {
  assert.deepEqual(pointsOf({ points: 5, estimate: { points: 5 } }), { points: 5, rene: 5, byPo: false });
  assert.deepEqual(pointsOf({ points: 8, estimate: { points: 5 } }), { points: 8, rene: 5, byPo: true });
  // no estimate (it failed, or a story drafted before it): the PO's points stand alone
  assert.deepEqual(pointsOf({ points: 3, estimate: null }), { points: 3, rene: null, byPo: true });
  assert.deepEqual(pointsOf({ points: null, estimate: null }), { points: null, rene: null, byPo: false });
  // an older API without `points`: René's estimate
  assert.deepEqual(pointsOf({ estimate: { points: 13 } }), { points: 13, rene: 13, byPo: false });
  assert.deepEqual([...POINT_SCALE], [1, 2, 3, 5, 8, 13, 21]);
});

test("a save sends what changed: the words, the points, both, or nothing", () => {
  assert.equal(editBody(RENE, RENE, 5, 5), null);
  assert.deepEqual(editBody(RENE, PO, 5, 5), { story: PO });
  assert.deepEqual(editBody(RENE, RENE, 5, 8), { points: 8 });
  assert.deepEqual(editBody(RENE, PO, null, 3), { story: PO, points: 3 });
  assert.equal(editBody(RENE, RENE, 5, null), null); // the PO never clears the points
});

test("a field is saved within the API's lengths; a list item only not empty", () => {
  assert.equal(textProblem("Exporter le rapport", TEXT_LENGTHS.title), null);
  assert.deepEqual(textProblem("  PDF ", TEXT_LENGTHS.title), { kind: "short", min: 5 }); // trimmed first
  assert.deepEqual(textProblem("x".repeat(121), TEXT_LENGTHS.title), { kind: "too_long", max: 120 });
  assert.deepEqual(textProblem("   ", TEXT_LENGTHS.as_a), { kind: "empty" });
  assert.equal(textProblem("A"), null); // a list item: any words
  assert.deepEqual(textProblem(""), { kind: "empty" });
  // a criterion: its first part that cannot go, in reading order
  assert.equal(criterionProblem({ given: "un rapport", when: "je clique", then: "il part" }), null);
  assert.deepEqual(criterionProblem({ given: "un rapport", when: "ok", then: "" }), {
    part: "when",
    problem: { kind: "short", min: 3 },
  });
});

test("one field changed, the rest of the story as the server holds it", () => {
  const titled = withText(RENE, "title", "  Exporter le rapport mensuel en PDF ");
  assert.equal(titled.title, "Exporter le rapport mensuel en PDF");
  assert.equal(titled.acceptance_criteria, RENE.acceptance_criteria); // untouched, the same value
  const changed = withCriterion(RENE, 1, { given: "un rapport vide ", when: "je clique sur Exporter", then: "un message le dit" });
  assert.equal(changed.acceptance_criteria[1].given, "un rapport vide");
  assert.equal(changed.acceptance_criteria.length, 2);
  const added = withCriterion(RENE, 2, { given: "un rapport long", when: "j'exporte", then: "le PDF est paginé" });
  assert.equal(added.acceptance_criteria.length, 3);
  assert.equal(added.acceptance_criteria[2].then, "le PDF est paginé");
  assert.equal(withoutCriterion(RENE, 0), null); // two is the fewest the API takes
  assert.equal(withoutCriterion(added, 0)?.acceptance_criteria.length, 2);
  assert.deepEqual(withListItem(RENE, "out_of_scope", 0, " l'export CSV ").out_of_scope, ["l'export CSV"]);
  assert.deepEqual(withListItem(RENE, "dependencies", 0, "Le service PDF").dependencies, ["Le service PDF"]);
  assert.deepEqual(withoutListItem(RENE, "open_questions", 0).open_questions, []);
  assert.equal(RENE.out_of_scope.length, 1); // never in place
});

test("adding and removing stop at the API's bounds", () => {
  assert.equal(canRemoveCriterion(RENE), false);
  assert.equal(canAddCriterion(RENE), true);
  const six = { ...RENE, acceptance_criteria: Array.from({ length: 6 }, () => RENE.acceptance_criteria[0]) };
  assert.equal(canAddCriterion(six), false);
  assert.equal(canRemoveCriterion(six), true);
  assert.equal(canAddItem(RENE, "out_of_scope"), true);
  assert.equal(canAddItem({ ...RENE, out_of_scope: ["a", "b", "c", "d", "e"] }, "out_of_scope"), false);
});

test("whose words each part shows: the PO's only where they differ from René's last ones", () => {
  const view = { story: { ...PO, acceptance_criteria: [...RENE.acceptance_criteria, RENE.acceptance_criteria[0]] }, story_rene: RENE };
  assert.equal(partByPo(view, "title"), true);
  assert.equal(partByPo(view, "as_a"), false);
  assert.equal(partByPo(view, { criterion: 0 }), false);
  assert.equal(partByPo(view, { criterion: 2 }), true); // added by the PO
  assert.equal(partByPo(view, { list: "out_of_scope", index: 0 }), false);
  assert.equal(partByPo({ story: PO, story_rene: null }, "title"), false); // all René's while the API says so
});
