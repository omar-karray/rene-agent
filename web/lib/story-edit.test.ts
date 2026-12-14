// The story's edit mode (board 7, ADR-127 rule 5): the base each marked field is marked against (René's last words,
// field by field), the PO's points beside René's estimate, and what « Enregistrer » sends. `node --test`, no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import type { UserStory } from "./product.ts";
import {
  POINT_SCALE,
  criterionBase,
  editBody,
  listItemBase,
  pointsOf,
  reneStory,
  storyByPo,
  textBase,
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

test("« Enregistrer » sends what changed: the words, the points, both, or nothing", () => {
  assert.equal(editBody(RENE, RENE, 5, 5), null);
  assert.deepEqual(editBody(RENE, PO, 5, 5), { story: PO });
  assert.deepEqual(editBody(RENE, RENE, 5, 8), { points: 8 });
  assert.deepEqual(editBody(RENE, PO, null, 3), { story: PO, points: 3 });
  assert.equal(editBody(RENE, RENE, 5, null), null); // the PO never clears the points
});
