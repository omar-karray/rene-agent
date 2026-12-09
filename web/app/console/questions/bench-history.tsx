"use client";

import { SlidersHorizontal, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Skeleton } from "@/components/ui/skeleton";
import { QueryError } from "../_components/status";
import { SLOTS, type HistoryRow } from "./bench-api";
import { tallyText } from "./bench-score";

/*
 * Launch control and history (TC.32, ADR-094). « Launch options »: the set's first questions only, several passes
 * (a new session each, to read the spread of a model's answers), the questions that write (only with ASSISTANT_WRITES
 * on). « History »: every session of the set and of the other versions of its source, newest first, with the prompt
 * versions its answers sent and code's totals per chat: what moved between two runs, and why.
 */

export type LaunchOptions = { limit: number | null; repeat: number; writes: boolean };
export const DEFAULT_LAUNCH: LaunchOptions = { limit: null, repeat: 1, writes: false };
const MAX_REPEAT = 10; // api/app/bench/routes.py

const FIELD = "h-7 w-16 rounded-md border bg-background px-2 text-xs tabular-nums outline-none focus-visible:ring-2 focus-visible:ring-ring/50";

export function LaunchOptionsButton({
  value,
  onChange,
  questions,
  writes,
}: {
  value: LaunchOptions;
  onChange: (next: LaunchOptions) => void;
  questions: number;
  /** The set's questions that write: the opt-in shows only when there are some. */
  writes: number;
}) {
  const changed = value.limit !== null || value.repeat > 1 || value.writes;
  return (
    <Popover>
      <PopoverTrigger asChild>
        <Button size="icon-sm" variant={changed ? "secondary" : "ghost"} aria-label="Launch options" title="Launch options: limit, passes, writes">
          <SlidersHorizontal aria-hidden />
        </Button>
      </PopoverTrigger>
      <PopoverContent align="end" className="space-y-2">
        <label className="flex items-center justify-between gap-2">
          <span>First questions only</span>
          <input
            type="number"
            min={1}
            max={questions || undefined}
            placeholder="all"
            className={FIELD}
            value={value.limit ?? ""}
            onChange={(e) => onChange({ ...value, limit: e.target.value ? Math.max(1, Number(e.target.value)) : null })}
          />
        </label>
        <label className="flex items-center justify-between gap-2">
          <span>Passes (a new session each)</span>
          <input
            type="number"
            min={1}
            max={MAX_REPEAT}
            className={FIELD}
            value={value.repeat}
            onChange={(e) => onChange({ ...value, repeat: Math.min(MAX_REPEAT, Math.max(1, Number(e.target.value) || 1)) })}
          />
        </label>
        {writes > 0 && (
          <label className="flex items-start gap-2">
            <input type="checkbox" className="mt-0.5 accent-foreground" checked={value.writes} onChange={(e) => onChange({ ...value, writes: e.target.checked })} />
            <span>
              Ask the {writes} questions that write (proposals, drafts): they change the data, so only with{" "}
              <code className="font-mono">ASSISTANT_WRITES</code> on. Off, they are skipped.
            </span>
          </label>
        )}
        <p className="text-muted-foreground">
          Several passes start new sessions on this set, labelled « pass n/N »; one pass asks in the session in use.
        </p>
      </PopoverContent>
    </Popover>
  );
}

export function BenchHistory({
  rows,
  error,
  current,
  setId,
  onPick,
  onClose,
}: {
  rows: HistoryRow[] | undefined;
  error: Error | null;
  current: number | null;
  setId: string;
  onPick: (sessionId: number) => void;
  onClose: () => void;
}) {
  const versioned = rows?.some((r) => r.version !== null) ?? false;
  return (
    <section aria-label="Session history" className="space-y-2 rounded-xl border bg-background px-3 py-2">
      <header className="flex items-center gap-3">
        <h2 className="text-sm font-medium">History</h2>
        <span className="text-xs text-muted-foreground">
          {versioned ? "every session of this source, across its versions" : "every session of this set"}, newest first; code&apos;s
          score per chat
        </span>
        <Button size="icon-sm" variant="ghost" className="ml-auto" aria-label="Close the history" onClick={onClose}>
          <X aria-hidden />
        </Button>
      </header>
      {error && <QueryError error={error} />}
      {!rows && !error && <Skeleton className="h-20" />}
      {rows && rows.length === 0 && <p className="text-xs text-muted-foreground">No session yet.</p>}
      {rows && rows.length > 0 && (
        <div className="max-h-[40dvh] overflow-auto">
          <table className="w-full text-xs">
            <thead className="sticky top-0 bg-background text-left text-muted-foreground">
              <tr>
                <th className="py-1 pr-2 font-normal">Session</th>
                {versioned && <th className="py-1 pr-2 font-normal">Version</th>}
                {SLOTS.map((slot) => (
                  <th key={slot} className="py-1 pr-2 font-normal">
                    René {slot.toUpperCase()}
                  </th>
                ))}
                <th className="py-1 pr-2 font-normal">Prompts</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => {
                const here = r.set_id === setId;
                return (
                  <tr key={r.session.id} className="border-t align-top" aria-current={r.session.id === current || undefined}>
                    <td className="py-1 pr-2">
                      {here ? (
                        <button type="button" className="text-left underline-offset-2 hover:underline" onClick={() => onPick(r.session.id)}>
                          #{r.session.id} · {r.session.name}
                        </button>
                      ) : (
                        <span title={`On ${r.set_id}: open that version to see its answers`}>
                          #{r.session.id} · {r.session.name}
                        </span>
                      )}
                      <span className="block text-muted-foreground">{new Date(r.session.created_at).toLocaleString("en-GB")}</span>
                    </td>
                    {versioned && <td className="py-1 pr-2 font-mono">{r.version === null ? "—" : `v${r.version}`}</td>}
                    {SLOTS.map((slot) => {
                      const tool = r.tool_choice[slot];
                      return (
                        <td key={slot} className="py-1 pr-2 tabular-nums">
                          {tallyText(r.totals[slot])}
                          {tool && tool[1] > 0 && <span className="block text-muted-foreground">tool {tool[0]}/{tool[1]}</span>}
                        </td>
                      );
                    })}
                    <td className="py-1 pr-2 font-mono text-[11px] text-muted-foreground">{(r.session.prompts ?? []).join(" · ") || "—"}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
