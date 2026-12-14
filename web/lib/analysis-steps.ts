/*
 * The two-step analysis's pure rules on the web side (ADR-127, boards 4 and 6): which requests a route's search shows,
 * and what « Ranger » applies for a need placed from its panel. No React, no network: `node --test` loads it.
 */
import type { NeedKind, OperationArgs } from "./changes";
import type { RouteTo } from "./guided";
import { formatKey } from "./keys.ts"; // with its extension: `node --test` loads it
import type { CustomerRequest, NeedView } from "./product";

/** A route as a picker holds it (`RouteChoice` without its need). */
export type RouteDraft = { to: RouteTo; request?: number; kind?: NeedKind; title?: string; theme?: number };

/** How many requests a search shows. */
export const MATCHES = 5;

/** The requests a search shows: the need's kind first, then by evidence; words match the key or the title. */
export function searchRequests(
  requests: readonly Pick<CustomerRequest, "id" | "title" | "kind" | "evidence_count">[],
  kind: NeedKind,
  words: string,
): Pick<CustomerRequest, "id" | "title" | "kind" | "evidence_count">[] {
  const q = words.trim().replace(/^@/, "").toLowerCase();
  const hit = (r: Pick<CustomerRequest, "id" | "title">) =>
    q === "" || formatKey("request", r.id).toLowerCase().includes(q) || r.title.toLowerCase().includes(q);
  return requests
    .filter(hit)
    .sort((a, b) => Number(b.kind === kind) - Number(a.kind === kind) || b.evidence_count - a.evidence_count)
    .slice(0, MATCHES);
}

/** A need kept « plus tard » and in no request: one of its feedback's needs to settle. */
export function toSettle(need: Pick<NeedView, "request_id" | "aside">): boolean {
  return need.request_id === null && need.aside?.choice === "later";
}

/** What « Ranger » applies for a route; null: nothing to apply (« plus tard » again, or a choice not finished). */
export function settleArgs(need: Pick<NeedView, "id" | "statement">, route: RouteDraft | null): OperationArgs | null {
  if (route === null) return null;
  switch (route.to) {
    case "request":
      return route.request === undefined ? null : { operation: "place", need: need.id, request: route.request };
    case "new":
      if (!route.kind || !route.title?.trim()) return null;
      return {
        operation: "create",
        kind: route.kind,
        title: route.title.trim(),
        description: need.statement,
        needs: [need.id],
        ...(route.theme !== undefined ? { theme: route.theme } : {}),
      };
    case "excluded":
      return { operation: "release", need: need.id, choice: "excluded" };
    case "later":
      return null;
  }
}
