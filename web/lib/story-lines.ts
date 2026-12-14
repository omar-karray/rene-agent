/**
 * René's stories in the chat (rev 2 layer 4b, plan L5; conversation map §5.1), on the web's side of the API's
 * `assistant/skills/story/lines.py` and `tools/writes/story_cards.py`:
 *
 * - a story card's line, by code (`story_line` on the `draft_story` chip, and on code's own answer after the PO's
 *   « oui »): « La story US-s est prête : elle attend votre validation. », or the waiting one handed back with the offer
 *   of another; written here in the PO's locale from its data (the API's French is the transcript's);
 * - the line while a draft is written: « Je rédige la story de REQ-m… », « Je rédige une autre story pour REQ-m… »;
 * - René's cards on a story (`story_proposal`: edit, set aside, delete): their line, the edit's before → after, where the
 *   card stands now (read from the story itself: a story is no change operation, it keeps no proposal row, ADR-114),
 *   and the PO's words to apply it with the story's own routes;
 * - what the send will carry, said before the PO's click (L5.6): the send itself stays their button (hard rule 4).
 *
 * No React, no fetch: `node --test` reads it as it is (lib/story-lines.test.ts).
 */

import type { UserStory } from "./product";

/** A story card's line: a new draft, another one beside a waiting draft, or the waiting one handed back. */
export type StoryLineCode = "drafted" | "another" | "waiting";
export type StoryLine = { line: StoryLineCode; story_id: number; request_id: number; story: string; request: string };

/** The words of a story an edit may change; the persona, the evidence, the problem stay code's. */
export const STORY_FIELDS = [
  "title",
  "as_a",
  "i_want",
  "so_that",
  "acceptance_criteria",
  "out_of_scope",
  "dependencies",
  "open_questions",
] as const;
export type StoryField = (typeof STORY_FIELDS)[number];

export type StoryProposalKind = "edit" | "set_aside" | "delete";
/** René's card on a story, as the chip carries it; `changed`, `before`, `after`: an edit's. */
export type StoryProposal = {
  kind: StoryProposalKind;
  story_id: number;
  request_id: number;
  line: string;
  changed?: StoryField[];
  before?: UserStory;
  after?: UserStory;
};

/** Where a card stands: to decide, applied (the story says so), or past (the story moved on without it). */
export type StoryCardState = "waiting" | "applied" | "stale";

/** A story as these rules read it (`StoryView`, narrowed). */
export type StoryNow = { status: string; waiting: boolean; story: UserStory; deleted_at?: string | null };

export type StoryLineWords = {
  drafted: (story: string) => string;
  waiting: (request: string) => string;
  drafting: (request: string) => string;
  draftingAnother: (request: string) => string;
  proposed: {
    edit: (story: string, changes: string) => string;
    set_aside: (story: string) => string;
    delete: (story: string) => string;
  };
  /** What an edit changes, as its line names it (« le titre, les critères »). */
  fields: Record<StoryField, string>;
  /** The line once applied: René's words of the outcome. */
  applied: {
    edit: (story: string) => string;
    set_aside: (story: string) => string;
    delete: (story: string) => string;
  };
  restored: (story: string) => string;
  /** Past: the story moved on (decided, edited elsewhere) before the card was applied. */
  stale: string;
  /** Before the send (L5.6): what goes to Plane with the PO's click. */
  goesWith: (story: string, criteria: number) => string;
  /** The card's title, by kind. */
  titles: Record<StoryProposalKind, string>;
  undo: string;
  undoing: string;
};

const CODES: readonly string[] = ["drafted", "another", "waiting"];
const KINDS: readonly string[] = ["edit", "set_aside", "delete"];
/** A card a thread kept from before the set-aside (migration 0038) said `reject`: it reads as setting aside. */
const LEGACY_KINDS: Readonly<Record<string, StoryProposalKind>> = { reject: "set_aside" };

/** A story line read from the API, or null when it is not one. */
export function storyLineOf(raw: unknown): StoryLine | null {
  if (typeof raw !== "object" || raw === null) return null;
  const { line, story_id, request_id, story, request } = raw as Record<string, unknown>;
  if (typeof line !== "string" || !CODES.includes(line)) return null;
  if (typeof story_id !== "number" || typeof request_id !== "number") return null;
  if (typeof story !== "string" || typeof request !== "string") return null;
  return { line: line as StoryLineCode, story_id, request_id, story, request };
}

