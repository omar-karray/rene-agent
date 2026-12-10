"use client";

import { Pencil, Trash2 } from "lucide-react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { READ_ONLY_HOVER } from "@/app/console/_components/can-act";
import { cn } from "@/lib/utils";
import type { SessionRow } from "../api";
import { BENCH } from "../dictionary";
import { ModeMark, StateMark } from "../marks";
import { modelLabel, tallyParts } from "./listing";

const W = BENCH.sessions;
const C = W.columns;
const CELL = "px-2 py-1.5 align-top";
const TALLY_CLASS = {
  passed: "text-ok",
  partial: "text-warn",
  failed: "text-bad",
  unchecked: "text-muted-foreground",
  unscored: "text-muted-foreground",
  notAnswered: "text-muted-foreground",
} as const;

/** Code's verdicts on each question's latest answer, as words, and how many questions have one. */
function CodeCell({ row }: { row: SessionRow }) {
  const parts = tallyParts(row.totals);
  return (
    <span className="flex flex-col gap-0.5" title={W.tallyHint}>
      {parts.length === 0 ? (
        <span className="text-muted-foreground">{W.noAnswer}</span>
      ) : (
        <span className="flex flex-wrap gap-x-2">
          {parts.map(([part, n]) => (
            <span key={part} className={TALLY_CLASS[part]}>
              {W.tally[part](n)}
            </span>
          ))}
        </span>
      )}
      <span className="text-[11px] text-muted-foreground">{W.answered(row.grades.answered, row.questions)}</span>
    </span>
  );
}

/** The PO's grades: their mean and the share at 4 or more, how many graded. */
function GradesCell({ row }: { row: SessionRow }) {
  const g = row.grades;
  if (g.graded === 0 || g.mean === null) return <span className="text-muted-foreground">{W.notGraded}</span>;
  return (
    <span className="flex flex-col gap-0.5">
      <span>
        {BENCH.common.mean(g.mean)}
        {g.good_share !== null && ` · ${BENCH.common.goodShare(g.good_share)}`}
      </span>
      <span className="text-[11px] text-muted-foreground">{BENCH.common.graded(g.graded, g.answered)}</span>
    </span>
  );
}

/**
 * The sessions' table (ADR-120): one row per session, its name a link to its chat view, a box to pick it for Results,
 * its set, model, mode, date, state, code's tally and the PO's grades; rename, describe and delete at its end. Pure.
 */
export function SessionsTable({
  rows,
  setTitles,
  picked,
  canAct,
  onPick,
  onDescribe,
  onRemove,
}: {
  rows: SessionRow[];
  /** A set's title by its id (a set read nowhere shows its id). */
  setTitles: Record<string, string>;
  picked: readonly number[];
  canAct: boolean;
  onPick: (id: number) => void;
  onDescribe: (row: SessionRow) => void;
  onRemove: (row: SessionRow) => void;
}) {
  return (
    <section aria-label={W.title} className="overflow-x-auto rounded-xl border bg-background">
      <table className="w-full text-xs">
        <thead className="border-b text-left text-[11px] tracking-wide text-muted-foreground uppercase">
          <tr>
            <th className="w-8 px-2 py-2">
              <span className="sr-only">{C.pick}</span>
            </th>
            {[C.name, C.set, C.model, C.mode, C.date, C.state, C.code, C.grades].map((c) => (
              <th key={c} className="px-2 py-2 font-medium">
                {c}
              </th>
            ))}
            <th className="px-2 py-2">
              <span className="sr-only">{C.actions}</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const on = picked.includes(row.id);
            return (
              <tr key={row.id} className={cn("border-b last:border-0", on && "bg-muted/30")}>
                <td className={CELL}>
                  <input
                    type="checkbox"
                    checked={on}
                    onChange={() => onPick(row.id)}
                    aria-label={W.pick(row.name)}
                    className="mt-1 size-3.5 accent-foreground"
                  />
                </td>
                <td className={cn(CELL, "max-w-xs")}>
                  <Link href={`/console/bench/${row.id}`} className="font-mono text-sm font-medium underline-offset-2 hover:underline">
                    {row.name}
                  </Link>
                  {row.description && <p className="line-clamp-2 text-muted-foreground">{row.description}</p>}
                </td>
                <td className={cn(CELL, "max-w-48")}>
                  <span className="line-clamp-2" title={row.set_id}>
                    {setTitles[row.set_id] ?? row.set_id}
                  </span>
                </td>
                <td className={cn(CELL, "font-mono break-all")}>{modelLabel(row)}</td>
                <td className={CELL}>
                  <ModeMark mode={row.mode} recorded={row.recorded} />
                </td>
                <td className={cn(CELL, "whitespace-nowrap text-muted-foreground tabular-nums")}>{W.date(row.created_at)}</td>
                <td className={CELL}>
                  <StateMark state={row.state} />
                </td>
                <td className={cn(CELL, "tabular-nums")}>
                  <CodeCell row={row} />
                </td>
                <td className={cn(CELL, "tabular-nums")}>
                  <GradesCell row={row} />
                </td>
                <td className={CELL}>
                  <span className="flex justify-end gap-0.5">
                    <Button
                      size="icon-xs"
                      variant="ghost"
                      disabled={!canAct}
                      aria-label={W.describe(row.name)}
                      title={canAct ? W.describe(row.name) : BENCH.common.readOnly}
                      className={READ_ONLY_HOVER}
                      onClick={() => onDescribe(row)}
                    >
                      <Pencil aria-hidden />
                    </Button>
                    <Button
                      size="icon-xs"
                      variant="ghost"
                      disabled={!canAct || row.state === "running"}
                      aria-label={W.remove(row.name)}
                      title={!canAct ? BENCH.common.readOnly : row.state === "running" ? W.removeRunning : W.remove(row.name)}
                      className={cn(READ_ONLY_HOVER, "hover:text-bad")}
                      onClick={() => onRemove(row)}
                    >
                      <Trash2 aria-hidden />
                    </Button>
                  </span>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </section>
  );
}
