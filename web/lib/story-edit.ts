/**
 * A story's edit mode (board 7, ADR-127 rule 5), pure: what each marked field is marked against, the PO's points beside
 * the estimate, and what « Enregistrer » sends (`POST /stories/{id}/resume`, `edit`, `lib/api.ts` `editStory`).
 *
 * The base is the assistant's last text for the story, field by field: `story_rene` (api/app/stories/graphs/runner.py
 * `rene_story`, read from the story's own checkpoint history) while the PO's words stand, the story itself when every
 * word is still the assistant's, as needs serve `statement_rene` (lib/written-by.ts `statementBase`). A criterion or a
 * list item the assistant never wrote has "" for its base: every word the PO's.
 *
 * The points: the story's `points` are the PO's once they set them; the assistant's stay in `estimate.points`.
 * Types only are imported: `node --test` reads it as it is (story-edit.test.ts).
 */
import type { Criterion, UserStory } from "./product";

/** The estimate's scale (api/app/stories/estimation/scale.py `Points`): the PO picks their points on it. */
export const POINT_SCALE = [1, 2, 3, 5, 8, 13, 21] as const;

type Kept = { story: UserStory; story_rene?: UserStory | null };

/** The assistant's last words for the story: its kept text while the PO's words stand, else the story itself. */
export function reneStory(view: Kept): UserStory {
  return view.story_rene ?? view.story;
}

/** Whether some of the words shown are the PO's (their band, their « Vous » chip). */
export function storyByPo(view: Kept): boolean {
  return view.story_rene != null && JSON.stringify(view.story_rene) !== JSON.stringify(view.story);
}

export type TextField = "title" | "as_a" | "i_want" | "so_that";
export type ListField = "out_of_scope" | "dependencies" | "open_questions";

/** A one-text field's base. */
export function textBase(rene: UserStory, field: TextField): string {
  return rene[field];
}

/** A criterion part's base, by its place; "" for a criterion the assistant never wrote. */
export function criterionBase(rene: UserStory, index: number, part: keyof Criterion): string {
  return rene.acceptance_criteria[index]?.[part] ?? "";
}

/** A list item's base, by its place; "" for an item the assistant never wrote. */
export function listItemBase(rene: UserStory, field: ListField, index: number): string {
  return rene[field][index] ?? "";
}

export type PointsShown = { points: number | null; rene: number | null; byPo: boolean };

/** The points shown, the assistant's estimate beside them, and whether they are the PO's. */
export function pointsOf(view: { points?: number | null; estimate: { points: number } | null }): PointsShown {
  const rene = view.estimate?.points ?? null;
  const points = view.points ?? rene;
  return { points, rene, byPo: points !== null && points !== rene };
}

/**
 * What « Enregistrer » sends: the story when its words changed, the points when the PO picked others; null when
 * nothing changed (the button stays off).
 */
export function editBody(
  before: UserStory,
  after: UserStory,
  pointsBefore: number | null,
  points: number | null,
): { story?: UserStory; points?: number } | null {
  const story = JSON.stringify(before) !== JSON.stringify(after) ? after : undefined;
  const picked = points !== null && points !== pointsBefore ? points : undefined;
  if (story === undefined && picked === undefined) return null;
  return { ...(story ? { story } : {}), ...(picked !== undefined ? { points: picked } : {}) };
}
