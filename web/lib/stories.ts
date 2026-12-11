/**
 * Pure helpers of the Stories screen (TV.1, review §8.6): which tab a story sits in, its state in the PO's words,
 * the « Lot » groups of the review queue, a batch's progress, the fields the PO changed. Filters and equalities on
 * what the API said, never a count the API did not give. Types only are imported, so `node --test` runs them as they
 * are (stories.test.ts).
 */
import type { BatchReport, StoryListItem, StoryStatus, UserStory } from "./product";

/**
 * Where a story stands for the PO: its status, with three states of its own. `waiting`: a draft paused at the review;
 * `push_failed`: approved, the push to Plane failed (« Validée, envoi à reprendre »); `deleted`: the PO deleted it
 * (rev 2, ADR-114), read by id only, since it leaves every list.
 */
export type StoryState = StoryStatus | "waiting" | "push_failed" | "deleted";

export function storyState(story: {
  status: StoryStatus;
  waiting?: boolean;
  push_error?: string | null;
  deleted_at?: string | null;
}): StoryState {
  if (story.deleted_at) return "deleted";
  if (story.waiting) return "waiting";
  if (story.status === "approved" && story.push_error) return "push_failed";
  return story.status;
}

/** The tabs, one question each: what waits for me, what must be sent again, what went to Plane, what I rejected. */
export const STORY_TABS = ["waiting", "resend", "sent", "rejected", "all"] as const;
export type StoryTab = (typeof STORY_TABS)[number];

const IN_TAB: Record<StoryTab, (story: StoryListItem) => boolean> = {
  waiting: (s) => s.waiting,
  resend: (s) => storyState(s) === "push_failed",
  // Approved without an error: the push is under way, or ended before TV.1 recorded errors.
  sent: (s) => s.status === "pushed" || (s.status === "approved" && !s.push_error),
  rejected: (s) => s.status === "rejected",
  all: () => true,
};

/** A tab's rows, in the API's order (newest first). */
export function inTab(stories: readonly StoryListItem[], tab: StoryTab): StoryListItem[] {
  return stories.filter(IN_TAB[tab]);
}

/** The tab a PO lands on: what waits for her, else what must be sent again, else every story. */
export function landingTab(stories: readonly StoryListItem[]): StoryTab {
  if (stories.some(IN_TAB.waiting)) return "waiting";
  if (stories.some(IN_TAB.resend)) return "resend";
  return "all";
}

/**
 * Rows cut into consecutive groups of one batch (null: drafted alone), in the order given: the review queue reads
 * « Lot RUN-812 · 5 stories » above the stories one batch drafted.
 */
export function batchGroups(rows: readonly StoryListItem[]): { batch: number | null; rows: StoryListItem[] }[] {
  const groups: { batch: number | null; rows: StoryListItem[] }[] = [];
  for (const row of rows) {
    const batch = row.batch_run_id ?? null;
    const last = groups[groups.length - 1];
    if (last && last.batch === batch) last.rows.push(row);
    else groups.push({ batch, rows: [row] });
  }
  return groups;
}

/**
 * How far a batch has gone: the requests it has dealt with (drafted or failed) out of the N asked. A skip is not a
 * draft: the batch moves to the next request of the plan. `done` never exceeds `total`.
 */
export function batchProgress(report: Pick<BatchReport, "drafted" | "failed" | "requested">): { done: number; total: number } {
  const done = report.drafted + report.failed;
  return { done: Math.min(done, report.requested), total: report.requested };
}

/** Whether a batch is still running (its report is followed until it is not). */
export function batchRunning(report: Pick<BatchReport, "status"> | null | undefined): boolean {
  return report?.status === "running";
}

/** The editable fields of a story, in the editor's order. */
export const EDITABLE_FIELDS = [
  "title",
  "as_a",
  "i_want",
  "so_that",
  "acceptance_criteria",
  "out_of_scope",
  "dependencies",
  "open_questions",
] as const satisfies readonly (keyof UserStory)[];
export type EditableField = (typeof EDITABLE_FIELDS)[number];

/** The fields whose value differs from the draft: each gets its « modifié » marker. */
export function editedFields(draft: UserStory, edits: UserStory): Set<EditableField> {
  return new Set(EDITABLE_FIELDS.filter((field) => JSON.stringify(draft[field]) !== JSON.stringify(edits[field])));
}
