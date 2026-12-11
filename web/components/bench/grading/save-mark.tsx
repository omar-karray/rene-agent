"use client";

import { cn } from "@/lib/utils";
import type { SaveStatus } from "./autosave";
import { BENCH } from "../dictionary";
import { ActionHint } from "../action-hint";

const W = BENCH.grading;

/** Where a unit's save stands, in a word beside it: saving, saved, or not saved with « retry » (the text is kept). */
export function SaveMark({
  status,
  error,
  onRetry,
  className,
}: {
  status: SaveStatus;
  error: string | null;
  onRetry: () => void;
  className?: string;
}) {
  if (status === "idle") return null;
  if (status === "failed") {
    return (
      <ActionHint hint={W.failedTitle(error ?? "")}>
        <span role="alert" className={cn("flex shrink-0 items-center gap-1 text-[11px] text-bad", className)}>
          {W.failed}
          <button
            type="button"
            className="underline underline-offset-2 outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring/50"
            onClick={(e) => {
              e.stopPropagation();
              onRetry();
            }}
          >
            {W.retry}
          </button>
        </span>
      </ActionHint>
    );
  }
  return (
    <span aria-live="polite" className={cn("shrink-0 text-[11px] text-muted-foreground", className)}>
      {status === "saving" ? W.saving : W.saved}
    </span>
  );
}
