"use client";

/**
 * The pass across sets, drawn from `GET /console/bench/results`: the banner, one tile per model, the legend, the
 * comparison (a child: the page composes it), why it missed, the target's figures per model, speed, the trend, per
 * layer, per area. Data and callbacks in, nothing read here.
 */
import type { ReactNode } from "react";
import type { Grade } from "../api";
import { BENCH } from "../dictionary";
import { AreasList, LayersTable, TargetFigures } from "./groups";
import { Banners, ModelLegend, Tiles } from "./headline";
import type { OpenAnswer } from "./open";
import type { View } from "./parts";
import { SpeedSection } from "./speed";
import { TrendSection } from "./trend";
import type { Results } from "./types";
import { WhyMissed } from "./why-missed";

export function ResultsView({
  r,
  scale,
  labels,
  comparison,
  onAnswer,
  view,
}: {
  r: Results;
  scale: Grade[];
  /** The target's checks in words (« Why it missed »). */
  labels: Readonly<Record<string, string>>;
  comparison?: ReactNode;
  onAnswer: (at: OpenAnswer) => void;
  /** Every chart's first view (a test reads the tables). */
  view?: View;
}) {
  if (r.models.length === 0) {
    return (
      <p className="rounded-md border px-3 py-6 text-center text-sm text-muted-foreground">
        {r.selection.sessions.length === 0 ? BENCH.results.empty.noSession : BENCH.results.empty.noAnswer}
      </p>
    );
  }
  return (
    <>
      <Banners r={r} />
      <Tiles r={r} scale={scale} />
      <ModelLegend models={r.models} />
      {comparison}
      <WhyMissed r={r} labels={labels} onAnswer={onAnswer} view={view} />
      <TargetFigures r={r} />
      <SpeedSection r={r} view={view} />
      <TrendSection r={r} view={view} />
      <LayersTable r={r} />
      <AreasList r={r} />
    </>
  );
}
