"use client";

/**
 * The top of the pass: what keeps it from being whole (a banner), one tile per model (code's pass rate, answered,
 * speed, tokens, and the PO's grades beside, never merged), and the legend: each model's colour and what its
 * answers ran with (its variants, the target's tool sets).
 */
import type { Grade } from "../api";
import { BENCH } from "../dictionary";
import { modelColors } from "./colors";
import { gradeCounts } from "./format";
import { Stat, Swatch } from "./parts";
import { incompleteLines, tiles, unansweredLine } from "./pass";
import type { ModelRef, Results } from "./types";

const W = BENCH.results;
const C = BENCH.common;

export function Banners({ r }: { r: Results }) {
  const unanswered = unansweredLine(r);
  const missing = incompleteLines(r);
  if (r.complete || (!unanswered && missing.length === 0)) return null;
  return (
    <div role="status" className="space-y-0.5 rounded-md border border-warn-line bg-warn-subtle px-3 py-2 text-sm text-warn">
      <p className="font-medium">{W.banner.title}</p>
      {unanswered && <p>{unanswered}.</p>}
      {missing.map((line) => (
        <p key={line}>{line}.</p>
      ))}
    </div>
  );
}

export function Tiles({ r, scale }: { r: Results; scale: Grade[] }) {
  return (
    <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3" aria-label={W.tiles.label}>
      {tiles(r).map((t) => {
        const g = t.grades;
        const graded = g.graded > 0 && g.mean !== null;
        return (
          <li key={t.key} className="space-y-2 rounded-xl border bg-background px-4 py-3">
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
              <Stat label={W.tiles.tokens} value={t.tokens ?? C.none} note={t.tokens ? W.tiles.tokensNote : W.tiles.noTokens} />
              <div className="col-span-2 rounded-md bg-violet-500/5 px-2 py-1">
                <Stat
                  label={W.tiles.grade}
                  value={graded ? (g.mean as number).toFixed(1) : C.none}
                  note={
                    graded ? (
                      <>
                        {g.good_share !== null && `${C.goodShare(g.good_share)} · `}
                        {C.graded(g.graded, g.answered)}
                        <span className="block font-mono">{gradeCounts(g, scale)}</span>
                      </>
                    ) : (
                      W.tiles.notGraded
                    )
                  }
                />
              </div>
            </dl>
          </li>
        );
      })}
    </ul>
  );
}

export function ModelLegend({ models }: { models: ModelRef[] }) {
  const colors = modelColors(models);
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground" aria-label={W.legend}>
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
