import type { ReactNode } from "react";
import type { Tone } from "@/lib/health";
import type { Severity } from "@/lib/product";
import { cn } from "@/lib/utils";

/*
 * The only place the product maps a meaning to a colour. Colour is for signal only, and always comes with text:
 * amber = attention (a spike, single-account pressure, a flagged message), red = bugs (S1 solid, S2 outline,
 * S3 neutral), emerald = ok or approved, violet = replay. Everything else stays neutral.
 */

/** Tone → colours, for statuses (health, model badge, run outcomes). */
export const TONE_DOT: Record<Tone, string> = {
  ok: "bg-emerald-500",
  warn: "bg-amber-500",
  bad: "bg-red-500",
  off: "bg-zinc-300",
  replay: "bg-violet-500",
  pending: "bg-zinc-300 animate-pulse",
};

export const TONE_PILL: Record<Tone, string> = {
  ok: "border-emerald-200 bg-emerald-50 text-emerald-800",
  warn: "border-amber-200 bg-amber-50 text-amber-800",
  bad: "border-red-200 bg-red-50 text-red-800",
  off: "border-zinc-200 bg-zinc-50 text-zinc-600",
  replay: "border-violet-200 bg-violet-50 text-violet-800",
  pending: "border-zinc-200 bg-zinc-50 text-zinc-500",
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
  attention: "border-amber-300 bg-amber-50 text-amber-800",
  S1: "border-red-600 bg-red-600 text-white",
  S2: "border-red-300 bg-background text-red-700",
  S3: "border-border bg-background text-muted-foreground",
  ok: "border-emerald-200 bg-emerald-50 text-emerald-800",
  replay: "border-violet-200 bg-violet-50 text-violet-800",
  neutral: "border-border bg-background text-foreground",
};

/** SVG fill of a chart mark (sparkline bars, quadrant dots): neutral unless it carries a signal. */
export const SIGNAL_FILL: Record<"neutral" | "muted" | "attention", string> = {
  neutral: "fill-zinc-500",
  muted: "fill-zinc-300",
  attention: "fill-amber-500",
};

/** Text colour of a signal, for a line that explains a badge (« 23 retours ces 14 derniers jours… »). */
export const SIGNAL_TEXT: Record<Signal, string> = {
  attention: "text-amber-800",
  S1: "text-red-700",
  S2: "text-red-700",
  S3: "text-muted-foreground",
  ok: "text-emerald-800",
  replay: "text-violet-800",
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
