import { CircleAlert, CircleDashed, CircleDot, CircleMinus, Clock, UserRound, type LucideIcon } from "lucide-react";

import { cn } from "@/lib/utils";
import { ReneMark } from "../rene-mark";

/*
 * An item's state in the agent's analysis, one mark everywhere (the inbox row at 12 px, the detail panel at 14 px): a
 * glyph, its ink, and its words, always written next to it or given as its name. Code's facts are neutral; `unread`
 * keeps the info ink (a signal, always with its words); only `done` and `live` are the agent's violet (it wrote, it
 * writes). The words come from the caller's dictionary.
 *
 * - unread: never read by the agent (R0) · to_decide: read, an item waits on a decision (R1) · partial: one put off
 *   (R2) · done: read and decided (R3, the agent's mark) · out: taken out of the analysis (R4) · claimed: another
 *   person's session holds it (R5) · live: the agent reads it now (its mark waving) · failed: it could not.
 */
export const MARK_STATES = ["unread", "to_decide", "partial", "done", "out", "claimed", "live", "failed"] as const;
export type MarkState = (typeof MARK_STATES)[number];

type Look = { glyph: LucideIcon | "agent"; glyphInk: string; labelInk: string };

export const STATE_LOOK: Record<MarkState, Look> = {
  unread: { glyph: CircleDashed, glyphInk: "text-info", labelInk: "text-info" },
  to_decide: { glyph: CircleDot, glyphInk: "text-foreground", labelInk: "text-foreground" },
  partial: { glyph: Clock, glyphInk: "text-muted-foreground", labelInk: "text-muted-foreground" },
  done: { glyph: "agent", glyphInk: "text-ai", labelInk: "text-foreground" },
  out: { glyph: CircleMinus, glyphInk: "text-muted-foreground", labelInk: "text-muted-foreground" },
  claimed: { glyph: UserRound, glyphInk: "text-foreground", labelInk: "text-foreground" },
  live: { glyph: "agent", glyphInk: "text-ai", labelInk: "text-ai" },
  failed: { glyph: CircleAlert, glyphInk: "text-bad", labelInk: "text-foreground" },
};

/** The glyph alone, decorative (its words are next to it). */
export function StateGlyph({ state, size = 14, className }: { state: MarkState; size?: 12 | 14; className?: string }) {
  const look = STATE_LOOK[state];
  if (look.glyph === "agent") {
    return <ReneMark size={size} tone="current" motion={state === "live" ? "working" : "rest"} className={cn(look.glyphInk, className)} />;
  }
  const Icon = look.glyph;
  return <Icon aria-hidden strokeWidth={2} style={{ width: size, height: size }} className={cn("shrink-0", look.glyphInk, className)} />;
}

/** The mark: the glyph and the state's words in its ink; `labelHidden`: the words for screen readers only. */
export function StateMark({
  state,
  label,
  size = 14,
  labelHidden = false,
  className,
}: {
  state: MarkState;
  label: string;
  size?: 12 | 14;
  labelHidden?: boolean;
  className?: string;
}) {
  return (
    <span
      data-slot="state-mark"
      data-state={state}
      title={labelHidden ? label : undefined}
      className={cn("inline-flex min-w-0 items-center gap-1.5", STATE_LOOK[state].labelInk, className)}
    >
      <StateGlyph state={state} size={size} />
      <span className={cn("min-w-0", labelHidden && "sr-only")}>{label}</span>
    </span>
  );
}