/** René's card on a story read from the API, or null when it is not one. */
export function storyProposalOf(raw: unknown): StoryProposal | null {
  if (typeof raw !== "object" || raw === null) return null;
  const { kind: told, story_id, request_id, line, changed, before, after } = raw as Record<string, unknown>;
  const kind = typeof told === "string" ? (LEGACY_KINDS[told] ?? told) : told;
  if (typeof kind !== "string" || !KINDS.includes(kind)) return null;
  if (typeof story_id !== "number" || typeof request_id !== "number" || typeof line !== "string") return null;
  const fields = Array.isArray(changed) ? changed.filter((f): f is StoryField => STORY_FIELDS.includes(f)) : undefined;
  if (kind === "edit" && (!fields?.length || typeof before !== "object" || typeof after !== "object")) return null;
  return {
    kind: kind as StoryProposalKind,
    story_id,
    request_id,
    line,
    ...(kind === "edit" ? { changed: fields, before: before as UserStory, after: after as UserStory } : {}),
  };
}

/** A story card's line in the PO's locale. */
export function storyLineText(line: StoryLine, w: StoryLineWords): string {
  return line.line === "waiting" ? w.waiting(line.request) : w.drafted(line.story);
}

/** While `draft_story` runs: its line, from the call's arguments (`request` the request's id, `autre`); null if none. */
export function draftingLine(args: Record<string, unknown>, w: StoryLineWords): string | null {
  const request = typeof args.request === "number" ? `REQ-${args.request}` : typeof args.request === "string" ? args.request : null;
  if (request === null || !/^REQ-\d+$/.test(request)) return null;
  return args.autre === true ? w.draftingAnother(request) : w.drafting(request);
}

const storyKey = (p: StoryProposal) => `US-${p.story_id}`;

/** The card's line in the PO's locale: « En attente de votre décision : modifier la story US-s (le titre). » */
export function proposedText(p: StoryProposal, w: StoryLineWords): string {
  if (p.kind !== "edit") return w.proposed[p.kind](storyKey(p));
  return w.proposed.edit(storyKey(p), (p.changed ?? []).map((f) => w.fields[f]).join(", "));
}

/** The line once the card is applied. */
export function appliedText(p: StoryProposal, w: StoryLineWords): string {
  return w.applied[p.kind](storyKey(p));
}

const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

/** Whether `story` holds the words of `side` (the edit's before or after) on every field the edit changes. */
function holds(story: UserStory, side: UserStory, fields: readonly StoryField[]): boolean {
  return fields.every((f) => same(story[f], side[f]));
}

/**
 * Where the card stands, from the story as it is now (null: gone). An edit is applied once the story holds its
 * words, waiting while it still holds the words it was proposed on; a set-aside once set aside; a delete once deleted.
 * Anything else: the story moved on, the card is past.
 */
export function cardState(p: StoryProposal, now: StoryNow | null): StoryCardState {
  if (p.kind === "delete") {
    if (now === null || now.deleted_at) return "applied";
    return now.status === "draft" || now.status === "set_aside" ? "waiting" : "stale";
  }
  if (now === null || now.deleted_at) return "stale";
  if (p.kind === "set_aside") {
    if (now.status === "set_aside") return "applied";
    return now.waiting ? "waiting" : "stale";
  }
  const fields = p.changed ?? [];
  if (p.after && holds(now.story, p.after, fields)) return "applied";
  return now.waiting && p.before && holds(now.story, p.before, fields) ? "waiting" : "stale";
}

/** The story an applied edit sends (`POST /stories/{id}/resume`, `edit`): the story as it is, the edit's fields set. */
export function editedStory(now: UserStory, p: StoryProposal): UserStory {
  const after = p.after ?? now;
  const changes = Object.fromEntries((p.changed ?? []).map((f) => [f, after[f]]));
  return { ...now, ...changes };
}

/** One field of an edit, before and after, as lines to show (a criterion in one line). */
export function fieldLines(story: UserStory, field: StoryField, criterion: (c: { given: string; when: string; then: string }) => string): string[] {
  const value = story[field];
  if (field === "acceptance_criteria") return story.acceptance_criteria.map(criterion);
  return Array.isArray(value) ? (value as string[]) : [String(value)];
}
