/**
 * A story edited in place (ADR-127 rule 5, the analysis's way: one field at a time, owner 2026-12-14), pure: what each
 * marked field is marked against, the API's lengths, the story with one field changed, the PO's points beside the
 * estimate, and what a save sends (`POST /stories/{id}/resume`, `edit`, `lib/api.ts` `editStory`).
 *
 * The base is the assistant's last text for the story, field by field: `story_rene` (api/app/stories/graphs/runner.py
 * `rene_story`, read from the story's own checkpoint history) while the PO's words stand, the story itself when every
 * word is still the assistant's, as needs serve `statement_rene` (lib/written-by.ts `statementBase`). A criterion or a
 * list item the assistant never wrote has "" for its base: every word the PO's.
 *
 * A save sends the story the server holds now with that one change (`withText`, `withCriterion`, …): a field the
 * assistant rewrote meanwhile elsewhere in the story is kept. The points: the story's `points` are the PO's once they
 * set them; the assistant's stay in `estimate.points`.
 * It imports `product.ts` by its file name: `node --test` reads both as they are (story-edit.test.ts).
 */
import { MAX_CRITERIA, MAX_LIST, MIN_CRITERIA, type Criterion, type UserStory } from "./product.ts";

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
 * What a save sends: the story when its words changed, the points when the PO picked others; null when nothing changed
 * (the save stays off).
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

// ── One field at a time ─────────────────────────────────────────────────────────────────────────────────────────

/** A text's lengths, as the API checks them (api/app/stories/model.py `UserStory`, `Criterion`). */
export type Lengths = { min: number; max: number };

export const TEXT_LENGTHS: Record<TextField, Lengths> = {
  title: { min: 5, max: 120 },
  as_a: { min: 3, max: 150 },
  i_want: { min: 5, max: 300 },
  so_that: { min: 5, max: 300 },
};

export const CRITERION_PARTS = ["given", "when", "then"] as const;

export const CRITERION_LENGTHS: Record<keyof Criterion, Lengths> = {
  given: { min: 3, max: 300 },
  when: { min: 3, max: 300 },
  then: { min: 3, max: 400 },
};

/** Why a field cannot be saved as typed; a list item has no lengths of its own, only not empty. */
export type FieldProblem = { kind: "short"; min: number } | { kind: "too_long"; max: number } | { kind: "empty" };

export function textProblem(text: string, lengths?: Lengths): FieldProblem | null {
  const n = text.trim().length;
  if (n === 0) return { kind: "empty" };
  if (lengths && n < lengths.min) return { kind: "short", min: lengths.min };
  if (lengths && n > lengths.max) return { kind: "too_long", max: lengths.max };
  return null;
}

/** A criterion's first problem, part by part; null when it can be saved. */
export function criterionProblem(criterion: Criterion): { part: keyof Criterion; problem: FieldProblem } | null {
  for (const part of CRITERION_PARTS) {
    const problem = textProblem(criterion[part], CRITERION_LENGTHS[part]);
    if (problem) return { part, problem };
  }
  return null;
}

/** The story with one text changed (trimmed). */
export function withText(story: UserStory, field: TextField, value: string): UserStory {
  return { ...story, [field]: value.trim() };
}

/** The story with one criterion changed, or added at the end (`index` = their count). */
export function withCriterion(story: UserStory, index: number, criterion: Criterion): UserStory {
  const trimmed = { given: criterion.given.trim(), when: criterion.when.trim(), then: criterion.then.trim() };
  const criteria = [...story.acceptance_criteria];
  criteria[Math.min(index, criteria.length)] = trimmed;
  return { ...story, acceptance_criteria: criteria };
}

/** The story without a criterion; null when it holds the fewest the API takes. */
export function withoutCriterion(story: UserStory, index: number): UserStory | null {
  if (story.acceptance_criteria.length <= MIN_CRITERIA) return null;
  return { ...story, acceptance_criteria: story.acceptance_criteria.filter((_, i) => i !== index) };
}

/** The story with one list item changed, or added at the end (`index` = their count). */
export function withListItem(story: UserStory, field: ListField, index: number, value: string): UserStory {
  const items = [...story[field]];
  items[Math.min(index, items.length)] = value.trim();
  return { ...story, [field]: items };
}

export function withoutListItem(story: UserStory, field: ListField, index: number): UserStory {
  return { ...story, [field]: story[field].filter((_, i) => i !== index) };
}

export function canAddCriterion(story: UserStory): boolean {
  return story.acceptance_criteria.length < MAX_CRITERIA;
}

export function canRemoveCriterion(story: UserStory): boolean {
  return story.acceptance_criteria.length > MIN_CRITERIA;
}

export function canAddItem(story: UserStory, field: ListField): boolean {
  return story[field].length < MAX_LIST;
}

/** Whether the words shown for one part are the PO's: they differ from the assistant's last ones there. */
export function partByPo(view: Kept, part: TextField | { criterion: number } | { list: ListField; index: number }): boolean {
  if (!storyByPo(view)) return false;
  const rene = reneStory(view);
  const story = view.story;
  if (typeof part === "string") return rene[part] !== story[part];
  if ("criterion" in part) {
    return JSON.stringify(rene.acceptance_criteria[part.criterion] ?? null) !== JSON.stringify(story.acceptance_criteria[part.criterion]);
  }
  return (rene[part.list][part.index] ?? null) !== story[part.list][part.index];
}
