import type { ReactNode } from "react";
import type { Tone } from "@/lib/health";
import type { Severity } from "@/lib/product";
import { cn } from "@/lib/utils";

/*
 * The only place the product maps a meaning to a colour, through the signal tokens of app/globals.css (a light and a
 * dark value each). Colour is for signal only, and always comes with text:
 * amber = attention (a spike, single-account pressure, a flagged message), red = bugs (S1 solid, S2 outline,
 * S3 neutral), emerald = ok or approved, violet = replay. Everything else stays neutral.
 */

/** Tone → colours, for statuses (health, model badge, run outcomes). */
export const TONE_DOT: Record<Tone, string> = {
  ok: "bg-ok-dot",
  warn: "bg-warn-dot",
  bad: "bg-bad-dot",
  off: "bg-dot-off",
  replay: "bg-replay-dot",
  pending: "bg-dot-off animate-pulse",
};

export const TONE_PILL: Record<Tone, string> = {
  ok: "border-ok-line bg-ok-subtle text-ok",
  warn: "border-warn-line bg-warn-subtle text-warn",
  bad: "border-bad-line bg-bad-subtle text-bad",
  off: "border-border bg-muted text-muted-foreground",
  replay: "border-replay-line bg-replay-subtle text-replay",
  pending: "border-border bg-muted text-muted-foreground",
};

export function StatusDot({ tone, className }: { tone: Tone; className?: string }) {
  return <span className={cn("inline-block size-2.5 shrink-0 rounded-full", TONE_DOT[tone], className)} aria-hidden />;
}

/** A coloured pill: dot + French label. */
export function StatusPill({ tone, label, className }: { tone: Tone; label: string; className?: string }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-xs font-medium whitespace-nowrap",
        TONE_PILL[tone],
        className,
      )}
    >
      <StatusDot tone={tone} className="size-2" />
      <span className="truncate">{label}</span>
    </span>
  );
}

/**
 * A signal: what a badge or a line of text means, mapped to its colour here and nowhere else. A bug's severity is
 * its own signal (ADR-042): S1 solid red, S2 red outline, S3 neutral outline.
 */
export type Signal = "attention" | Severity | "ok" | "replay" | "neutral";

const SIGNAL_BADGE: Record<Signal, string> = {
  attention: "border-warn-dot/50 bg-warn-subtle text-warn",
  S1: "border-bad-solid bg-bad-solid text-white",
  S2: "border-bad-dot/50 bg-background text-bad",
  S3: "border-border bg-background text-muted-foreground",
  ok: "border-ok-line bg-ok-subtle text-ok",
  replay: "border-replay-line bg-replay-subtle text-replay",
  neutral: "border-border bg-background text-foreground",
};

/** SVG fill of a chart mark (sparkline bars, quadrant dots): neutral unless it carries a signal. */
export const SIGNAL_FILL: Record<"neutral" | "muted" | "attention", string> = {
  neutral: "fill-foreground/55",
  muted: "fill-foreground/20",
  attention: "fill-warn-dot",
};

/** Text colour of a signal, for a line that explains a badge (« 23 retours ces 14 derniers jours… »). */
export const SIGNAL_TEXT: Record<Signal, string> = {
  attention: "text-warn",
  S1: "text-bad",
  S2: "text-bad",
  S3: "text-muted-foreground",
  ok: "text-ok",
  replay: "text-replay",
  neutral: "text-foreground",
};

/** A small labelled badge in its signal's colour. The label is the meaning; the colour only repeats it. */
export function SignalBadge({
  signal,
  children,
  title,
  className,
}: {
  signal: Signal;
  children: ReactNode;
  title?: string;
  className?: string;
}) {
  return (
    <span
      title={title}
      className={cn(
        "inline-flex h-5 shrink-0 items-center gap-1 rounded-full border px-2 text-xs font-medium whitespace-nowrap",
        SIGNAL_BADGE[signal],
        className,
      )}
    >
      {children}
    </span>
  );
}
