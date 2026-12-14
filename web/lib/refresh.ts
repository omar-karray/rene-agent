/**
 * What a write refreshes, whoever made it and wherever (owner, 2026-12-14: « the panel, the pages and the chat read
 * the same sources and show the same state at once »). One table, used by every path that learns of a write:
 * - the page's own mutations (`lib/changes.ts`: `useApply`, `useUndo`, `useRename`, a story card's write);
 * - the page's stream (`live/live-stream.tsx`): the PO's own change made elsewhere (`after`: another tab, the chat, a
 *   card decided, a guided step) and every other change (`changed`: René's or a run's writes, another person's);
 * - René's chat (`lib/assistant.ts`): a typed « oui » (`decide_proposal`), a guided step, a story drafted.
 * A screen's query whose key starts with one of the views' heads below goes stale and is read again; no screen keeps a
 * copy of the server's rows in its own state (it reads them by id from the query cache: `lib/flux-inbox.ts` `rowOf`).
 *
 * Pure: no React, no network (`node --test` loads it).
 */
import type { ChangeOperation } from "./changes";

/** The screens, each by the heads of the query keys it reads (`["feedback", 12]` → `feedback`). */
export const VIEWS = {
  /** Flux: its rows (each feedback's state, need chips), its counts. */
  flux: ["feed", "feed-counts", "feedback-list"],
  /** The feedback's panel: its reading and needs (the state line derives from them and the Flux row). */
  feedbackPanel: ["feedback"],
  /** The panel's routes card: code's route for each need (`GET /analysis/routes/{id}`). */
  routesCard: ["feedback-routes"],
  /** A target's change log (the panel's history, « Annuler »), a gone request's fate, a preview. */
  history: ["changes", "fate", "change-preview"],
  /** Demandes: the list, a request's panel and page, its evidence. */
  requests: ["requests", "request", "request-evidence"],
  /** Thèmes and the insights. */
  themes: ["themes", "theme", "insights-summary"],
  /** Priorisation: the plan, its preview, the bug lane, the ranking, the chat's focus cards. */
  plan: ["plan", "plan-preview", "triage", "ranking", "priorities", "assistant-focus", "bug-sheet"],
  /** Stories: the list, a story, the bug sheets. */
  stories: ["stories", "story"],
  /** Home: what changed since, the overview. */
  home: ["home-since", "overview"],
  /** The Plane backlog column (a title shown beside a work item). */
  backlog: ["backlog"],
  /** René's chat: its proposal cards, and the guided session its step cards read (`GUIDED_KEY`). */
  chat: ["proposal", "analysis-guided"],
} as const satisfies Record<string, readonly string[]>;

export type View = keyof typeof VIEWS;

/** What a write is: a story's row, a change of one operation, a proposal decided whose operation is not known yet. */
export type WriteKind = "story" | ChangeOperation | "proposal";

const EVERY_VIEW = Object.keys(VIEWS) as View[];
/** A title shown everywhere changes (a request's, a theme's). */
const TITLES: readonly View[] = ["flux", "feedbackPanel", "history", "requests", "themes", "plan", "stories", "home", "backlog", "chat"];
/** A story's row: the stories screens, its request (its stories, its effort), the plan, Home, the chat's cards. */
const STORY: readonly View[] = ["stories", "requests", "plan", "home", "chat"];

/**
 * By write, the views it refreshes. A change to the analysis (a need, a request, a theme, a feedback in or out) moves
 * what every screen counts: all of them. Per operation all the same, so a narrower one is one line to change and its
 * test says what it leaves out.
 */
export const REFRESHES: Readonly<Record<WriteKind, readonly View[]>> = {
  story: STORY,
  rename: TITLES,
  reprioritize: ["plan", "requests", "history", "home", "chat"],
  proposal: EVERY_VIEW,
  merge: EVERY_VIEW,
  move: EVERY_VIEW,
  delete: EVERY_VIEW,
  place: EVERY_VIEW,
  reanalyse: EVERY_VIEW,
  create: EVERY_VIEW,
  release: EVERY_VIEW,
  exclude: EVERY_VIEW,
  include: EVERY_VIEW,
  create_theme: EVERY_VIEW,
  merge_theme: EVERY_VIEW,
  delete_theme: EVERY_VIEW,
  edit_need: EVERY_VIEW,
  split_need: EVERY_VIEW,
  merge_needs: EVERY_VIEW,
  add_need: EVERY_VIEW,
  delete_need: EVERY_VIEW,
  judge_need: EVERY_VIEW,
  reclassify: EVERY_VIEW,
  bug_status: EVERY_VIEW,
  bug_severity: EVERY_VIEW,
};

/** The query-key heads a write refreshes; an operation this web does not know yet refreshes every view. */
export function keysAfter(kind: string): ReadonlySet<string> {
  const views = (REFRESHES as Readonly<Record<string, readonly View[]>>)[kind] ?? EVERY_VIEW;
  return new Set(views.flatMap((v) => VIEWS[v]));
}

/** Whether a query (by its key) is stale after this write. */
export function staleAfter(kind: string, queryKey: readonly unknown[]): boolean {
  return keysAfter(kind).has(String(queryKey[0]));
}
