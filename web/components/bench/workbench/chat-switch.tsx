"use client";

import { Plus, Rows2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { Activity } from "@/lib/bench-activity";
import { SLOTS, type Slot } from "@/lib/bench-workbench";
import { cn } from "@/lib/utils";
import { READ_ONLY_HOVER } from "@/app/console/_components/can-act";
import { ActivityDot } from "../activity";
import type { Session } from "../api";
import { BENCH } from "../dictionary";

const W = BENCH.workbench.chatSwitch;

/*
 * Which chat the workbench shows, above it (the owner's round 1, 2026-12-11: one chat at a time by default, no
 * show/hide button). Two segments, « A · <session> » and « B · <session> » (« + Chat B » while B shows none: a click
 * opens it, ready to pick or start a session), and « Both », which shows A above B to compare them (on only once B
 * shows a session). With both shown, a segment shows that chat alone again. Both chats keep their session either way:
 * the questions' dots and the Sessions card follow both. Stacked rather than side by side: the chats are text, and the
 * right column halved again would break their lines.
 */

export function ChatSwitch({
  shown,
  both,
  sessions,
  live,
  onShow,
  onBoth,
}: {
  /** The chat shown alone (both shown: ignored). */
  shown: Slot;
  both: boolean;
  /** The session each chat shows. */
  sessions: Record<Slot, Session | null>;
  live: Record<Slot, Activity>;
  onShow: (slot: Slot) => void;
  onBoth: () => void;
}) {
  const canBoth = sessions.b !== null;
  return (
    <div className="flex h-11 shrink-0 items-center gap-2 border-b px-3">
      <div role="group" aria-label={W.label} className="inline-flex h-8 min-w-0 items-center rounded-lg bg-muted p-[3px] text-muted-foreground">
        {SLOTS.map((slot) => {
          const session = sessions[slot];
          const active = both || shown === slot;
          const empty = session === null && slot === "b";
          return (
            <button
              key={slot}
              type="button"
              aria-pressed={active}
              title={empty ? W.addHint : both ? W.aloneHint(slot) : W.showHint(slot, session?.name ?? null)}
              onClick={() => onShow(slot)}
              className={cn(
                "inline-flex h-full min-w-0 items-center gap-1.5 rounded-md px-2 text-xs font-medium whitespace-nowrap transition-colors outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring/50",
                active && "bg-background text-foreground shadow-sm",
              )}
            >
              {empty ? (
                <>
                  <Plus aria-hidden className="size-3.5" /> {W.addB}
                </>
              ) : (
                <>
                  <span className="font-mono">{slot.toUpperCase()}</span>
                  <ActivityDot activity={live[slot]} />
                  <span className="max-w-48 min-w-0 truncate font-mono text-[11px] font-normal">{session?.name ?? W.noSession}</span>
                </>
              )}
            </button>
          );
        })}
      </div>
      <span className="ml-auto" />
      <Button
        size="sm"
        variant={both ? "secondary" : "ghost"}
        aria-pressed={both}
        disabled={!canBoth}
        title={!canBoth ? W.bothOff : both ? W.bothOn : W.bothHint}
        className={READ_ONLY_HOVER}
        onClick={onBoth}
      >
        <Rows2 aria-hidden /> {W.both}
      </Button>
    </div>
  );
}
