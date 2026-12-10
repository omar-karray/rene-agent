"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { LoaderCircle, RefreshCcw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { READ_ONLY_HOVER, useCanAct } from "@/app/console/_components/can-act";
import { BENCH } from "@/components/bench/dictionary";
import { SETS_KEY } from "@/components/bench/sets/api";
import { reneSetsApi, type ResolvedSet } from "./api";
import { layerName, RENE_SETS } from "./words";

const W = RENE_SETS.lead;

/** What the last « Resolve » wrote: each source's new version (or « unchanged »), and what today's data could not resolve. Pure. */
export function ResolvedReport({ resolved }: { resolved: ResolvedSet[] }) {
  return (
    <div role="status" className="space-y-1 text-xs text-muted-foreground">
      <p>{W.resolved}</p>
      <ul className="space-y-0.5">
        {resolved.map((r) => (
          <li key={r.source}>
            <span className="font-mono text-foreground">{W.version(r.source, r.version, r.unchanged)}</span>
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

/**
 * The lead's sources on the Sets page: « Resolve on today's state » binds every lead source on the live data by code
 * (no model call) and writes each as its next version; the older ones stay, with their sessions. `make bench-resolve`
 * runs the same route.
 */
export function LeadSources() {
  const queryClient = useQueryClient();
  const canAct = useCanAct();
  const resolve = useMutation({
    mutationFn: () => reneSetsApi.resolve(null),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: SETS_KEY }),
  });
  return (
    <div className="space-y-2">
      <Button
        size="sm"
        variant="outline"
        disabled={!canAct || resolve.isPending}
        title={canAct ? W.resolveHint : BENCH.common.readOnly}
        className={READ_ONLY_HOVER}
        onClick={() => resolve.mutate()}
      >
        {resolve.isPending ? <LoaderCircle className="animate-spin" aria-hidden /> : <RefreshCcw aria-hidden />}
        {resolve.isPending ? W.resolving : W.resolve}
      </Button>
      {resolve.error && <p className="text-xs text-bad">{resolve.error.message}</p>}
      {resolve.data && <ResolvedReport resolved={resolve.data} />}
    </div>
  );
}
