import type { Tone } from "@/lib/health";
import { cn } from "@/lib/utils";

/** Tone → colours, the only place the product maps a status to a colour. */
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
