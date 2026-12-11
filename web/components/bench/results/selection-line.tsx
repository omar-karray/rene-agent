"use client";

import { useState } from "react";
import { ListChecks } from "lucide-react";
import { Button } from "@/components/ui/button";
import { sourceLine, type Results } from "@/lib/bench-results";
import { cn } from "@/lib/utils";
import { BENCH } from "../dictionary";
import { SessionsModal } from "./sessions-modal";

/*
 * Results' selection line (FigCraft « Results / Selection line », Default | Given): the latest golden pass, or the
 * sessions picked in the « Pick sessions » modal (a set and its sessions, or ids typed there); under it, what was read
 * and how it was chosen. One row of controls: every edit is in the modal.
 */

const W = BENCH.results;

export function SelectionLine({ results, given, onGiven }: { results: Results | undefined; given: number[] | null; onGiven: (ids: number[] | null) => void }) {
  const [open, setOpen] = useState(false);
  const shown = results?.selection.sessions.map((s) => ({ id: s.session_id, set_id: s.set_id, name: s.name })) ?? [];
  return (
    <div className="space-y-1">
      <div className="flex flex-wrap items-center gap-2">
        <Button size="sm" variant="outline" aria-pressed={given === null} className={cn(given === null && "bg-muted")} onClick={() => onGiven(null)}>
          {W.selection.defaultPass}
        </Button>
        <Button size="sm" variant="outline" aria-pressed={given !== null} className={cn(given !== null && "bg-muted")} onClick={() => setOpen(true)}>
          <ListChecks aria-hidden /> {W.picker.pick}
        </Button>
      </div>
      {results && <p className="text-xs text-muted-foreground">{sourceLine(results)}</p>}
      <SessionsModal open={open} onOpenChange={setOpen} kind="read" shown={shown} onRead={(ids) => onGiven(ids)} />
    </div>
  );
}
