/**
 * The Tableau de bord's selections and orderings, pure and deterministic: code decides what the PO sees first, never
 * a model (hard rule 1). Every input is the API's as given (`GET /home/since`, `GET /themes`, `GET /stories`); nothing
 * here counts feedback or judges a severity, it only picks and orders what the API counted.
 */
import type { BugNews } from "./home";
import type { StoryListItem, Theme } from "./product";

/** Where the dashboard's figures and « see all » links lead: each to its page, the bugs straight to their triage. */
export const DASHBOARD_LINKS = {
  feedback: "/flux",
  themes: "/analyse",
  bugs: "/priorisation?tab=bugs",
  requests: "/demandes",
  ranking: "/priorisation",
  stories: "/stories",
} as const;

/** A block's lines, at most its limit, and how many it left out. */
export type Shown<T> = { items: T[]; hidden: number };

function cap<T>(items: readonly T[], limit: number): Shown<T> {
  return { items: items.slice(0, limit), hidden: Math.max(0, items.length - limit) };
}

/** How many lines each block holds; the rest is one « see all » away. */
export const BLOCK_LIMITS = { bugs: 12, rising: 6, stories: 6 } as const;

/**
 * « Bugs à traiter »: the S1 and S2 bugs (the API sends no S3), S1 first, each severity in the API's triage order
 * (the most accounts first). `S1` and `S2`: how many of each, shown or not.
 */
export function bugsToHandle(
  bugs: readonly BugNews[],
  limit: number = BLOCK_LIMITS.bugs,
): Shown<BugNews> & { S1: number; S2: number } {
  const s1 = bugs.filter((b) => b.severity === "S1");
  const s2 = bugs.filter((b) => b.severity === "S2");
  return { ...cap([...s1, ...s2], limit), S1: s1.length, S2: s2.length };
}

/** A theme's rise: its feedback of the last 14 days minus the 14 before (the API's two counts). */
export function rise(theme: Pick<Theme, "trend">): number {
  return theme.trend.recent - theme.trend.previous;
}

/**
 * « Thèmes en hausse »: the themes the API flags as rising (`trend.spike`, the « En hausse » badge of Analyse), the
 * largest rise first; ties by the most recent feedback, then by id, so the order never moves between two loads.
 */
export function risingThemes(themes: readonly Theme[], limit: number = BLOCK_LIMITS.rising): Shown<Theme> {
  const rising = themes
    .filter((t) => t.trend.spike)
    .sort((a, b) => rise(b) - rise(a) || b.trend.recent - a.trend.recent || a.id - b.id);
  return cap(rising, limit);
}

/** « Stories à relire »: the stories waiting for the PO's review, in the API's order. */
export function storiesToReview(
  stories: readonly StoryListItem[],
  limit: number = BLOCK_LIMITS.stories,
): Shown<StoryListItem> {
  return cap(
    stories.filter((s) => s.waiting),
    limit,
  );
}
