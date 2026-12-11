"use client";

import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";
import { ActionHint } from "../action-hint";
import type { AnswerScore, Verdict } from "../api";
import { BENCH } from "../dictionary";
import { useTarget } from "../target";

const W = BENCH.workbench.verdict;

const MARK: Record<Verdict, { sign: string; tone: string }> = {
  pass: { sign: "✓", tone: "text-ok ring-ok/40" },
  partial: { sign: "~", tone: "text-warn ring-warn/40" },
  fail: { sign: "✗", tone: "text-bad ring-bad/40" },
};

/**
 * Code's verdict on one answer (TC.19, ADR-074), beside the PO's grade and never merged into it: a chip, its checks on
 * hover (the failed ones first, as the API orders its reasons) with what code counted in the answer (the target's
 * line). A turn that never got its chance (ADR-096) reads « not answered » with its cause; code expecting nothing
 * (a recorded conversation's message) reads « code — ». Neutral, as every number code computes.
 */
export function VerdictChip({ score, compact = false }: { score: AnswerScore | null | undefined; compact?: boolean }) {
  const { AnswerFacts } = useTarget();
  if (!score) return null;
  if (score.verdict === null && score.not_answered) {
    const cause = BENCH.common.notAnsweredKind[score.not_answered];
    return (
      <ActionHint hint={score.reasons.join("; ")}>
        <span
          role="img"
          aria-label={W.notAnsweredLabel(cause, score.reasons)}
          className="inline-flex shrink-0 items-center gap-0.5 rounded px-1 font-mono text-[10px] text-muted-foreground ring-1 ring-dot-off ring-inset"
        >
          {compact ? W.na : W.notAnswered(cause)}
        </span>
      </ActionHint>
    );
  }
  if (score.verdict === null) {
    return (
      <ActionHint hint={score.unchecked ? score.reasons.join("; ") : W.running}>
        <span className="shrink-0 font-mono text-[10px] text-muted-foreground">{score.unchecked ? W.unchecked : W.pending}</span>
      </ActionHint>
    );
  }
  const mark = MARK[score.verdict];
  const label = BENCH.common.verdict[score.verdict];
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span
          role="img"
          aria-label={W.label(label, score.reasons)}
          className={cn("inline-flex shrink-0 items-center gap-0.5 rounded px-1 font-mono text-[10px] ring-1 ring-inset", mark.tone)}
        >
          {compact ? null : <span className="text-muted-foreground">{W.code}</span>}
          {mark.sign}
        </span>
      </TooltipTrigger>
      <TooltipContent side="bottom" className="max-w-80 space-y-0.5 text-left">
        <p className="font-medium">{W.head(label)}</p>
        <AnswerFacts score={score} />
        <ul className="space-y-0.5">
          {score.checks.map((c, i) => (
            <li key={`${c.name}-${i}`} className="flex gap-1">
              <span aria-hidden>{c.ok === null ? "?" : c.ok ? "✓" : "✗"}</span>
              <span>{c.detail}</span>
            </li>
          ))}
        </ul>
      </TooltipContent>
    </Tooltip>
  );
}
