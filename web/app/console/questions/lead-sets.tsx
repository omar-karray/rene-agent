"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Copy, LoaderCircle, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { actionTitle } from "@/lib/account";
import { ofSet } from "@/lib/bench-activity";
import { cn } from "@/lib/utils";
import { READ_ONLY_HOVER, useCanAct } from "../_components/can-act";
import { LAYER_LABEL, questionSetsApi, type ResolvedSet, type SetSummary } from "./api";
import { ActivityDot, useBenchActivity } from "./bench-activity";

/*
 * The lead's sets in the workbench (TC.32, ADR-094). « Resolve on today's state »: every lead source (each golden file,
 * the eval's questions, focus scripts and write scenarios) bound on the live data by code, no model call, each written
 * as its next version (the older ones stay, their sessions with them). « Duplicate »: a copy of the set in use, the
 * owner's to edit; the lead's sets stay read-only. `make bench-resolve` runs the same route.
 */

export function ResolveButton({ onResolved }: { onResolved: (resolved: ResolvedSet[]) => void }) {
  const queryClient = useQueryClient();
  const canAct = useCanAct();
  const resolve = useMutation({
    mutationFn: () => questionSetsApi.resolve(null),
    onSuccess: async (resolved) => {
      await queryClient.invalidateQueries({ queryKey: ["question-sets"] });
      onResolved(resolved);
    },
  });
  return (
    <>
      <Button
        size="sm"
        variant="outline"
        disabled={resolve.isPending || !canAct}
        className={cn(!canAct && READ_ONLY_HOVER)}
        title={actionTitle(
          canAct,
          "Bind every lead source (golden files, questions, focus, writes) on today's data, by code: each becomes a new version, the older ones stay",
        )}
        onClick={() => resolve.mutate()}
      >
        {resolve.isPending ? <LoaderCircle className="animate-spin" aria-hidden /> : <RefreshCw aria-hidden />} Resolve on today&apos;s
        state
      </Button>
      {resolve.error && <span className="text-xs text-bad">{resolve.error.message}</span>}
    </>
  );
}

export function DuplicateButton({ setId, onDuplicated }: { setId: string; onDuplicated: (copy: SetSummary) => void }) {
  const queryClient = useQueryClient();
  const canAct = useCanAct();
  const duplicate = useMutation({
    mutationFn: () => questionSetsApi.duplicate(setId),
    onSuccess: async (copy) => {
      await queryClient.invalidateQueries({ queryKey: ["question-sets", "sets"] });
      onDuplicated(copy);
    },
  });
  return (
    <Button
      size="sm"
      variant="outline"
      disabled={duplicate.isPending || !canAct}
      className={cn(!canAct && READ_ONLY_HOVER)}
      title={actionTitle(
        canAct,
        duplicate.error?.message ?? "A copy of this set, yours to edit: reword a question, correct what it expects, add or remove questions",
      )}
      onClick={() => duplicate.mutate()}
    >
      <Copy aria-hidden /> Duplicate
    </Button>
  );
}

/** What the last « Resolve » wrote: each source's new version (or « unchanged » at its latest), and what today's data could not resolve. */
export function ResolvedReport({ resolved, onPick }: { resolved: ResolvedSet[]; onPick: (setId: string) => void }) {
  const activity = useBenchActivity().data ?? [];
  return (
    <div role="status" className="space-y-1 text-xs text-muted-foreground">
      <p>
        Resolved on today&apos;s state, each source as its next version (the older versions stay, with their sessions); a source whose
        latest version already holds the same is unchanged, nothing written:
      </p>
      <ul className="space-y-0.5">
        {resolved.map((r) => (
          <li key={r.source}>
            <ActivityDot chats={ofSet(activity, r.set.set)} className="mr-1.5 align-middle" />
            <button type="button" className="font-mono text-foreground underline-offset-2 hover:underline" onClick={() => onPick(r.set.set)}>
              {r.unchanged ? `${r.source} unchanged (v${r.version})` : `${r.source} v${r.version}`}
            </button>{" "}
            · {r.set.questions} questions
            {r.set.writes ? ` (${r.set.writes} write)` : ""}
            {r.dropped.length > 0 && (
              <span className="text-warn">
                {" "}
                · {r.dropped.length} not resolved:{" "}
                {r.dropped.map((d) => (
                  <span key={d.index} className="block pl-4" lang="fr">
                    {LAYER_LABEL[d.layer]} {d.angle}: {d.reason}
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
