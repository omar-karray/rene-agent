"use client";

/**
 * The Results page's container (ADR-096, ADR-120): the selection and the comparison's sides from the URL
 * (`?sessions=7,9`, `?a=7&b=9`), written back with `router.replace` so a view can be linked; the reads (the pass, the
 * comparison, the PO's grade scale), read again every few seconds while an answer runs; the side panel's state. The
 * views under `components/bench/results/` draw; nothing here does.
 */
import { skipToken, useQuery } from "@tanstack/react-query";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { QueryError } from "@/app/console/_components/status";
import { benchApi, type Grade } from "@/components/bench/api";
import { BENCH } from "@/components/bench/dictionary";
import { useCheckLabels } from "@/components/bench/results/check-labels";
import { resultsApi } from "@/components/bench/results/client";
import type { PanelOpen } from "@/components/bench/results/open";
import { ResultsPanel } from "@/components/bench/results/panel";
import { anyRunning } from "@/components/bench/results/pass";
import { ResultsView } from "@/components/bench/results/results-view";
import { SelectionBar } from "@/components/bench/results/selection-bar";
import { readUrl, urlQuery, type ResultsUrl } from "@/components/bench/results/url";
import { versusArgs, type VersusMode } from "@/components/bench/results/versus";
import { VersusPicker } from "@/components/bench/results/versus-picker";
import { VersusFrame, VersusView } from "@/components/bench/results/versus-view";

const POLL_MS = 5000;
const NO_SCALE: Grade[] = [];

export function ResultsPage() {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const url = readUrl(params);
  const go = (next: ResultsUrl) => router.replace(`${pathname}${urlQuery(next)}`, { scroll: false });

  const [mode, setMode] = useState<VersusMode>(url.sides ? "runs" : "models");
  const [panel, setPanel] = useState<PanelOpen | null>(null);
  const labels = useCheckLabels();

  const scale = useQuery({ queryKey: ["bench", "grades"], queryFn: benchApi.grades, staleTime: Infinity });
  const results = useQuery({
    queryKey: ["bench", "results", url.given],
    queryFn: () => resultsApi.results(url.given),
    refetchInterval: (q) => (q.state.data && anyRunning(q.state.data) ? POLL_MS : false),
    placeholderData: (previous) => previous,
  });
  const args = versusArgs(mode, url.given, url.sides);
  const versus = useQuery({
    queryKey: ["bench", "versus", args],
    queryFn: args ? () => resultsApi.compare(args) : skipToken, // two runs not chosen yet: nothing to ask
    placeholderData: (previous) => previous,
  });
  const v = args ? versus.data : undefined; // never the other mode's answer, kept as placeholder
  const grades = scale.data ?? NO_SCALE;
  const r = results.data;

  const comparison = (
    <VersusFrame picker={<VersusPicker mode={mode} onMode={setMode} sides={url.sides} onSides={(sides) => go({ ...url, sides })} />}>
      {args && versus.error && <QueryError error={versus.error} />}
      {args && !v && versus.isPending && <Skeleton className="h-48" />}
      {!args && <p className="text-xs text-muted-foreground">{BENCH.results.versus.pickBoth}</p>}
      {v && (
        <VersusView
          v={v}
          scale={grades}
          onGroup={(group) => setPanel({ kind: "group", group, focus: null })}
          onQuestion={(q) => setPanel({ kind: "group", group: q.group, focus: q.key })}
        />
      )}
    </VersusFrame>
  );

  return (
    <div className="space-y-4">
      <h1 className="text-lg font-semibold">{BENCH.results.title}</h1>
      <SelectionBar results={r} given={url.given} onGiven={(given) => go({ ...url, given })} />
      {results.error && <QueryError error={results.error} />}
      {!r && results.isPending && <Skeleton className="h-64" />}
      {r && <ResultsView r={r} scale={grades} labels={labels} comparison={comparison} onAnswer={setPanel} />}
      <ResultsPanel open={panel} versus={v} scale={grades} onClose={() => setPanel(null)} />
    </div>
  );
}
