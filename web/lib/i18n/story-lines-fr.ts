/**
 * The assistant's story lines in French (rev 2 layer 4b, conversation map §5.1): the words of `lib/story-lines.ts`, the same as
 * the API's (`assistant/skills/story/lines.py`, the transcript's). Keys only, « vous ». The English twin is
 * `story-lines-en.ts`; both are walked by `lib/story-lines.test.ts`.
 */

import type { StoryLineWords } from "../story-lines.ts";

export const STORY_LINES_FR: StoryLineWords = {
  drafted: (story) => `La story ${story} est prête : elle attend votre validation.`,
  waiting: (request) =>
    `Une story attend déjà votre validation pour ${request} : la voici. Souhaitez-vous plutôt que j'en rédige une autre ?`,
  drafting: (request) => `Je rédige la story de ${request}…`,
  draftingAnother: (request) => `Je rédige une autre story pour ${request}…`,
  proposed: {
    edit: (story, changes) => `En attente de votre décision : modifier la story ${story} (${changes}).`,
    set_aside: (story) => `En attente de votre décision : laisser la story ${story} de côté.`,
    delete: (story) => `En attente de votre décision : supprimer la story ${story}.`,
  },
  fields: {
    title: "le titre",
    as_a: "le « en tant que »",
    i_want: "le « je veux »",
    so_that: "le « afin que »",
    acceptance_criteria: "les critères",
    out_of_scope: "le hors périmètre",
    dependencies: "les dépendances",
    open_questions: "les questions ouvertes",
  },
  applied: {
    edit: (story) => `C'est fait : ${story} est modifiée ; elle attend toujours votre validation.`,
    set_aside: (story) => `C'est fait : ${story} est mise de côté ; elle reste dans Stories, « De côté ».`,
    delete: (story) => `C'est fait : la story ${story} est supprimée. Vous pouvez la remettre avec « Annuler ».`,
  },
  restored: (story) => `C'est annulé : la story ${story} est de retour.`,
  stale: "Cette story n'attend plus de décision.",
  goesWith: (story, criteria) => `La story ${story} partira avec ses ${criteria} critères et son estimation.`,
  titles: { edit: "Modifier la story", set_aside: "Laisser la story de côté", delete: "Supprimer la story" },
  undo: "Annuler",
  undoing: "Annulation…",
};
