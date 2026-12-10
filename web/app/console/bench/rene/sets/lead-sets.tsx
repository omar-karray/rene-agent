"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { RefreshCw } from "lucide-react";
import { ActivityDot, useBenchActivity } from "@/components/bench/activity";
import { SETS_KEY } from "@/components/bench/sets/api";
import type { SetMenuAction } from "@/components/bench/sets/set-menu";
import { ofSet } from "@/lib/bench-activity";
import { reneSetsApi, type ResolvedSet } from "./api";
import { layerName, RENE_SETS } from "./words";

/*
 * The lead's sets in the bench (TC.32, ADR-094). « Resolve on today's state » (in « Set ▾ »): every lead source (each
 * golden file, the eval's questions, focus scripts and write scenarios) bound on the live data by code, no model call,
 * each written as its next version (the older ones stay, their sessions with them). `make bench-resolve` runs the same
 * route. « Duplicate » is the bench's own (`components/bench/sets/set-menu.tsx`).
 */

const W = RENE_SETS.lead;

/** « Resolve on today's state »: every lead source as its next version, by code. */
export function useResolve(onResolved: (resolved: ResolvedSet[]) => void) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => reneSetsApi.resolve(null),
    onSuccess: async (resolved) => {
      await queryClient.invalidateQueries({ queryKey: SETS_KEY });
      onResolved(resolved);
    },
  });
}

/** « Resolve on today's state » as an item of the bench's « Set ▾ » menu, its state on the menu's trigger. */
export function useResolveAction(onResolved: (resolved: ResolvedSet[]) => void): SetMenuAction {
  const resolve = useResolve(onResolved);
  return {
    key: "resolve",
    label: W.resolve,
    pendingLabel: W.resolving,
    hint: W.resolveHint,
    icon: RefreshCw,
    pending: resolve.isPending,
    error: resolve.error,
    onSelect: () => resolve.mutate(),
  };
}

/** What the last « Resolve » wrote: each source's new version (or « unchanged » at its latest), and what today's data
 * could not resolve; a click on a version opens it. */
export function ResolvedReport({ resolved, onPick }: { resolved: ResolvedSet[]; onPick: (setId: string) => void }) {
  const activity = useBenchActivity().data ?? [];
  return (
    <div role="status" className="space-y-1 text-xs text-muted-foreground">
      <p>{W.resolved}</p>
      <ul className="space-y-0.5">
        {resolved.map((r) => (
          <li key={r.source}>
            <ActivityDot activity={ofSet(activity, r.set.set)} className="mr-1.5 align-middle" />
            <button type="button" className="font-mono text-foreground underline-offset-2 hover:underline" onClick={() => onPick(r.set.set)}>
              {W.version(r.source, r.version, r.unchanged)}
            </button>
            {W.questions(r.set.questions, r.set.writes ?? 0)}
            {r.dropped.length > 0 && (
              <span className="text-warn">
                {W.notResolved(r.dropped.length)}
                {r.dropped.map((d) => (
                  <span key={d.index} className="block pl-4" lang="fr">
                    {layerName(d.layer)} {d.angle}: {d.reason}
                  </span>
                ))}
              </span>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
