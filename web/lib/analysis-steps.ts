/*
 * The two-step analysis's pure rules on the web side (ADR-127, boards 4 and 6): which requests a route's search shows,
 * and what « Ranger » applies for a need placed from its panel. No React, no network: `node --test` loads it.
 */
import type { NeedKind, OperationArgs } from "./changes";
import type { NeedRoute, RouteTo } from "./guided";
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

/** A need as « Ranger » reads where it stands now (the panel's detail, `["feedback", id]`). */
export type NeedNow = Pick<NeedView, "id" | "statement" | "request_id" | "aside">;

/**
 * What « Ranger » applies for a route, from where the need stands now (owner, 2026-12-14: the routes card at any time,
 * placed needs included): another request (`place`: from open, « plus tard », « sans suite », or another request), a new
 * one (`create`: it takes the need wherever it is), « plus tard » or « sans suite » (`release`: out of its request, or
 * set aside as chosen). Null: nothing to apply (the route is where the need already is, an answered need's « déjà
 * possible » that writes nothing, or a choice not finished). The API refuses what the change service refuses
 * (`last_need`…): the card says it under the choice (`/changes/preview`).
 */
export function settleArgs(need: NeedNow, route: RouteDraft | null): OperationArgs | null {
  if (route === null) return null;
  const choice = need.request_id === null ? (need.aside?.choice ?? null) : null;
  switch (route.to) {
    case "request":
      return route.request === undefined || route.request === need.request_id
        ? null
        : { operation: "place", need: need.id, request: route.request };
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
    case "later":
    case "excluded":
      return choice === route.to ? null : { operation: "release", need: need.id, choice: route.to };
    case "answered":
      return null;
  }
}

/** Where a need stands now, as a route (what the card's choice starts from, and what « Ranger » compares to). */
export function routeNow(need: NeedNow & Pick<NeedView, "resolution">): RouteDraft | null {
  if (need.request_id !== null) return { to: "request", request: need.request_id };
  if (need.aside) return { to: need.aside.choice };
  if (need.resolution === "exists" || need.resolution === "shipped") return { to: "answered" };
  return null;
}

/** One need's line on the panel's routes card (`GET /analysis/routes/{feedback_id}`, `routing.PageRoute`). */
export type PageRoute = NeedRoute & {
  /** The request it is in now; null: none. */
  request: number | null;
  /** Its request's only need: a move out of it is refused (`last_need`); merge the requests instead. */
  alone: boolean;
};
export type FeedbackRoutes = { feedback_id: number; routes: PageRoute[] };
