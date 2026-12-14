"use client";

import { X } from "lucide-react";
import { useT } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { cn } from "@/lib/utils";

/*
 * The selection bar (design-2/flux/spec.md § 5, board 4): in place of the toolbar while a row is checked. Its box checks
 * every loaded row or none; « Marquer comme lu », « Marquer comme non lu »; « Envoyer à l'analyse » sends René, in the
 * chat, only the checked rows still waiting on the analysis (`/analyser FB-a FB-b`, the path the chat already takes),
 * and says how many; × (or Esc) clears.
 */

type Props = {
  count: number;
  state: "none" | "some" | "all";
  /** How many of the checked rows « Envoyer à l'analyse » would send. */
  toAnalyse: number;
  busy: boolean;
  onAll: (checked: boolean) => void;
  onRead: (seen: boolean) => void;
  onAnalyse: () => void;
  onClear: () => void;
  className?: string;
};

export function SelectionBar({ count, state, toAnalyse, busy, onAll, onRead, onAnalyse, onClear, className }: Props) {
  const t = useT();
  const i = t.flux.inbox;
  return (
    <div role="toolbar" aria-label={i.selected(count)} className={cn("flex min-h-10 items-start gap-2 rounded-lg bg-muted/60 px-2.5 py-1.5", className)}>
      {/* the actions wrap on a narrow pane; the close button stays on the first line, at the end */}
      <div className="flex min-w-0 flex-1 flex-wrap items-center gap-2">
        <label className="flex items-center gap-2 text-xs font-medium">
          <Checkbox
            checked={state === "all" ? true : state === "some" ? "indeterminate" : false}
            aria-label={state === "all" ? i.clearSelection : i.selectAll}
            onCheckedChange={() => onAll(state !== "all")}
          />
          <span aria-live="polite">{i.selected(count)}</span>
        </label>
        <Button variant="outline" size="xs" disabled={busy} onClick={() => onRead(true)}>
          {i.markRead}
        </Button>
        <Button variant="outline" size="xs" disabled={busy} onClick={() => onRead(false)}>
          {i.markUnread}
        </Button>
        <Button variant="outline" size="xs" disabled={toAnalyse === 0} title={i.sendHint(toAnalyse)} onClick={onAnalyse}>
          {i.sendToAnalysis}
          {toAnalyse > 0 && toAnalyse !== count && <span className="font-mono text-[11px] tabular-nums">{toAnalyse}</span>}
        </Button>
      </div>
      <Button variant="ghost" size="icon-xs" className="mt-0.5 shrink-0" aria-label={i.clearSelection} title={i.clearSelection} onClick={onClear}>
        <X aria-hidden />
      </Button>
    </div>
  );
}
