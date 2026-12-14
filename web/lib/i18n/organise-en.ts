/**
 * What the assistant says once a change of the backlog is done, in English: the twin of `organise-fr.ts` (rev 2 layer 4b).
 * Imports as there.
 */

import type { NeedAside } from "../changes";
import type { OrganiseWords, Priority } from "../organise-lines";

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

const IMPACT = { minimal: "minimal", low: "low", medium: "medium", high: "high", massive: "massive" } as const;
const MOSCOW = { must: "Must", should: "Should", could: "Could", wont: "Won't" } as const;

function priority(p: Priority): string {
  return [
    p.moscow ? MOSCOW[p.moscow] : null,
    p.impact_level ? `${IMPACT[p.impact_level]} impact` : null,
    p.effort_points != null ? plural(p.effort_points, "point", "points") : null,
  ]
    .filter(Boolean)
    .join(" · ");
}

function deleted(request: string, needs: number, choice: NeedAside | null): string {
  const its = needs === 1 ? "its need" : `its ${needs} needs`;
  if (choice === null) return `Done: ${request} is no longer a request, and ${its} ${needs === 1 ? "is" : "are"} set aside.`;
  if (choice === "later") return `Done: ${request} is deleted; ${its} will come back with the waiting needs.`;
  return `Done: ${request} is deleted; ${its} ${needs === 1 ? "is" : "are"} closed with no follow-up.`;
}

export const ORGANISE_EN: OrganiseWords = {
  ignored: "Understood, I leave everything as it is: nothing changed.",
  renamed: (key: string, title: string, theme: boolean, edited: boolean) =>
    `Done: ${theme ? "the theme " : ""}${key} is now called « ${title} »${edited ? ", with your title" : ""}.`,
  merged: (absorbed: string, into: string, total: number | null) =>
    `Done: ${absorbed} is merged into ${into}${total === null ? "" : `, which now holds ${plural(total, "need", "needs")}`}.`,
  moved: (request: string, theme: string, title: string | null) =>
    `Done: ${request} is now in the theme ${theme}${title ? ` « ${title} »` : ""}.`,
  deleted,
  placed: (feedback: string, statement: string | null, to: string, from: string | null) => {
    const need = statement ? `the need « ${statement} » of ${feedback}` : `the need of ${feedback}`;
    return from ? `Done: ${need} moves from ${from} to ${to}.` : `Done: ${need} joins ${to}.`;
  },
  created: (request: string, needs: number) => `Done: the request ${request} is created, with ${plural(needs, "need", "needs")}.`,
  themeCreated: (theme: string, title: string | null, members: string | null, requests: number | null) =>
    `Done: the theme ${theme}${title ? ` « ${title} »` : ""} is created, with ${members ?? plural(requests ?? 0, "request", "requests")}.`,
  themesMerged: (absorbed: string, into: string, total: number | null) =>
    `Done: ${absorbed} is merged into ${into}${total === null ? "" : `, which now holds ${plural(total, "request", "requests")}`}.`,
  themeDeleted: (theme: string) => `Done: the theme ${theme} is deleted.`,
  pinnedIn: (request: string) => `Done: ${request} is pinned to the next sprint, it stays above the line.`,
  pinnedOut: (request: string) => `Done: ${request} is kept out of this sprint, it stays below the line.`,
  unpinned: (request: string) => `Done: the pin on ${request} is removed; code places the next sprint's line again.`,
  prioritized: (request: string, after: string) => `Done: ${request} moves to ${after}.`,
  cleared: (request: string) => `Done: ${request} is back to the priority code computes.`,
  priority,
  undoneMerge: (absorbed: string, needs: number | null) =>
    needs === null
      ? `Undone: ${absorbed} is back.`
      : `Undone: ${absorbed} is back, with ${needs === 1 ? "its need" : `its ${needs} needs`}.`,
  undonePriority: (request: string, before: string | null) =>
    before === null
      ? `Undone: ${request} is back to the priority code computes.`
      : `Undone: ${request} gets its earlier priority back (${before}).`,
  and: "and",
};
