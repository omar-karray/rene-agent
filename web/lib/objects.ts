/**
 * The chain's objects by id (TU.3): a theme, a request with its neighbours, a request's evidence page by page. The
 * object pages (/analyse/themes/[id], /demandes/[id]), the chain breadcrumb and the feedback view read them through these
 * hooks, so one object is fetched once and every view of it shares the cache entry.
 *
 * Keys: `["theme", id]`, `["request", id, lens]`, `["request-evidence", id, offset, limit]`, `["stories"]`,
 * `["story", id]` (shared with Stories, which refreshes them after a decision). A PO override re-ranks
 * (demandes/use-ranking.ts): it marks every `["request", …]` stale, since a request's priority is its ranking item.
 */
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { api } from "./api";

export const EVIDENCE_PAGE_SIZE = 20;

/** A request's page, under a lens when one is chosen (the rank shown is then that lens's). */
export function requestPath(id: number, lens: string | null = null): string {
  return lens ? `/demandes/${id}?${new URLSearchParams({ lens })}` : `/demandes/${id}`;
}

export const themeKey = (id: number) => ["theme", id] as const;
export const requestKey = (id: number, lens: string | null) => ["request", id, lens] as const;

/** One theme; `id` null: nothing asked. */
export function useThemeDetail(id: number | null) {
  return useQuery({
    queryKey: themeKey(id ?? -1),
    queryFn: () => api.theme(id as number),
    enabled: id !== null,
    retry: false, // a 404 is an answer: an id from an older analysis
  });
}

/** One request with its theme, backlog match, priority (under `lens`, none: the plain count) and stories. */
export function useRequestDetail(id: number | null, lens: string | null = null) {
  return useQuery({
    queryKey: requestKey(id ?? -1, lens),
    queryFn: () => api.requestDetail(id as number, lens),
    enabled: id !== null,
    retry: false,
  });
}

/** The stories, newest first (Stories' list, and the theme badges' « pushed » check). */
export function useStories(enabled = true) {
  return useQuery({ queryKey: ["stories"], queryFn: () => api.stories(), enabled });
}

/** Every bug sheet, newest first: the Stories list shows them beside the stories. Under `["stories", …]`, so what makes
 * the stories stale (a decision, René's card) makes them stale too. */
export function useBugSheets(enabled = true) {
  return useQuery({ queryKey: ["stories", "bug-sheets"], queryFn: () => api.bugSheets(), enabled });
}

/** One story; `id` null: nothing asked. The same entry as the Stories editor's. */
export function useStoryDetail(id: number | null) {
  return useQuery({
    queryKey: ["story", id],
    queryFn: () => api.story(id as number),
    enabled: id !== null,
    retry: false,
  });
}

/** One page of a request's evidence; the previous page stays on screen while the next one loads. */
export function useRequestEvidence(id: number, offset: number, limit = EVIDENCE_PAGE_SIZE) {
  return useQuery({
    queryKey: ["request-evidence", id, offset, limit],
    queryFn: () => api.requestEvidence(id, offset, limit),
    placeholderData: keepPreviousData,
  });
}
