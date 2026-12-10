"use client";

import type { ReactNode } from "react";
import { READ_ONLY_TITLE } from "@/lib/account";
import { cn } from "@/lib/utils";
import { useCanAct } from "@/app/console/_components/can-act";
import { BENCH } from "../dictionary";
import { CommentField } from "./comment-field";
import { GradePicker } from "./grade-picker";
import { gradeOfKey } from "./grading";
import { SaveMark } from "./save-mark";
import { useGradeScale } from "./scale";
import { useGrading } from "./use-grading";

const W = BENCH.grading;

/**
 * One answer's row, where the PO grades it (the old verdict row, TC.15): what comes before (the chat's name, the
 * answer's status, code's verdict, never merged into the grade), the five grades, the comment, where the save stands,
 * and what comes after (the relaunch). The row takes the focus: keys 1 to 5 grade it. Grading is off for a reviewer
 * (ADR-107) and for a turn that never got its chance (ADR-096), the title saying why.
 */
export function GradedRow({
  sessionId,
  answer,
  notAnswered,
  lead,
  trail,
  label,
  className,
}: {
  sessionId: number;
  answer: { id: number; grade?: number | null; comment?: string | null };
  /** The turn never got its chance: nothing to grade. */
  notAnswered: boolean;
  lead: ReactNode;
  trail: ReactNode;
  /** The row's name for screen readers (« René A's answer to q03 »). */
  label: string;
  className?: string;
}) {
  const canAct = useCanAct();
  const scale = useGradeScale();
  const grading = useGrading(sessionId, answer);
  const { state } = grading;
  const off = !canAct || notAnswered;
  const why = !canAct ? READ_ONLY_TITLE : notAnswered ? W.notAnswered : undefined;
  return (
    <div
      tabIndex={0}
      role="group"
      aria-label={label}
      onKeyDown={(e) => {
        const grade = gradeOfKey(e.key);
        if (grade === null || off || e.metaKey || e.ctrlKey || e.altKey) return;
        e.preventDefault();
        grading.grade(grade);
      }}
      className={cn(
        "flex min-w-0 items-center gap-2 rounded text-[11px] outline-none focus-visible:ring-2 focus-visible:ring-ring/50",
        className,
      )}
    >
      {lead}
      <div className="flex min-w-0 flex-1 items-center gap-1.5">
        <GradePicker scale={scale} value={state.draft.grade} disabled={off} title={why} onGrade={grading.grade} />
        <CommentField
          value={state.draft.comment}
          readOnly={off}
          title={why ?? W.commentHint}
          placeholder={W.comment}
          label={W.commentLabel}
          onChange={(comment) => grading.edit({ ...state.draft, comment })}
          onCommit={grading.commit}
          onRevert={grading.revert}
        />
        <SaveMark status={state.status} error={state.error} onRetry={grading.commit} />
      </div>
      {trail}
    </div>
  );
}
