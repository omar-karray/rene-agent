"use client";

import { useQuery } from "@tanstack/react-query";
import { ChevronRight } from "lucide-react";
import { useState } from "react";
import { benchApi, type AnswerScore } from "@/components/bench/api";
import { cn } from "@/lib/utils";
import { RESULTS } from "./results-words";
import { Attempts, Calls } from "./trace";
import { asTrace, codeStepped, traceSummary } from "./trace-model";

/*
 * An answer's trace (TC.34a; restored from the old workbench's `bench-trace.tsx`): under a question's latest answer in
 * the workbench, folded to one line by default (« 3 calls · 1 refused by code · attempt 1 refused (invented figure),
 * the retry passed »), unfolded in one click; unfolded from the start in Results' side panel. Unfolded, what René did
 * and what code refused on the way, as the API read it from the answer's chips and its run
 * (`GET /console/bench/answers/{id}/trace`): the intent read first, the steered round, each tool call in order with
 * its arguments and what came of it, each answer attempt code's check refused with its checks and reasons, the links
 * code dropped or reworded, the fallback; beside it, the score's own checks. The reasons stay in French, as the model
 * read them. Plain and dense, English (ADR-025); neutral, failures and refusals in the signal red.
 */

const HEAD = "text-[10px] tracking-wide text-muted-foreground uppercase";

export function ReneAnswerTrace({
  answerId,
  score,
  defaultOpen = false,
  className = "pl-16",
}: {
  answerId: number;
  /** Code's verdict on the answer; absent: the one the trace read carries. */
  score?: AnswerScore | null;
  /** Unfolded from the start (Results' side panel, where the trace is what the PO came for). */
  defaultOpen?: boolean;
  className?: string;
}) {
  const [open, setOpen] = useState(defaultOpen);
  const followed = useQuery({ queryKey: ["bench", "trace", answerId], queryFn: () => benchApi.trace(answerId) });
  const trace = asTrace(followed.data?.trace ?? null);
  if (followed.isPending) return <p className={cn("text-[11px] text-muted-foreground", className)}>{RESULTS.trace.loading}</p>;
  if (followed.error) return <p className={cn("text-[11px] text-muted-foreground", className)}>{RESULTS.trace.failed}</p>;
  if (!trace) return null;
  const id = `bench-trace-${answerId}`;
  const summary = traceSummary(trace);
  return (
    <div className={cn("min-w-0 text-[11px]", className)}>
      <button
        type="button"
        aria-expanded={open}
        aria-controls={id}
        onClick={(e) => {
          e.stopPropagation();
          setOpen(!open);
        }}
        className="flex w-full min-w-0 items-center gap-1 rounded text-left text-muted-foreground outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring/50"
      >
        <ChevronRight aria-hidden className={cn("size-3 shrink-0 transition-transform motion-reduce:transition-none", open && "rotate-90")} />
        <span className="shrink-0 font-medium">{RESULTS.trace.trace}</span>
        <span className={cn("min-w-0 truncate", codeStepped(trace) && "text-foreground")} title={summary}>
          {summary}
        </span>
      </button>
      {open && (
        <div
          id={id}
          onClick={(e) => e.stopPropagation()}
          className="mt-1 grid gap-x-4 gap-y-2 rounded-md border bg-muted/30 px-2 py-1.5 sm:grid-cols-[minmax(0,1.7fr)_minmax(0,1fr)]"
        >
          <div className="min-w-0 space-y-2">
            <Calls trace={trace} />
            <Attempts trace={trace} />
          </div>
          <ScoreChecks score={score === undefined ? (followed.data?.score ?? null) : score} />
        </div>
      )}
    </div>
  );
}

function ScoreChecks({ score }: { score: AnswerScore | null }) {
  const W = RESULTS.trace;
  return (
    <section aria-label={W.scoreChecks} className="min-w-0 space-y-0.5">
      <p className={HEAD}>{W.scoreChecks}</p>
      {!score ? (
        <p className="text-muted-foreground">{W.notScored}</p>
      ) : score.checks.length === 0 ? (
        <p className="text-muted-foreground">{score.reasons.join("; ") || W.nothing}</p>
      ) : (
        <ul className="space-y-0.5">
          {score.checks.map((c, i) => (
            <li key={`${c.name}-${i}`} className="flex gap-1">
              <span aria-hidden className={cn("shrink-0", c.ok === false && "text-bad", c.ok === true && "text-ok")}>
                {c.ok === null ? "?" : c.ok ? "✓" : "✗"}
              </span>
              <span className="sr-only">{c.ok === null ? W.notChecked : c.ok ? W.ok : W.failedCheck}: </span>
              <span className="min-w-0">{c.detail}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
