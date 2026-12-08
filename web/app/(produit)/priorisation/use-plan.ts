"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { invalidateAnalysis } from "@/lib/changes";
import type { Draft, OverrideInput, PreviewRequest } from "@/lib/plan";

/*
 * The plan's queries and the PO's writes (TV.1). Keys: `["plan", lens]` (the plan under a lens), `["plan-preview",
 * body]` (a what-if, never cached past its screen). An override goes through the change log (`POST /changes`), so it
 * is logged and undoable like P6a's analysis changes; every write marks the plans and the request pages stale.
 */

export const planKey = (lens: string | null) => ["plan", lens] as const;

/** The plan under a lens; the previous answer stays on screen while another lens loads. */
export function usePlan(lens: string | null, enabled = true) {
  return useQuery({
    queryKey: planKey(lens),
    queryFn: () => api.plan(lens),
    placeholderData: keepPreviousData,
    enabled,
  });
}

/** What a what-if would move; `body` null: nothing tried. Code, no model call; the last answer stays while typing. */
export function usePlanPreview(body: PreviewRequest | null) {
  return useQuery({
    queryKey: ["plan-preview", body],
    queryFn: () => api.previewPlan(body as PreviewRequest),
    enabled: body !== null,
    placeholderData: keepPreviousData,
    staleTime: 0,
    gcTime: 0,
    retry: false,
  });
}

/** After a write: the plans, the request pages and every history go stale. */
function invalidatePlan(queryClient: QueryClient): Promise<void> {
  return invalidateAnalysis(queryClient); // "plan", "request", "changes" are among its keys (lib/changes.ts)
}

/** One request's override as the change log writes it. */
export type OverrideWrite = { requestId: number; key: string; override: OverrideInput };

/** A correction the change log refused at its preview: it no longer applies (the request changed, or is gone). */
export class OverrideRefused extends Error {
  constructor(readonly key: string) {
    super(`override refused for ${key}`);
    this.name = "OverrideRefused";
  }
}

/**
 * « Appliquer »: each correction previewed by the change log (`POST /changes/preview`), then written
 * (`POST /changes`), one request after the other; the first refusal stops the rest and names its request.
 */
export function useApplyOverrides() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (writes: readonly OverrideWrite[]) => {
      for (const write of writes) {
        const args = { operation: "reprioritize", request: write.requestId, override: write.override } as const;
        const preview = await api.previewChange(args);
        if (preview.refused) throw new OverrideRefused(write.key);
        await api.applyChange(args);
      }
      return writes.length;
    },
    onSettled: () => invalidatePlan(queryClient),
  });
}

/** « Expliquer »: René's explanation of one request's place, written now; the plans are read again with it. */
export function useExplain() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (requestId: number) => api.explain(requestId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["plan"] }),
  });
}

/**
 * The page's what-if, lent to the side panel (`usePanelPage`): the request panel's « Simuler » fields write here, and
 * the page shows the moves. `drafts` holds only what the PO tried, by request id.
 */
export type WhatIf = {
  drafts: ReadonlyMap<number, Draft>;
  /** Sets one field of a request's draft; `undefined` drops that field. */
  setField: <K extends keyof Draft>(requestId: number, field: K, value: Draft[K] | undefined) => void;
  /** Drops a request from the simulation. */
  drop: (requestId: number) => void;
  /** The simulation is full (`MAX_CHANGES` requests): a new request cannot join it. */
  full: boolean;
};
