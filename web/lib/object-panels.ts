/**
 * The request and theme panels' pure rules (design-2/object-panels/spec.md, the feedback panel's direction): a page of
 * a request's evidence joined with the needs René read in each feedback (one card per feedback), the feedback flagged
 * as instructions to an AI, where the request stands in the backlog, the tone of a story's state tag, and which of a
 * theme's badges its meta line keeps. Filters and joins on what the API said: no count, no rank, no date computed here.
 * `node --test` runs this file as is: its imports are types only.
 */
import type { EvidenceItem, RequestDetail, RequestNeed, StoryLink, WorkItemLink } from "./product";
import type { StoryState } from "./stories";

// ── Evidence cards ─────────────────────────────────────────────────────────────────────────────────

/** One feedback cited as evidence, with the needs René read in it for this request (reading order). */
export type EvidenceCard = { item: EvidenceItem; needs: RequestNeed[] };

/**
 * The cards of one page of evidence, in the page's order (newest first): each row with the request's needs read in
 * the same feedback, by their position in the reading. A row with no need (a request from before analysis v2) keeps
 * its quote alone.
 */
export function evidenceCards(items: readonly EvidenceItem[], needs: readonly RequestNeed[]): EvidenceCard[] {
  const byFeedback = new Map<number, RequestNeed[]>();
  for (const need of needs) byFeedback.set(need.feedback_id, [...(byFeedback.get(need.feedback_id) ?? []), need]);
  return items.map((item) => ({
    item,
    needs: (byFeedback.get(item.feedback_id) ?? []).toSorted((a, b) => a.position - b.position),
  }));
}

/** The feedback whose words were addressed to an AI, once each, in the needs' order. */
export function flaggedFeedback(needs: readonly Pick<RequestNeed, "feedback_id" | "flagged">[]): number[] {
  return [...new Set(needs.filter((n) => n.flagged).map((n) => n.feedback_id))];
}

// ── The request's route ────────────────────────────────────────────────────────────────────────────

/**
 * Where the request stands in the backlog: matched with an item by the backlog check, else the item René created from
 * its latest pushed story (stories come newest first), else nowhere yet.
 */
export type BacklogLine =
  | { via: "request"; item: WorkItemLink }
  | { via: "story"; item: WorkItemLink; story: number }
  | { via: "none" };

export function backlogLine(request: Pick<RequestDetail, "backlog_match" | "stories">): BacklogLine {
  if (request.backlog_match) return { via: "request", item: request.backlog_match };
  const pushed = request.stories.find((s): s is StoryLink & { plane: WorkItemLink } => s.plane !== null);
  return pushed ? { via: "story", item: pushed.plane, story: pushed.story_id } : { via: "none" };
}

/** A story state's tag (`Panel/Tag` tones): what waits on the PO warns, what went through is firm, the rest quiet. */
export type StoryTone = "neutral" | "muted" | "attention";

export const STORY_TONE: Record<StoryState, StoryTone> = {
  waiting: "attention",
  push_failed: "attention",
  approved: "neutral",
  pushed: "neutral",
  draft: "muted",
  set_aside: "muted",
  deleted: "muted", // never listed (a deleted story leaves every list), named for the type
};

// ── The theme's meta line ──────────────────────────────────────────────────────────────────────────

/**
 * The badges the theme's meta line keeps: only what nothing below says again. Its rise stays; its bug's severity and
 * its feature's backlog state are on its request cards, its flagged count in the callout.
 */
export function themeMetaBadges(theme: { trend: { spike: boolean } }): "rising"[] {
  return theme.trend.spike ? ["rising"] : [];
}
