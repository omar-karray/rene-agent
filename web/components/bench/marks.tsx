"use client";

/**
 * The bench's small marks, shared by every page: code's verdict, a « not answered » kind, the PO's grade (emoji and
 * number, beside the verdict, never merged into it), a session's state and mode, and the grade picker. The scale
 * itself is the API's (`GET /console/bench/grades`): it is passed in, never redeclared here.
 */
import { cn } from "@/lib/utils";
import type { BenchMode, Grade, NotAnswered, SessionState, Verdict } from "./api";
import { BENCH } from "./dictionary";

const W = BENCH.common;

const VERDICT_CLASS: Record<Verdict, string> = {
  pass: "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300",
  partial: "bg-amber-500/15 text-amber-700 dark:text-amber-300",
  fail: "bg-red-500/15 text-red-700 dark:text-red-300",
};
const CHIP = "inline-flex items-center rounded px-1.5 py-0.5 text-[11px] font-medium leading-none";

/** Code's verdict; `unchecked`: code weighed nothing, the PO's grade judges; `notAnswered`: the turn never ran. */
export function VerdictMark({
  verdict,
  unchecked,
  notAnswered,
  className,
}: {
  verdict: Verdict | null | undefined;
  unchecked?: boolean;
  notAnswered?: NotAnswered | null;
  className?: string;
}) {
  if (verdict) return <span className={cn(CHIP, VERDICT_CLASS[verdict], className)}>{W.verdict[verdict]}</span>;
  if (notAnswered) {
    return (
      <span className={cn(CHIP, "bg-muted text-muted-foreground", className)} title={W.notAnsweredKind[notAnswered]}>
        {W.notAnswered}
      </span>
    );
  }
  if (unchecked) return <span className={cn(CHIP, "bg-muted text-muted-foreground", className)}>{W.unchecked}</span>;
  return null;
}

/** The PO's grade as its emoji and number (« 🙂 4 »), its word on hover; nothing when not graded. */
export function GradeMark({ grade, scale, className }: { grade: number | null | undefined; scale: Grade[]; className?: string }) {
  if (grade === null || grade === undefined) return null;
  const step = scale.find((g) => g.value === grade);
  return (
    <span className={cn(CHIP, "bg-violet-500/10 text-violet-700 dark:text-violet-300", className)} title={step ? W.gradeOf(grade, step.label) : undefined}>
      {step ? `${step.emoji} ${grade}` : grade}
    </span>
  );
}

/** The scale as five buttons; a click on the grade given clears it. */
export function GradePicker({
  value,
  scale,
  onChange,
  disabled,
}: {
  value: number | null | undefined;
  scale: Grade[];
  onChange: (grade: number | null) => void;
  disabled?: boolean;
}) {
  return (
    <div role="radiogroup" aria-label={W.grade} className="inline-flex gap-1">
      {scale.map((g) => (
        <button
          key={g.value}
          type="button"
          role="radio"
          aria-checked={value === g.value}
          title={W.gradeOf(g.value, g.label)}
          disabled={disabled}
          onClick={() => onChange(value === g.value ? null : g.value)}
          className={cn(
            "rounded-md border px-1.5 py-0.5 text-sm disabled:opacity-50",
            value === g.value ? "border-violet-500 bg-violet-500/10" : "border-transparent hover:border-border",
          )}
        >
          {g.emoji} <span className="text-xs tabular-nums">{g.value}</span>
        </button>
      ))}
    </div>
  );
}

const STATE_CLASS: Record<SessionState, string> = {
  running: "bg-sky-500/15 text-sky-700 dark:text-sky-300",
  done: "bg-muted text-muted-foreground",
  stopped: "bg-amber-500/15 text-amber-700 dark:text-amber-300",
};

export function StateMark({ state }: { state: SessionState }) {
  return <span className={cn(CHIP, STATE_CLASS[state])}>{W.state[state]}</span>;
}

export function ModeMark({ mode, recorded }: { mode: BenchMode; recorded?: boolean }) {
  return (
    <span className={cn(CHIP, "border bg-background text-muted-foreground")} title={recorded ? W.recordedHint : W.modeHint[mode]}>
      {recorded ? W.recorded : W.mode[mode]}
    </span>
  );
}
