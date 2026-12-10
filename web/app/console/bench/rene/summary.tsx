"use client";

/**
 * René's figures over a group of answers (ADR-120), drawn wherever the bench shows a group: a model's column in
 * Results, an area, a side of the comparison, a session's score. Four plain tables, the shape of
 * api/app/bench/targets/rene/summary.py: the owner's gates, the eval's figures, code's gates (with the answer
 * attempts its check refused, per check, and the answers they were), and tool use with the intent's routes. Figures
 * that are not René's (an older shape) fall back to the plain JSON.
 */
import type { ReactNode } from "react";
import { PLAIN } from "@/components/bench/target";
import { cn } from "@/lib/utils";
import {
  asSummary,
  codeGateRows,
  layersLine,
  metricRows,
  refusalRows,
  routesLine,
  toolCell,
  type Gate,
  type ReneSummary as Summary,
  type Row,
} from "./summary-model";
import { SUMMARY } from "./summary-words";

const TH = "py-0.5 pr-3 text-left font-normal text-muted-foreground";
const TD = "py-0.5 pr-3 font-mono tabular-nums";
const HEAD = "text-[10px] tracking-wide text-muted-foreground uppercase";

export function ReneSummary({ figures }: { figures: Record<string, unknown> | null }) {
  if (!figures) return <p className="text-xs text-muted-foreground">{SUMMARY.empty}</p>;
  const s = asSummary(figures);
  if (!s) return <PLAIN.Summary figures={figures} />;
  return (
    <div className="space-y-3 text-xs">
      <Gates gates={s.gates} />
      <Metrics s={s} />
      <CodeGates s={s} />
      <Tools s={s} />
    </div>
  );
}

function Part({ title, hint, children }: { title: string; hint?: string; children: ReactNode }) {
  return (
    <section aria-label={title} className="min-w-0 space-y-1">
      <p className={HEAD}>{title}</p>
      {hint && <p className="text-muted-foreground">{hint}</p>}
      {children}
    </section>
  );
}

function Gates({ gates }: { gates: Gate[] }) {
  if (gates.length === 0) return null;
  return (
    <Part title={SUMMARY.head.gates} hint={SUMMARY.head.gatesHint}>
      <table className="w-full">
        <tbody>
          {gates.map((g) => (
            <tr key={g.name} className="border-t">
              <td className="py-0.5 pr-3">
                {g.name} <span className="text-muted-foreground">{SUMMARY.threshold(g.threshold)}</span>
              </td>
              <td className={cn(TD, g.ok === false && "text-bad", g.ok === true && "text-ok")}>
                {SUMMARY.ok[String(g.ok) as "true" | "false" | "null"]} {g.value}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </Part>
  );
}

function RowsTable({ rows, extra }: { rows: Row[]; extra?: ReactNode }) {
  return (
    <table className="w-full">
      <tbody>
        {rows.map((r) => (
          <tr key={r.key} className="border-t">
            <td className="py-0.5 pr-3" title={r.hint}>
              {r.label}
            </td>
            <td className={TD}>{r.value}</td>
          </tr>
        ))}
        {extra}
      </tbody>
    </table>
  );
}

function Metrics({ s }: { s: Summary }) {
  return (
    <Part title={SUMMARY.head.metrics}>
      <RowsTable
        rows={metricRows(s.metrics)}
        extra={
          Object.keys(s.metrics.layers).length > 0 && (
            <tr className="border-t">
              <td className="py-0.5 pr-3">{SUMMARY.head.layers}</td>
              <td className={TD}>{layersLine(s.metrics.layers)}</td>
            </tr>
          )
        }
      />
    </Part>
  );
}

function CodeGates({ s }: { s: Summary }) {
  const refusals = refusalRows(s.code_gates);
  return (
    <Part title={SUMMARY.head.codeGates} hint={SUMMARY.head.codeGatesHint}>
      <RowsTable rows={codeGateRows(s.code_gates)} />
      <table className="mt-1 w-full" aria-label={SUMMARY.head.refusals}>
        <thead>
          <tr>
            <th className={TH}>{SUMMARY.check_}</th>
            <th className={TH}>{SUMMARY.attempts}</th>
            <th className={TH}>{SUMMARY.answers}</th>
          </tr>
        </thead>
        <tbody>
          {refusals.map((r) => (
            <tr key={r.check} className={cn("border-t align-top", r.attempts === 0 && "text-muted-foreground")}>
              <td className="py-0.5 pr-3">
                <abbr title={r.hint} className="no-underline">
                  {r.label}
                </abbr>
              </td>
              <td className={cn(TD, r.attempts > 0 && "text-bad")}>{r.attempts}</td>
              <td className={TD}>
                {r.answers}
                {r.questions.length > 0 && (
                  <span className="block font-sans text-muted-foreground">
                    {r.questions.map((q) => SUMMARY.answerAt(q.session_id, q.question_id)).join(" · ")}
                  </span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </Part>
  );
}

function Tools({ s }: { s: Summary }) {
  const { calls, routes, intent_fallbacks } = s.tools;
  return (
    <Part title={SUMMARY.head.tools}>
      {calls.length === 0 ? (
        <p className="text-muted-foreground">{SUMMARY.noTool}</p>
      ) : (
        <table className="w-full">
          <thead>
            <tr>
              <th className={TH}>{SUMMARY.tool_}</th>
              <th className={TH}>{SUMMARY.calls}</th>
            </tr>
          </thead>
          <tbody>
            {calls.map((c) => (
              <tr key={c.name} className="border-t">
                <td className="py-0.5 pr-3 font-mono">{c.name}</td>
                <td className={cn(TD, c.refused > 0 && "text-bad")}>{toolCell(c)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <dl className="grid grid-cols-[max-content_1fr] gap-x-3 gap-y-0.5">
        <dt className="text-muted-foreground">{SUMMARY.head.routes}</dt>
        <dd className="font-mono tabular-nums">{routesLine(routes)}</dd>
        <dt className="text-muted-foreground">{SUMMARY.head.intentFallbacks}</dt>
        <dd className="font-mono tabular-nums">{intent_fallbacks}</dd>
      </dl>
    </Part>
  );
}
