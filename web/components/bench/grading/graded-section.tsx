"use client";

import { MessageSquareText } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { READ_ONLY_TITLE } from "@/lib/account";
import { cn } from "@/lib/utils";
import { useCanAct } from "@/app/console/_components/can-act";
import { BENCH } from "../dictionary";
import { ActionHint } from "../action-hint";
import { CommentModal } from "./comment-modal";
import { GradePicker } from "./grade-picker";
import { gradeOfKey } from "./grading";
import { SaveMark } from "./save-mark";
import { useGradeScale } from "./scale";
import { useGrading } from "./use-grading";

const W = BENCH.grading;

/**
 * One chat's answer as the question's side panel shows it, where the PO evaluates it (owner, 2026-12-11: the
 * evaluation lives in the panel, not in the question's cell): what comes first (`head`: the session, the answer's
 * status and cost, code's verdict, never merged into the grade, the relaunch), then the evaluation (the five faces,
 * where the save stands, the comment read, « Comment » opening the console's modal to write it: round 9, edits go in
 * modals), then what comes after (`children`: the answer's trace, folded). The section
 * takes the focus: keys 1 to 5 grade it. One unit through `useGrading`: every save sends grade and comment, one in
 * flight, the latest wins; « saving / saved / not saved · retry ». Off for a reviewer (ADR-107) and for a turn that
 * never got its chance (ADR-096), the title saying why.
 */
export function GradedSection({
  sessionId,
  answer,
  notAnswered,
  head,
  label,
  children,
  className,
}: {
  sessionId: number;
  answer: { id: number; grade?: number | null; comment?: string | null };
  /** The turn never got its chance: nothing to grade. */
  notAnswered: boolean;
  head: ReactNode;
  /** The section's name for screen readers (« Chat A's answer to q03 »). */
  label: string;
  children?: ReactNode;
  className?: string;
}) {
  const canAct = useCanAct();
  const scale = useGradeScale();
  const grading = useGrading(sessionId, answer);
  const { state } = grading;
  const off = !canAct || notAnswered;
  const why = !canAct ? READ_ONLY_TITLE : notAnswered ? W.notAnswered : undefined;
  const [commenting, setCommenting] = useState(false);
  const comment = state.draft.comment.trim();
  return (
    <section
      tabIndex={0}
      aria-label={label}
      onKeyDown={(e) => {
        const grade = gradeOfKey(e.key);
        const typing = e.target instanceof HTMLElement && (e.target.isContentEditable || ["INPUT", "TEXTAREA"].includes(e.target.tagName));
        if (grade === null || off || typing || e.metaKey || e.ctrlKey || e.altKey) return;
        e.preventDefault();
        grading.grade(grade);
      }}
      className={cn("space-y-2 rounded-lg border p-3 text-xs outline-none focus-visible:ring-2 focus-visible:ring-ring/50", className)}
    >
      {head}
      <div className="space-y-1.5" role="group" aria-label={W.evaluation}>
        <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
          <span className="text-[11px] tracking-wide text-muted-foreground uppercase">{W.evaluation}</span>
          <GradePicker scale={scale} value={state.draft.grade} disabled={off} title={why} onGrade={grading.grade} />
          <SaveMark status={state.status} error={state.error} onRetry={grading.commit} className="ml-auto" />
          <ActionHint hint={why ?? W.commentHint}>
            <Button size="xs" variant="ghost" disabled={off} onClick={() => setCommenting(true)}>
              <MessageSquareText aria-hidden /> {W.commentEdit}
            </Button>
          </ActionHint>
        </div>
        {comment && (
          <p lang="fr" className="text-xs break-words whitespace-pre-wrap">
            {comment}
          </p>
        )}
      </div>
      {commenting && (
        <CommentModal label={label} value={state.draft.comment} onSave={(c) => grading.put({ ...state.draft, comment: c })} onClose={() => setCommenting(false)} />
      )}
      {children}
    </section>
  );
}
