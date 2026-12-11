import type { ReactNode } from "react";
import { tiles, type GradeStep, type ModelColor, type ModelRef, type Results, type Tile } from "@/lib/bench-results";
import { BENCH } from "../dictionary";
import { GradeLine } from "../grading/grade-icon";
import { ActionHint } from "../action-hint";
import { Swatch } from "./chart-kit";

/*
 * Results' headline (FigCraft « Results / Model card »): one card per model, its identity colour beside its name, its
 * pass rate, what it answered, its median seconds, its tokens and the PO's grade, never merged with code's verdict.
 * Figures read large in mono; words (« not reported ») stay at the note's size.
 */

const W = BENCH.results;

export function Tiles({ r, scale }: { r: Results; scale: readonly GradeStep[] }) {
  return (
    <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3" aria-label={W.tiles.label}>
      {tiles(r, scale).map((t) => (
        <ModelCard key={t.key} t={t} />
      ))}
    </ul>
  );
}

export function ModelCard({ t }: { t: Tile }) {
  return (
    <li className="space-y-2 rounded-xl border bg-background px-4 py-3">
      <p className="flex items-center gap-2 text-sm font-medium">
        <Swatch color={t.color} />
        <span className="truncate" title={t.key}>
          {t.name}
        </span>
        <span className="font-mono text-[10px] text-muted-foreground">{t.provider}</span>
      </p>
      <dl className="grid grid-cols-2 gap-x-4 gap-y-1.5 text-xs">
        <Stat label={W.tiles.passRate} value={t.passRate} note={t.passLine} />
        <Stat label={W.tiles.answered} value={t.answered} note={t.notAnswered ? W.tiles.notAnswered(t.notAnswered) : W.tiles.everyTurn} />
        <Stat label={W.tiles.median} value={t.median} note={W.tiles.perAnswer} />
        <Stat label={W.tiles.tokens} value={t.tokens.split(" per ")[0]} note={t.tokens.includes(" per ") ? W.tiles.tokensPer : ""} />
        <Stat label={W.tiles.grade} value={t.grade} note={<GradeLine parts={t.grades} none={BENCH.common.notGraded} />} title={W.tiles.gradeHint} className="col-span-2" />
      </dl>
    </li>
  );
}

function Stat({ label, value, note, title, className }: { label: string; value: string; note: ReactNode; title?: string; className?: string }) {
  return (
    <ActionHint hint={title}>
      <div className={className}>
        <dt className="text-muted-foreground">{label}</dt>
        <dd className={/\d|^—$/.test(value) ? "font-mono text-lg leading-tight" : "py-1 leading-tight text-muted-foreground"}>{value}</dd>
        {note && <dd className="text-muted-foreground">{note}</dd>}
      </div>
    </ActionHint>
  );
}

/** The models' legend under the cards: every chart below uses these colours. */
export function ModelLegend({ models, colors }: { models: ModelRef[]; colors: Map<string, ModelColor> }) {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground" aria-label={W.models}>
      {models.map((m) => (
        <li key={m.key} className="flex items-center gap-1.5">
          <Swatch color={colors.get(m.key) ?? "model-other"} />
          {m.name}
          {m.variants.length > 0 && <span className="font-mono text-[10px]">{W.variants(m.variants)}</span>}
        </li>
      ))}
    </ul>
  );
}
