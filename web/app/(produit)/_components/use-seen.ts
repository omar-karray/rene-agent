"use client";

import { useCallback, useState } from "react";
import { useQueryClient, type InfiniteData } from "@tanstack/react-query";
import { flux, type FeedPage } from "@/lib/flux";
import { batches } from "@/lib/flux-inbox";

/*
 * The PO's « ouvert » mark, written (`PUT /feed/seen`): from the side panel when it opens a feedback, its « Marquer comme
 * non lu », and the Flux inbox's `u` and selection bar. The loaded feed pages change at once (the row's dot), the view
 * counts are read again; a failed write reads the feed again, so the rows say what the API holds.
 */

export type MarkSeen = (ids: readonly number[], seen: boolean) => Promise<void>;

export function useMarkSeen(): { mark: MarkSeen; failed: boolean } {
  const queryClient = useQueryClient();
  const [failed, setFailed] = useState(false);
  const mark = useCallback<MarkSeen>(
    async (ids, seen) => {
      if (ids.length === 0) return;
      const wanted = new Set(ids);
      queryClient.setQueriesData<InfiniteData<FeedPage>>({ queryKey: ["feed"] }, (data) =>
        data
          ? {
              ...data,
              pages: data.pages.map((page) => ({
                ...page,
                items: page.items.map((item) => (wanted.has(item.id) ? { ...item, seen } : item)),
              })),
            }
          : data,
      );
      try {
        for (const batch of batches([...wanted])) await flux.markSeen(batch, seen);
        setFailed(false);
      } catch {
        setFailed(true);
        void queryClient.invalidateQueries({ queryKey: ["feed"] });
      } finally {
        void queryClient.invalidateQueries({ queryKey: ["feed-counts"] });
      }
    },
    [queryClient],
  );
  return { mark, failed };
}
