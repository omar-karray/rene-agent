"use client";

/**
 * How the comparison names a side and a question's two verdicts, in the summary, the chart's tooltip, « What
 * changed » and the side panel. A side is its session's name (two runs) or its model (model against model), with
 * its description and what it ran with as facts; two sides are not a before and an after: never an arrow.
 */
import { Fragment } from "react";
import { cn } from "@/lib/utils";
import { BENCH } from "../dictionary";
import type { ModelColor } from "./colors";
import { Named, Swatch } from "./parts";
import { sideOf, sideVerdicts, verdictsLine } from "./versus";
import type { SideKey, Versus, VersusQuestion } from "./types";

const VERDICT_TONE: Record<string, string> = { pass: "text-ok", partial: "text-warn", fail: "text-bad" };

export function SideName({ v, side, colors }: { v: Pick<Versus, "sides">; side: SideKey; colors: Record<SideKey, ModelColor> }) {
  const s = sideOf(v, side);
  return <Named color={colors[side]} name={s.label} title={s.models.join(", ")} />;
}

/** A side's facts under its name: its description as the PO wrote it, what its answers ran with. */
export function SideFacts({ v, side }: { v: Pick<Versus, "sides">; side: SideKey }) {
  const s = sideOf(v, side);
  if (!s.description && s.variants.length === 0) return null;
  return (
    <span className="text-muted-foreground">
      {s.description}
      {s.description && s.variants.length > 0 && " · "}
      {s.variants.length > 0 && <span className="font-mono text-[10px]">{BENCH.results.variants(s.variants)}</span>}
    </span>
  );
}

/** « A pass / B partial »: each side's swatch and letter, each verdict word in its signal colour. */
export function Verdicts({ q, colors }: { q: VersusQuestion; colors: Record<SideKey, ModelColor> }) {
  return (
    <span className="inline-flex items-center gap-1 font-mono" title={verdictsLine(q)}>
      {sideVerdicts(q).map(({ side, verdict }, i) => (
        <Fragment key={side}>
          {i > 0 && <span className="text-muted-foreground">/</span>}
          <span className="inline-flex items-center gap-1">
            <Swatch color={colors[side]} />
            {side.toUpperCase()}
            <span className={cn(verdict ? VERDICT_TONE[verdict] : "text-muted-foreground")}>{verdict ? BENCH.common.verdict[verdict] : BENCH.common.none}</span>
          </span>
        </Fragment>
      ))}
    </span>
  );
}
