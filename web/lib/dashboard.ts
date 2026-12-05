/**
 * The Tableau de bord's two orderings (TU.7), pure and deterministic: code decides what the PO sees first, never a
 * model (hard rule 1). Every input is the API's as given (`GET /home/since`, `GET /themes`, `GET /stories`); nothing
 * here counts feedback or judges a severity, it only orders what the API counted.
 */
import type { BugNews, Spike } from "./home";
import type { StoryListItem, Theme } from "./product";

/** Where the dashboard's tiles and « see all » links lead: each to its page, the bugs straight to their triage. */
export const DASHBOARD_LINKS = {
  feedback: "/flux",
  themes: "/analyse",
  bugs: "/priorisation?tab=bugs",
  requests: "/demandes",
  ranking: "/priorisation",
  stories: "/stories",
} as const;

/** One line of « À traiter », with what opens it in the side panel. */
export type ToDo =
  | { kind: "bug"; id: number; title: string; severity: "S1" | "S2"; accounts: number }
  | { kind: "rising"; id: number; label: string; recent: number; previous: number }
  | { kind: "story"; id: number; title: string; points: number | null };

/** How many lines « À traiter » holds before the S2 bugs stop filling it. */
export const TO_DO_LIMIT = 6;

/**
 * « À traiter », in four groups, each in the API's own order: the S1 bugs (blocking and wide), the rising themes,
 * the stories waiting for the PO's review, then the S2 bugs. The first three groups are always shown whole (they are
 * what needs the PO today); the S2 bugs fill the list up to `limit` lines. `hidden`: the S2 bugs left out.
 */
export function toDo(
  bugs: readonly BugNews[],
  spikes: readonly Spike[],
  stories: readonly StoryListItem[],
  limit: number = TO_DO_LIMIT,
): { items: ToDo[]; hidden: number } {
  const bugLine = (b: BugNews, severity: "S1" | "S2"): ToDo => ({
    kind: "bug",
    id: b.request_id,
    title: b.title,
    severity,
    accounts: b.accounts,
  });
  const must: ToDo[] = [
    ...bugs.filter((b) => b.severity === "S1").map((b) => bugLine(b, "S1")),
    ...spikes.map((s): ToDo => ({ kind: "rising", id: s.theme_id, label: s.label, recent: s.recent, previous: s.previous })),
    ...stories.filter((s) => s.waiting).map((s): ToDo => ({ kind: "story", id: s.story_id, title: s.title, points: s.points })),
  ];
  const s2 = bugs.filter((b) => b.severity === "S2").map((b) => bugLine(b, "S2"));
  const room = Math.max(0, limit - must.length);
  return { items: [...must, ...s2.slice(0, room)], hidden: Math.max(0, s2.length - room) };
}

/** How many themes « Ce qui monte » shows. */
export const RISING_LIMIT = 5;

/**
 * « Ce qui monte »: the themes with more feedback in the last 14 days than in the 14 before (the API's `trend`, on the
 * demo clock), the largest rise first; ties by the most recent feedback, then by id, so the order never moves between
 * two loads of the same data.
 */
export function risingThemes(themes: readonly Theme[], limit: number = RISING_LIMIT): Theme[] {
  const rise = (t: Theme) => t.trend.recent - t.trend.previous;
  return themes
    .filter((t) => rise(t) > 0)
    .sort((a, b) => rise(b) - rise(a) || b.trend.recent - a.trend.recent || a.id - b.id)
    .slice(0, limit);
}
