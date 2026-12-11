"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { QueryError } from "@/app/console/_components/status";
import { TD, TH } from "@/components/kit/console/chart/chart-parts";
import { Skeleton } from "@/components/ui/skeleton";
import { anyRunning, modelColors, notAnsweredTotal, percent, type GradeStep, type OpenAt, type Results } from "@/lib/bench-results";
import { cn } from "@/lib/utils";
import { BENCH } from "../dictionary";
import { useTarget } from "../target";
import { resultsApi, useGradeScale } from "./client";
import { Banners } from "./incomplete-banner";
import { ModelLegend, Tiles } from "./model-card";
import { SpeedSection, TrendSection, WhyMissed } from "./results-charts";
import { SelectionLine } from "./selection-line";
import type { ResultsParts } from "./target-parts";
import { VersusSection } from "./bench-versus";

export { Banners } from "./incomplete-banner";
export { Tiles } from "./model-card";
export { SpeedTable, WhyMissed } from "./results-charts";

/*
 * « Results » (ADR-096, ADR-120; bench round 10: the charts, dataviz method, designed in FigCraft « Bench · Results »):
 * one bench pass across sets, model against model. By default the latest golden pass (the latest session of each model
 * on each golden area's latest version); any sessions picked in the « Pick sessions » modal otherwise. Every number is
 * the API's (`GET /console/bench/results`, counted by code from the stored answers); the rows each chart draws are
 * shaped in lib/bench-results.ts. A session is one model: its name and description say what it ran. A turn that never
 * got its chance is « not answered », out of every rate, said in a banner with its cause.
 *
 * One component per FigCraft component: the selection line, the incomplete warning, the model cards and their legend,
 * the comparison (`bench-versus.tsx`), why it missed, speed and trend (`results-charts.tsx`), each chart in the console
 * kit's card with its table view (`components/kit/console/chart/`). Colour: one per model (blue, magenta, grey for any
 * further one), in every chart and tooltip beside the model's name; verdicts in the status colours with their words.
 *
 * What is the system under test's own (René: his gates, code's gates, tools) is drawn by its renderer: one figure
 * block per model through `useTarget().Summary`, or, when the page passes them (`parts`), its tables with a column per
 * model. English only (ADR-025).
 */

const W = BENCH.results;
const POLL_MS = 5000;

/** `parts`: the target's own tables (René's: `RENE_RESULTS`); `sessions` and `sides`: where the tab opens (a link's
 * `?sessions=7,9`, `?a=7&b=9`), the latest golden pass and model against model otherwise. */
export function BenchResults({
  onOpen,
  parts = {},
  sessions = null,
  sides = null,
}: {
  onOpen: (at: OpenAt) => void;
  parts?: ResultsParts;
  sessions?: number[] | null;
  sides?: { a: number; b: number } | null;
}) {
  const [given, setGiven] = useState<number[] | null>(sessions?.length ? sessions : null);
  const scale = useGradeScale();
  const results = useQuery({
    queryKey: ["bench", "results", given],
    queryFn: () => resultsApi.results(given),
    refetchInterval: (q) => (q.state.data && anyRunning(q.state.data) ? POLL_MS : false),
    placeholderData: (previous) => previous,
  });
  const r = results.data;
  return (
    <div className="space-y-4">
      <SelectionLine results={r} given={given} onGiven={setGiven} />
      {results.error && <QueryError error={results.error} />}
      {!r && results.isPending && <Skeleton className="h-64" />}
      {r && (
        // Refetch keeps the frame: the previous render, dimmed, while the next selection loads.
        <div className={cn("space-y-4 transition-opacity", results.isPlaceholderData && "opacity-60")}>
          <Body r={r} given={given} sides={sides} scale={scale} parts={parts} onOpen={onOpen} />
        </div>
      )}
    </div>
  );
}

export function Body({
  r,
  given,
  sides = null,
  scale,
  parts,
  onOpen,
}: {
  r: Results;
  given: number[] | null;
  sides?: { a: number; b: number } | null;
  scale: readonly GradeStep[];
  parts: ResultsParts;
  onOpen: (at: OpenAt) => void;
}) {
  const setOf = new Map(r.selection.sessions.map((s) => [s.session_id, s.set_id]));
  const open = (session: number, question: string | null = null) => {
    const setId = setOf.get(session);
    if (setId) onOpen({ setId, session, question });
  };
  if (r.models.length === 0) {
    return <p className="rounded-md border px-3 py-6 text-center text-sm text-muted-foreground">{r.selection.sessions.length === 0 ? W.noSession : W.noAnswer}</p>;
  }
  const colors = modelColors(r.models);
  const { CodeGates } = parts;
  return (
    <>
      <Banners r={r} />
      <Tiles r={r} scale={scale} />
      <ModelLegend models={r.models} colors={colors} />
      <VersusSection given={given} sides={sides} scale={scale} parts={parts} onOpen={onOpen} />
      <WhyMissed r={r} colors={colors} onOpen={open} />
      {CodeGates && <CodeGates results={r} onOpen={open} />}
      <SpeedSection r={r} colors={colors} />
      <TrendSection r={r} colors={colors} />
      <LayersAndGates r={r} parts={parts} />
    </>
  );
}

// ── Layers and gates: tables ────────────────────────────────────────────────────────────────────────────────────

export function LayersAndGates({ r, parts }: { r: Results; parts: ResultsParts }) {
  const { Gates } = parts;
  return (
    <>
      <section aria-label={W.layers.label} className={cn("grid gap-3", Gates && "lg:grid-cols-2")}>
        <div className="space-y-2 rounded-xl border bg-background px-4 py-3">
          <h2 className="text-sm font-medium">{W.layers.title}</h2>
          <table className="w-full text-xs">
            <thead>
              <tr>
                <th className={TH}>{W.layers.layer}</th>
                {r.models.map((m) => (
                  <th key={m.key} className={TH}>
                    {m.name}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {r.layers.map((row) => (
                <tr key={row.layer} className="border-t">
                  <td className="py-1 pr-3 font-mono">{row.layer}</td>
                  {r.models.map((m) => {
                    const rates = row.models[m.key];
                    const na = rates ? notAnsweredTotal(rates.tally.not_answered) : 0;
                    return (
                      <td key={m.key} className={TD}>
                        {rates ? `${percent(rates.pass_rate)} (${rates.tally.passed ?? 0}/${rates.judged})` : "—"}
                        {na > 0 && <span className="text-muted-foreground">{W.layers.na(na)}</span>}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {Gates && <Gates results={r} />}
      </section>
      {!Gates && <TargetFigures r={r} />}
    </>
  );
}

/** The target's figures over the pass, one block per model through its renderer's `Summary`: what Results draws of
 * the system under test when the page passes no table of its own. */
export function TargetFigures({ r }: { r: Results }) {
  const { Summary } = useTarget();
  return (
    <section aria-label={W.figures.title} className="space-y-2 rounded-xl border bg-background px-4 py-3">
      <h2 className="text-sm font-medium">{W.figures.title}</h2>
      <p className="text-xs text-muted-foreground">{W.figures.hint}</p>
      <div className="grid gap-4 lg:grid-cols-2">
        {r.models.map((m) => {
          const figures = r.target?.[m.key] ?? null;
          return (
            <div key={m.key} className="min-w-0 space-y-1">
              <h3 className="font-mono text-xs font-medium">{m.name}</h3>
              {figures ? <Summary figures={figures} /> : <p className="text-xs text-muted-foreground">{W.figures.none}</p>}
            </div>
          );
        })}
      </div>
    </section>
  );
}
