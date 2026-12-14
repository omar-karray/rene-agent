/**
 * The assistant's story lines in English: the twin of `story-lines-fr.ts` (rev 2 layer 4b, conversation map §5.1). The story's
 * own words stay French (generated content); only the assistant's lines change language.
 */

import type { StoryLineWords } from "../story-lines.ts";

export const STORY_LINES_EN: StoryLineWords = {
  drafted: (story) => `Story ${story} is ready: it awaits your approval.`,
  waiting: (request) =>
    `A story already awaits your approval for ${request}: here it is. Would you rather I wrote another one?`,
  drafting: (request) => `Writing the story for ${request}…`,
  draftingAnother: (request) => `Writing another story for ${request}…`,
  proposed: {
    edit: (story, changes) => `Awaiting your decision: edit story ${story} (${changes}).`,
    set_aside: (story) => `Awaiting your decision: set story ${story} aside.`,
    delete: (story) => `Awaiting your decision: delete story ${story}.`,
  },
  fields: {
    title: "the title",
    as_a: "the “as a”",
    i_want: "the “I want”",
    so_that: "the “so that”",
    acceptance_criteria: "the criteria",
    out_of_scope: "the out of scope",
    dependencies: "the dependencies",
    open_questions: "the open questions",
  },
  applied: {
    edit: (story) => `Done: ${story} is edited; it still awaits your approval.`,
    set_aside: (story) => `Done: ${story} is set aside; it stays in Stories, “Set aside”.`,
    delete: (story) => `Done: story ${story} is deleted. You can bring it back with “Undo”.`,
  },
  restored: (story) => `Undone: story ${story} is back.`,
  stale: "This story no longer awaits a decision.",
  goesWith: (story, criteria) => `Story ${story} will go with its ${criteria} criteria and its estimate.`,
  titles: { edit: "Edit the story", set_aside: "Set the story aside", delete: "Delete the story" },
  undo: "Undo",
  undoing: "Undoing…",
};
