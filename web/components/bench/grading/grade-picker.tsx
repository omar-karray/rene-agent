"use client";

import { cn } from "@/lib/utils";
import type { Grade } from "../api";
import { BENCH } from "../dictionary";

const W = BENCH.grading;

/** The PO's five grades as emoji buttons (where the old verdict buttons sat), each one's word on hover; the scale is the
 * API's. The pressed one is the grade; clicking it again clears it. */
export function GradePicker({
  scale,
  value,
  disabled,
  title,
  onGrade,
}: {
  scale: readonly Grade[];
  value: number | null;
  disabled: boolean;
  /** Why it is off (read-only, not answered); else the keys' hint. */
  title?: string;
  onGrade: (grade: number) => void;
}) {
  return (
    <div className="flex shrink-0 gap-0.5" role="group" aria-label={W.group} title={title ?? W.keysHint}>
      {scale.map((g) => {
        const current = value === g.value;
        return (
          <button
            key={g.value}
            type="button"
            aria-pressed={current}
            aria-label={W.gradeButton(g.value, g.label, current)}
            title={W.gradeButton(g.value, g.label, current)}
            disabled={disabled}
            onClick={(e) => {
              e.stopPropagation();
              onGrade(g.value);
            }}
            className={cn(
              "rounded px-1 py-0.5 text-[13px] leading-none ring-1 ring-border ring-inset transition-[opacity,background-color] outline-none hover:bg-muted focus-visible:ring-2 focus-visible:ring-ring/50 disabled:cursor-not-allowed disabled:opacity-40",
              current ? "bg-muted ring-foreground/40" : "opacity-55 grayscale-[60%] hover:opacity-100 hover:grayscale-0",
            )}
          >
            <span aria-hidden>{g.emoji}</span>
          </button>
        );
      })}
    </div>
  );
}
