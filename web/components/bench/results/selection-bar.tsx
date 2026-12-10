"use client";

/**
 * What Results reads: the default pass (the latest session of each model on each area's latest set), or the sessions
 * given (by the Sessions table's checkboxes, `?sessions=7,9`; the picker; or typed ids). The sessions read show as
 * chips by name and model, their description on hover; the source line says how they were chosen.
 */
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import { BENCH } from "../dictionary";
import { parseSessionIds, sourceLine } from "./pass";
import { SessionPicker, type PickedSession } from "./session-picker";
import type { Results } from "./types";

const W = BENCH.results.selection;

export function SelectionBar({
  results,
  given,
  onGiven,
}: {
  results: Results | undefined;
  /** The sessions given; null: the default pass. */
  given: readonly number[] | null;
  onGiven: (ids: number[] | null) => void;
}) {
  const [draft, setDraft] = useState(given?.join(", ") ?? "");
  const parsed = parseSessionIds(draft);
  const refused = draft.trim() !== "" && parsed === null;
  const read: PickedSession[] = (results?.selection.sessions ?? []).map((s) => ({ id: s.session_id, name: s.name, model: s.model }));
  return (
    <div className="space-y-1.5">
      <div className="flex flex-wrap items-center gap-2">
        <Button
          size="sm"
          variant="outline"
          aria-pressed={given === null}
          className={cn(given === null && "bg-muted")}
          title={W.defaultHint}
          onClick={() => {
            setDraft("");
            onGiven(null);
          }}
        >
          {W.defaultPass}
        </Button>
        <SessionPicker
          label={W.pick}
          picked={read}
          onRead={(sessions) => {
            const ids = sessions.map((s) => s.id);
            setDraft(ids.join(", "));
            onGiven(ids);
          }}
        />
        <form
          className="flex items-center gap-1.5"
          onSubmit={(e) => {
            e.preventDefault();
            if (parsed?.length) onGiven(parsed);
          }}
        >
          <label htmlFor="results-sessions" className="text-xs text-muted-foreground">
            {W.typeIds}
          </label>
          <Input
            id="results-sessions"
            className="h-7 w-56 font-mono text-xs"
            placeholder={W.idsPlaceholder}
            value={draft}
            aria-invalid={refused}
            onChange={(e) => setDraft(e.target.value)}
          />
          <Button size="sm" variant="outline" type="submit" disabled={!parsed?.length}>
            {W.read}
          </Button>
          {read.length > 0 && (
            <Button size="sm" variant="ghost" type="button" onClick={() => setDraft(read.map((s) => s.id).join(", "))}>
              {W.edit}
            </Button>
          )}
        </form>
        {refused && <span className="text-xs text-bad">{W.refused}</span>}
      </div>
      {results && results.selection.sessions.length > 0 && (
        <ul className="flex flex-wrap gap-1" aria-label={BENCH.results.picker.title}>
          {results.selection.sessions.map((s) => (
            <li key={s.session_id} className="inline-flex items-baseline gap-1 rounded-md border px-1.5 py-0.5 text-[11px]" title={s.description ?? undefined}>
              <span className="font-mono">{s.name}</span>
              <span className="text-muted-foreground">{s.model}</span>
              <span lang="fr" className="text-muted-foreground">
                · {s.area}
              </span>
            </li>
          ))}
        </ul>
      )}
      {results && <p className="text-xs text-muted-foreground">{sourceLine(results)}</p>}
    </div>
  );
}
