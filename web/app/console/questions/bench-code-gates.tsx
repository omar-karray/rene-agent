"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { count, type Results } from "@/lib/bench-results";
import { areaGateText, codeGateRows, refusalRows, type RefusalCheck } from "@/lib/bench-trace";
import { cn } from "@/lib/utils";

/*
 * « Code's gates » in Results (TC.34a): what code did to each model's answers on their way, over the turns René had,
 * so René's tuning reads from data (code's check, tool use, or the model's answer). Three tables, no chart (the chart
 * redo is v3): per model, the tool calls (ran, empty, failed, refused by code before running), the steered turns, the
 * retries that passed, the fallbacks, the links code dropped or reworded; per model, the answer attempts code's check
 * refused, grouped by code into named checks (invented figure, computing, link, story form, other), a count opening
 * its answers; per area, each model's refusals in a cell. Every number is the API's (`Results.code_gates`); English
 * only (ADR-025).
 */

const TH = "py-1 pr-3 text-left font-normal text-muted-foreground"; // as Results' other tables
const TD = "py-1 pr-3 font-mono tabular-nums";

export function CodeGatesSection({ r, onOpen }: { r: Results; onOpen: (session: number, question: string | null) => void }) {
  const [chosen, setChosen] = useState<{ check: RefusalCheck; model: string } | null>(null);
  const gates = r.code_gates;
  if (!gates) return null;
  const keys = r.models.map((m) => m.key);
  const nameOf = (key: string) => r.models.find((m) => m.key === key)?.name ?? key;
  const rows = codeGateRows(keys, gates);
  const refusals = refusalRows(keys, gates);
  const picked = chosen && refusals.find((x) => x.check === chosen.check);
  const listed = picked && chosen ? picked.cells[chosen.model].questions : [];
  return (
    <section aria-label="Code's gates" className="space-y-3 rounded-xl border bg-background px-4 py-3">
      <header className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <h2 className="text-sm font-medium">Code&apos;s gates</h2>
        <p className="min-w-0 flex-1 text-xs text-muted-foreground">
          What code refused or mended on the way to each model&apos;s answers, over the turns René had. Each answer&apos;s
          trace in the workbench shows the calls and the reasons.
        </p>
      </header>
      <div className="grid gap-4 lg:grid-cols-2">
        <table className="w-full text-xs">
          <caption className="pb-1 text-left text-[11px] text-muted-foreground">Tool calls and answers</caption>
          <thead>
            <tr>
              <th className={TH}>Per model</th>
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
            <caption className="pb-1 text-left text-[11px] text-muted-foreground">
              Answer attempts refused by code&apos;s check: attempts (answers)
            </caption>
            <thead>
              <tr>
                <th className={TH}>Check</th>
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
                            aria-label={`${nameOf(k)}, ${row.label}: list the ${count(cell.answers, "answer")}`}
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
                <span className="font-medium">
                  {nameOf(chosen.model)} · {picked.label}: {count(listed.length, "answer")}
                </span>
                <Button size="xs" variant="ghost" onClick={() => setChosen(null)}>
                  close
                </Button>
              </p>
              <ul className="flex flex-wrap gap-1.5">
                {listed.map((a) => (
                  <li key={a.answer_id}>
                    <Button size="xs" variant="outline" className="font-mono" onClick={() => onOpen(a.session_id, a.question_id)}>
                      #{a.session_id} {a.question_id}
                      <span lang="fr" className="font-sans text-muted-foreground">
                        {a.area}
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
        <caption className="pb-1 text-left text-[11px] text-muted-foreground">Per area: what code refused there</caption>
        <thead>
          <tr>
            <th className={TH}>Area</th>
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
                  {areaGateText(row.code_gates?.[k])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
