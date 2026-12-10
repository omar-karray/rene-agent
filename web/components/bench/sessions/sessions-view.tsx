"use client";

import { BarChart3, Plus, X } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { READ_ONLY_HOVER } from "@/app/console/_components/can-act";
import type { SessionRow } from "../api";
import { BENCH } from "../dictionary";
import { resultsHref } from "./listing";
import { SessionsTable } from "./sessions-table";

const W = BENCH.sessions;

/**
 * The Sessions page (ADR-120): the title, « New session » and the way to Results with the sessions picked; the
 * filters; the table, or why it is empty. Pure: the page reads the API and holds what is picked.
 */
export function SessionsView({
  rows,
  filtered,
  filters,
  setTitles,
  picked,
  canAct,
  error,
  onNew,
  onPick,
  onClearPicked,
  onDescribe,
  onRemove,
}: {
  rows: SessionRow[];
  /** A filter is on: an empty table says « no match », not « no session yet ». */
  filtered: boolean;
  filters: ReactNode;
  setTitles: Record<string, string>;
  picked: readonly number[];
  canAct: boolean;
  error: string | null;
  onNew: () => void;
  onPick: (id: number) => void;
  onClearPicked: () => void;
  onDescribe: (row: SessionRow) => void;
  onRemove: (row: SessionRow) => void;
}) {
  return (
    <div className="space-y-4">
      <header className="flex flex-wrap items-end gap-3">
        <div className="min-w-0 flex-1 space-y-1">
          <h1 className="text-lg font-semibold">{W.title}</h1>
          <p className="max-w-3xl text-sm text-muted-foreground">{W.intro}</p>
        </div>
        {picked.length > 0 ? (
          <span className="flex items-center gap-1">
            <Button size="sm" variant="outline" asChild>
              <Link href={resultsHref(picked)}>
                <BarChart3 aria-hidden /> {W.results(picked.length)}
              </Link>
            </Button>
            <Button size="icon-sm" variant="ghost" aria-label={W.clearPicked} title={W.clearPicked} onClick={onClearPicked}>
              <X aria-hidden />
            </Button>
          </span>
        ) : (
          <Button size="sm" variant="outline" disabled title={W.resultsHint}>
            <BarChart3 aria-hidden /> {W.results(0)}
          </Button>
        )}
        <Button size="sm" disabled={!canAct} title={canAct ? undefined : BENCH.common.readOnly} className={READ_ONLY_HOVER} onClick={onNew}>
          <Plus aria-hidden /> {W.newSession}
        </Button>
      </header>

      {filters}
      {error && (
        <p role="alert" className="text-xs text-bad">
          {error}
        </p>
      )}

      {rows.length === 0 ? (
        <p className="rounded-xl border border-dashed px-4 py-6 text-center text-sm text-muted-foreground">{filtered ? W.noMatch : W.empty}</p>
      ) : (
        <SessionsTable
          rows={rows}
          setTitles={setTitles}
          picked={picked}
          canAct={canAct}
          onPick={onPick}
          onDescribe={onDescribe}
          onRemove={onRemove}
        />
      )}
    </div>
  );
}
