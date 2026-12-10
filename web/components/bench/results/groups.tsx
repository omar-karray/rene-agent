"use client";

/**
 * The pass cut by group: per layer (code's pass rate per model), per area (code's rate and the PO's grades per model,
 * each area unfolding the target's own figures there), and the target's figures over each model's whole pass, drawn
 * by its renderer (`useTarget().Summary`): René's gates, code's gates and tool use.
 */
import { useTarget } from "../target";
import { BENCH } from "../dictionary";
import { modelColors } from "./colors";
import { gradesLine, notAnsweredTotal, percent } from "./format";
import { CARD, Named, TD, TH } from "./parts";
import type { Rates, Results, TargetFigures } from "./types";

const W = BENCH.results;

/** « 80% (8/10) · 2 n/a »: code's rate over what it judged; « — » when the model has no answer there. */
function rateCell(rates: Rates | undefined): string {
  if (!rates) return BENCH.common.none;
  const na = notAnsweredTotal(rates.tally.not_answered);
  return `${percent(rates.pass_rate)} (${rates.tally.passed ?? 0}/${rates.judged})${na ? W.layers.notAnswered(na) : ""}`;
}

export function LayersTable({ r }: { r: Results }) {
  if (r.layers.length === 0) return null;
  return (
    <section aria-label={W.layers.title} className={CARD}>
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
              {r.models.map((m) => (
                <td key={m.key} className={TD}>
                  {rateCell(row.models[m.key])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

/** One area per line, each model's rate and grades; unfolded, the target's figures on that area, per model. */
export function AreasList({ r }: { r: Results }) {
  const target = useTarget();
  if (r.areas.length === 0) return null;
  const columns = `minmax(10rem,1.2fr) repeat(${r.models.length}, minmax(9rem,1fr))`;
  return (
    <section aria-label={W.areas.title} className={CARD}>
      <header className="flex flex-wrap items-baseline gap-x-3">
        <h2 className="text-sm font-medium">{W.areas.title}</h2>
        <p className="min-w-0 flex-1 text-xs text-muted-foreground">{W.areas.hint}</p>
      </header>
      <div className="overflow-x-auto text-xs">
        <div className="grid gap-x-3 pb-1 text-muted-foreground" style={{ gridTemplateColumns: columns }}>
          <span>{W.areas.area}</span>
          {r.models.map((m) => (
            <span key={m.key} className="truncate">
              {m.name}
            </span>
          ))}
        </div>
        {r.areas.map((a) => (
          <details key={`${a.area}-${a.session_id}`} className="border-t">
            <summary className="grid cursor-pointer gap-x-3 py-1 hover:bg-muted/40" style={{ gridTemplateColumns: columns }} title={W.areas.open(a.area)}>
              <span lang="fr" className="truncate">
                {a.area}
                {a.version !== null && <span className="ml-1 font-mono text-muted-foreground">v{a.version}</span>}
              </span>
              {r.models.map((m) => (
                <span key={m.key} className="min-w-0 font-mono tabular-nums">
                  {rateCell(a.models[m.key])}
                  <span className="block truncate font-sans text-violet-700 dark:text-violet-300">{gradesLine(a.models[m.key]?.grades) ?? ""}</span>
                </span>
              ))}
            </summary>
            <FiguresGrid r={r} figures={a.target ?? {}} Summary={target.Summary} />
          </details>
        ))}
      </div>
    </section>
  );
}

/** The target's figures over each model's whole pass. */
export function TargetFigures({ r }: { r: Results }) {
  const target = useTarget();
  if (!r.target || Object.keys(r.target).length === 0) return null;
  return (
    <section aria-label={W.figures.title(target.name)} className={CARD}>
      <header className="flex flex-wrap items-baseline gap-x-3">
        <h2 className="text-sm font-medium">{W.figures.title(target.name)}</h2>
        <p className="min-w-0 flex-1 text-xs text-muted-foreground">{W.figures.hint(target.name)}</p>
      </header>
      <FiguresGrid r={r} figures={r.target} Summary={target.Summary} />
    </section>
  );
}

function FiguresGrid({
  r,
  figures,
  Summary,
}: {
  r: Results;
  figures: Record<string, TargetFigures>;
  Summary: ReturnType<typeof useTarget>["Summary"];
}) {
  const colors = modelColors(r.models);
  return (
    <div className="grid gap-4 py-2 lg:grid-cols-2">
      {r.models.map((m) => (
        <div key={m.key} className="min-w-0 space-y-1">
          <p className="text-xs font-medium">
            <Named color={colors.get(m.key) ?? "model-other"} name={m.name} title={m.key} />
          </p>
          {figures[m.key] ? <Summary figures={figures[m.key]} /> : <p className="text-xs text-muted-foreground">{W.figures.none}</p>}
        </div>
      ))}
    </div>
  );
}
