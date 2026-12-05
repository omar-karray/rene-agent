"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { Ranking, ScorePatch } from "@/lib/product";

/** What a ranking is computed under: a lens (none: plain count) and a capacity (none: the sprint's). */
export type Scope = { lens: string | null; capacity: number | null };

export const rankingKey = ({ lens, capacity }: Scope) => ["ranking", lens, capacity] as const;

/** The ranking under a scope. The previous answer stays on screen while a new lens or capacity loads. */
export function useRanking(scope: Scope, enabled = true) {
  return useQuery({
    queryKey: rankingKey(scope),
    queryFn: () => api.ranking(scope.lens, scope.capacity),
    placeholderData: keepPreviousData,
    enabled,
  });
}

/** Ids whose rank differs between two rankings: an equality test only, no arithmetic. */
function movedIds(before: Ranking | undefined, after: Ranking): Set<number> {
  const previous = new Map(before?.items.map((i) => [i.request_id, i.rank]));
  return new Set(
    after.items
      .filter((i) => previous.has(i.request_id) && previous.get(i.request_id) !== i.rank)
      .map((i) => i.request_id),
  );
}

/**
 * The PO's override of one request. The API answers with the whole new ranking under the same scope: it goes
 * straight into that scope's cache entry (no second call), the other scopes and the request pages are marked stale, and `onMoved`
 * gets the requests whose rank changed, for the table to highlight.
 */
export function useOverride(scope: Scope, onMoved?: (ids: Set<number>) => void) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ requestId, patch }: { requestId: number; patch: ScorePatch }) =>
      api.overrideScore(requestId, patch, scope.lens, scope.capacity),
    onSuccess: (ranking) => {
      const key = rankingKey(scope);
      const before = queryClient.getQueryData<Ranking>(key);
      void queryClient.invalidateQueries({ queryKey: ["ranking"], refetchType: "none" });
      void queryClient.invalidateQueries({ queryKey: ["request"] }); // a request's page shows its ranking item
      queryClient.setQueryData(key, ranking);
      onMoved?.(movedIds(before, ranking));
    },
  });
}
