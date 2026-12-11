"use client";

import { useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import type { ResultsParts } from "@/components/bench/results/target-parts";
import type { Results } from "@/lib/bench-results";
import { type SideKey, type Versus } from "@/lib/bench-versus";
import { cn } from "@/lib/utils";
import { areaGateText, codeGateTable, gateTable, refusalTable, refusedPerCheck, toolTable, type Columns } from "./results-model";
import { RESULTS } from "./results-words";
import { asSummary, routesLine, toolCell, type ReneSummary } from "./summary-model";
import { SUMMARY } from "./summary-words";
import type { RefusalCheck } from "./trace-model";

/*
 * René's tables in Results (TC.34a, TC.32; restored from the old Results tab): the owner's gates with a column per
 * model; « Code's gates », what code did to each model's answers on their way, over the turns René had (per model, the
 * tool calls and what came of them, the steered turns, the retries, the fallbacks, the links dropped or reworded; per
 * model, the answer attempts code's check refused per named check, a count opening its answers; per area, each model's
 * refusals in a cell); and in the comparison, each side's tools, the intent's routes and what code refused. Every
 * number is the API's (`Results.target`, `Versus.target`: René's summary per group); English only (ADR-025).
 */

const TH = "py-1 pr-3 text-left font-normal text-muted-foreground"; // as Results' other tables
const TD = "py-1 pr-3 font-mono tabular-nums";

function columnsOf(keys: readonly string[], figures: Record<string, Record<string, unknown> | null> | undefined): Columns {
  return Object.fromEntries(keys.map((k) => [k, asSummary(figures?.[k] ?? null)]));
}

function ReneGates({ results: r }: { results: Results }) {
  const keys = r.models.map((m) => m.key);
  const rows = gateTable(keys, columnsOf(keys, r.target));
  return (
    <div className="space-y-2 rounded-xl border bg-background px-4 py-3">
      <h2 className="text-sm font-medium">{RESULTS.gates.title}</h2>
      <p className="text-xs text-muted-foreground">{RESULTS.gates.hint}</p>
      <table className="w-full text-xs">
        <thead>
          <tr>
            <th className={TH}>{RESULTS.gates.gate}</th>
            {r.models.map((m) => (
              <th key={m.key} className={TH}>
                {m.name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map(({ gate, cells }) => (
            <tr key={gate.name} className="border-t">
              <td className="py-1 pr-3">
                {gate.name} <span className="text-muted-foreground">{SUMMARY.threshold(gate.threshold)}</span>
              </td>
              {keys.map((k) => {
                const mine = cells[k];
                return (
                  <td key={k} className={cn(TD, mine?.ok === false && "text-bad", mine?.ok === true && "text-ok")}>
                    {mine ? `${SUMMARY.ok[String(mine.ok) as "true" | "false" | "null"]} ${mine.value}` : SUMMARY.none}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function ReneCodeGates({ results: r, onOpen }: { results: Results; onOpen: (session: number, question: string | null) => void }) {
  const [chosen, setChosen] = useState<{ check: RefusalCheck; model: string } | null>(null);
  const keys = r.models.map((m) => m.key);
  const columns = columnsOf(keys, r.target);
  if (!keys.some((k) => columns[k])) return null;
  const nameOf = (key: string) => r.models.find((m) => m.key === key)?.name ?? key;
  const areaOf = (session: number) => r.selection.sessions.find((s) => s.session_id === session)?.area ?? "";
  const rows = codeGateTable(keys, columns);
  const refusals = refusalTable(keys, columns);
  const picked = chosen && refusals.find((x) => x.check === chosen.check);
  const listed = picked && chosen ? picked.cells[chosen.model].questions : [];
  const W = RESULTS.codeGates;
  return (
    <section aria-label={W.title} className="space-y-3 rounded-xl border bg-background px-4 py-3">
      <header className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <h2 className="text-sm font-medium">{W.title}</h2>
        <p className="min-w-0 flex-1 text-xs text-muted-foreground">{W.hint}</p>
      </header>
      <div className="grid gap-4 lg:grid-cols-2">
        <table className="w-full text-xs">
          <caption className="pb-1 text-left text-[11px] text-muted-foreground">{W.calls}</caption>
          <thead>
            <tr>
              <th className={TH}>{W.perModel}</th>
              {r.models.map((m) => (
                <th key={m.key} className={TH}>
                  {m.name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.key} className="border-t">
                <td className="py-1 pr-3" title={row.hint}>
                  {row.label}
                </td>
                {keys.map((k) => (
                  <td key={k} className={TD}>
                    {row.values[k]}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
        <div className="space-y-2">
          <table className="w-full text-xs">
            <caption className="pb-1 text-left text-[11px] text-muted-foreground">{W.refusals}</caption>
            <thead>
              <tr>
                <th className={TH}>{W.check}</th>
                {r.models.map((m) => (
                  <th key={m.key} className={TH}>
                    {m.name}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {refusals.map((row) => (
                <tr key={row.check} className="border-t">
                  <td className="py-1 pr-3" title={row.hint}>
                    {row.label}
                  </td>
                  {keys.map((k) => {
                    const cell = row.cells[k];
                    return (
                      <td key={k} className={cn(TD, cell.attempts > 0 && "text-bad")}>
                        {cell.attempts ? (
                          <Button
                            size="xs"
                            variant="link"
                            className="h-auto p-0 font-mono text-bad"
                            aria-label={W.list(nameOf(k), row.label, cell.answers)}
                            onClick={() => setChosen({ check: row.check, model: k })}
                          >
                            {cell.attempts} ({cell.answers})
                          </Button>
                        ) : (
                          0
                        )}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
          {picked && chosen && (
            <div className="space-y-1 border-t pt-2 text-xs">
              <p className="flex items-center gap-2">
                <span className="font-medium">{W.listed(nameOf(chosen.model), picked.label, listed.length)}</span>
                <Button size="xs" variant="ghost" onClick={() => setChosen(null)}>
                  {W.close}
                </Button>
              </p>
              <ul className="flex flex-wrap gap-1.5">
                {listed.map((a) => (
                  <li key={a.answer_id}>
                    <Button size="xs" variant="outline" className="font-mono" onClick={() => onOpen(a.session_id, a.question_id)}>
                      #{a.session_id} {a.question_id}
                      <span lang="fr" className="font-sans text-muted-foreground">
                        {areaOf(a.session_id)}
                      </span>
                    </Button>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </div>
      <table className="w-full text-xs">
        <caption className="pb-1 text-left text-[11px] text-muted-foreground">{W.perArea}</caption>
        <thead>
          <tr>
            <th className={TH}>{W.area}</th>
            {r.models.map((m) => (
              <th key={m.key} className={TH}>
                {m.name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {r.areas.map((row) => (
            <tr key={row.session_id} className="border-t">
              <td className="py-1 pr-3">
                <Button size="xs" variant="link" className="h-auto p-0" onClick={() => onOpen(row.session_id, null)}>
                  <span lang="fr">{row.area}</span>
                </Button>{" "}
                <span className="font-mono text-muted-foreground">#{row.session_id}</span>
              </td>
              {keys.map((k) => (
                <td key={k} className={TD}>
                  {row.models[k] ? areaGateText(asSummary(row.target?.[k] ?? null)?.code_gates) : SUMMARY.none}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

function ReneVersusTools({ versus: v, keys, sideName }: { versus: Versus; keys: readonly SideKey[]; sideName: (side: SideKey) => ReactNode }) {
  const sides = Object.fromEntries(keys.map((k) => [k, asSummary(v.target[k] ?? null)])) as Record<SideKey, ReneSummary | null>;
  const rows = toolTable(keys, sides);
  const W = RESULTS.tools;
  // the figures under the tools, in the same table: each side's column lines up from the tools to the gates
  const line = (label: string, cell: (s: ReneSummary) => string) => (
    <tr key={label}>
      <th scope="row" className="py-0.5 pr-3 text-left font-normal text-muted-foreground">
        {label}
      </th>
      {keys.map((k) => {
        const s = sides[k];
        return (
          <td key={k} className="py-0.5 pr-3 font-mono tabular-nums">
            {s ? cell(s) : SUMMARY.none}
          </td>
        );
      })}
    </tr>
  );
  return (
    <div className="space-y-2 border-t pt-2 text-xs">
      <h3 className="font-medium">{W.title}</h3>
      {rows.length === 0 && <p className="text-muted-foreground">{W.none}</p>}
      <div className="max-h-[32rem] overflow-auto">
        <table className="w-full">
          {rows.length > 0 && (
            <>
              <thead>
                <tr>
                  <th className={TH}>{W.tool}</th>
                  {keys.map((k) => (
                    <th key={k} className={TH}>
                      {sideName(k)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr key={row.name} className="border-t">
                    <td className="py-1 pr-3 font-mono">{row.name}</td>
                    {keys.map((k) => {
                      const c = row.cells[k];
                      return (
                        <td key={k} className={cn(TD, c?.refused && "text-bad")}>
                          {c ? toolCell(c) : SUMMARY.none}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </>
          )}
          <tbody className="border-t">
            <tr>
              <td className="pt-2" />
              {keys.map((k) => (
                <td key={k} className="pt-2 pr-3 font-medium">
                  {sideName(k)}
                </td>
              ))}
            </tr>
            {line(W.routes, (s) => routesLine(s.tools.routes))}
            {line(W.intentFallbacks, (s) => String(s.tools.intent_fallbacks))}
            {line(W.refusedPerCheck, (s) => refusedPerCheck(s.code_gates))}
            {line(W.refusedCalls, (s) => String(s.code_gates.refused_calls ?? 0))}
            {line(W.retries, (s) => W.retriesCell(s.code_gates.retried ?? 0, s.code_gates.fallbacks ?? 0, s.code_gates.steered ?? 0))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

/** René's parts of Results, handed to `BenchResults` by the bench's page. */
export const RENE_RESULTS: ResultsParts = { Gates: ReneGates, CodeGates: ReneCodeGates, VersusTools: ReneVersusTools };

