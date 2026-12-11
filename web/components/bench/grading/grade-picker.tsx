"use client";

import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";
import type { Grade } from "../api";
import { BENCH } from "../dictionary";
import { GradeIcon } from "./grade-icon";

const W = BENCH.grading;

/** The PO's five grades as face buttons (`grade-icon.tsx`), each one's value and word in a tooltip; the scale is the
 * API's. The pressed one is the grade, in its tone; clicking it again clears it. Keys 1 to 5 grade the focused row
 * (`graded-row.tsx`). */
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
        const words = W.gradeButton(g.value, g.label, current);
        return (
          <Tooltip key={g.value}>
            <TooltipTrigger asChild>
              <button
                type="button"
                aria-pressed={current}
                aria-label={words}
                disabled={disabled}
                onClick={(e) => {
                  e.stopPropagation();
                  onGrade(g.value);
                }}
                className={cn(
                  "flex size-6 items-center justify-center rounded-md transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring/50 disabled:cursor-not-allowed disabled:opacity-40",
                  current ? "bg-muted ring-1 ring-foreground/20 ring-inset" : "text-muted-foreground hover:bg-muted hover:text-foreground",
                )}
              >
                <GradeIcon value={g.value} toned={current} className="size-4" />
              </button>
            </TooltipTrigger>
            <TooltipContent side="bottom">{words}</TooltipContent>
          </Tooltip>
        );
      })}
    </div>
  );
}
