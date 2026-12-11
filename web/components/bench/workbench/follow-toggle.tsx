"use client";

import { LocateFixed } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { Slot } from "@/lib/bench-workbench";
import { ActionHint } from "../action-hint";
import { BENCH } from "../dictionary";

const W = BENCH.workbench.sessionsCard;

/**
 * A chat's « Follow » (round 9; FigCraft « Bench · Components », Follow toggle): on, it reads « Following », filled,
 * and while the session runs the question running is selected and shown; off, « Follow », quiet. Words say the state,
 * never the icon alone; `aria-pressed` says it to a screen reader. Off for a recorded conversation (it never runs).
 */
export function FollowToggle({ slot, on, disabled = false, onChange }: { slot: Slot; on: boolean; disabled?: boolean; onChange: (on: boolean) => void }) {
  return (
    <ActionHint hint={on ? W.followOn : W.followOff} wrap>
      <Button size="sm" variant={on ? "secondary" : "ghost"} aria-pressed={on} aria-label={W.follow(slot)} disabled={disabled} onClick={() => onChange(!on)}>
        <LocateFixed aria-hidden /> {on ? W.followingShort : W.followShort}
      </Button>
    </ActionHint>
  );
}
