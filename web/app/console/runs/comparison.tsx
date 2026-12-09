"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { api, runHref, type Change, type GraphComparison, type Move } from "../_lib/api";
import { formatKey } from "@/lib/keys";

/**
 * « Compared with the previous run » (TC.9): for Analysis and Prioritize, the latest run against the one before, from
 * the outcome each run keeps in its stats. Every number and difference is the API's (`GET /console/runs/comparison`,
 * computed by code); this only lays them out. Ids change across resets, so the ranking is matched by title text.
 */

const LABEL: Record<GraphComparison["graph"], string> = { analyze: "Analysis", prioritize: "Prioritize" };

function signed(delta: number): string {
  const text = Number.isInteger(delta) ? String(delta) : delta.toFixed(1);
  return delta > 0 ? `+${text}` : text;
}

function value(n: number | null): string {
  if (n === null) return "–";
  return Number.isInteger(n) ? String(n) : n.toFixed(1);
}

function Changes({ changes }: { changes: Change[] }) {
  return (
    <table className="w-full text-xs tabular-nums">
      <thead className="text-muted-foreground">
        <tr className="text-left">
          <th className="py-1 font-normal">count</th>
          <th className="py-1 text-right font-normal">before</th>
          <th className="py-1 text-right font-normal">after</th>
          <th className="py-1 text-right font-normal">change</th>
        </tr>
      </thead>
      <tbody>
        {changes.map((c) => (
          <tr key={c.name} className="border-t border-border/60">
            <td className="py-1">{c.name}</td>
            <td className="py-1 text-right font-mono">{value(c.before)}</td>
            <td className="py-1 text-right font-mono">{value(c.after)}</td>
            <td className={cn("py-1 text-right font-mono", (c.delta === null || c.delta === 0) && "text-muted-foreground")}>
              {c.delta === null ? (c.before === null ? "new" : "gone") : c.delta === 0 ? "=" : signed(c.delta)}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function Status({ move }: { move: Move }) {
  if (move.status === "new") return <Badge variant="secondary" className="text-[11px]">entered</Badge>;
  if (move.status === "left") return <Badge variant="outline" className="text-[11px]">left</Badge>;
  if (move.status === "same") return <span className="text-[11px] text-muted-foreground">=</span>;
  const up = (move.rank_before ?? 0) - (move.rank_after ?? 0);
  return <span className="font-mono text-[11px]">{up > 0 ? `↑${up}` : `↓${-up}`}</span>;
}

function Ranking({ moves }: { moves: Move[] }) {
  return (
    <ol className="space-y-1 text-xs">
      {moves.map((m) => (
        <li key={`${m.status}-${m.title}`} className={cn("flex items-baseline gap-2", m.status === "left" && "text-muted-foreground")}>
          <span className="w-10 shrink-0 font-mono tabular-nums text-muted-foreground">
            {m.rank_after ?? "–"}
            <span className="text-[10px]">{m.rank_before !== null && m.rank_before !== m.rank_after ? ` (${m.rank_before})` : ""}</span>
          </span>
          <span className={cn("min-w-0 flex-1 truncate", m.status !== "left" && "text-ai")} title={m.title}>
            {m.title}
          </span>
          <span className="shrink-0 font-mono tabular-nums text-muted-foreground">
            {m.rice_before !== null && m.rice_after !== null && m.rice_before !== m.rice_after
              ? `${m.rice_before.toFixed(2)} → ${m.rice_after.toFixed(2)}`
              : (m.rice_after ?? m.rice_before ?? 0).toFixed(2)}
          </span>
          <span className="w-12 shrink-0 text-right">
            <Status move={m} />
          </span>
        </li>
      ))}
    </ol>
  );
}

function GraphBlock({ shown }: { shown: GraphComparison }) {
  const { latest, previous } = shown;
  return (
    <div className="min-w-0 space-y-3 bg-background p-4">
      <div className="flex flex-wrap items-baseline gap-2">
        <h3 className="text-sm font-semibold">{LABEL[shown.graph]}</h3>
        {latest && (
          <span className="text-xs text-muted-foreground">
            <Link href={runHref(latest.id)} className="font-mono hover:text-foreground hover:underline">
              {formatKey("run", latest.id)}
            </Link>
            {previous && (
              <>
                {" against "}
                <Link href={runHref(previous.id)} className="font-mono hover:text-foreground hover:underline">
                  {formatKey("run", previous.id)}
                </Link>
              </>
            )}
          </span>
        )}
      </div>
      {shown.state === "no_run" && <p className="text-xs text-muted-foreground">No finished run yet.</p>}
      {shown.state === "first" && <p className="text-xs text-muted-foreground">One run only: nothing to compare yet.</p>}
      {shown.state === "no_summary" && (
        <p className="text-xs text-muted-foreground">
          No summary for {shown.without_summary.map((id) => formatKey("run", id)).join(" and ")} (older than this view, failed, or
          stopped before ranking): nothing to compare.
        </p>
      )}
      {shown.comparison && (
        <>
          <Changes changes={shown.comparison.changes} />
          {shown.graph === "prioritize" && (
            <div className="space-y-1.5">
              <p className="text-xs text-muted-foreground">
                Top ten as the run ranked it (René&apos;s ranking, before any PO override), then what left it. Matched by
                title text: ids change across resets, so a title René writes differently reads as one request leaving and
                another entering.
              </p>
              {shown.comparison.lens_changed && <p className="text-xs text-warn">The two runs ranked under different lenses.</p>}
              <Ranking moves={shown.comparison.ranking} />
            </div>
          )}
        </>
      )}
    </div>
  );
}

/** One graph's block, on its stage page (TC.23); the API answers for both graphs in one call. */
export function Comparison({ graph }: { graph: GraphComparison["graph"] }) {
  const comparison = useQuery({ queryKey: ["runs", "comparison"], queryFn: api.comparison, refetchInterval: 30_000 });
  const shown = comparison.data?.find((c) => c.graph === graph);
  return (
    <section className="overflow-hidden rounded-xl border bg-background" aria-label="Compared with the previous run">
      <header className="flex flex-wrap items-baseline gap-x-4 gap-y-1 border-b px-4 py-3">
        <h2 className="text-sm font-semibold">Compared with the previous run</h2>
        <p className="text-xs text-muted-foreground">
          The latest {LABEL[graph]} against the run before, from what each kept when it ended. Computed by code.
        </p>
      </header>
      {comparison.error ? (
        <p className="px-4 py-3 text-xs text-bad">The comparison could not be read: {comparison.error.message}</p>
      ) : !comparison.data ? (
        <p className="px-4 py-3 text-xs text-muted-foreground">Loading…</p>
      ) : shown ? (
        <GraphBlock shown={shown} />
      ) : (
        <p className="px-4 py-3 text-xs text-muted-foreground">The API sent no comparison for {LABEL[graph]}.</p>
      )}
    </section>
  );
}
