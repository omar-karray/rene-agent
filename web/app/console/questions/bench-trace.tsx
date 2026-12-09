"use client";

import { ChevronRight } from "lucide-react";
import { useState, type ReactNode } from "react";
import {
  REFUSAL_HINTS,
  REFUSAL_LABELS,
  argsText,
  attemptsLine,
  codeStepped,
  intentText,
  outcomeText,
  traceSummary,
  type CallOutcome,
  type RefusalCheck,
  type Trace,
  type TraceCall,
} from "@/lib/bench-trace";
import { cn } from "@/lib/utils";
import type { AnswerScore, BenchAnswer } from "./bench-api";

/*
 * An answer's trace in the workbench (TC.34a): under each chat's latest answer of a question, folded to one line by
 * default (« 3 calls · 1 refused by code · attempt 1 refused (invented figure), the retry passed »), unfolded in one
 * click. Unfolded, what René did and what code refused on the way, as the API read it from the answer's chips and its
 * run (`AnswerView.trace`): the steered round, each tool call in order with its arguments and what came of it (ran
 * with its rows, empty, failed with the tool's error, refused by code with the message the model got; a prefetch is
 * code's), each answer attempt code's check refused with its checks and reasons, the links code dropped or reworded,
 * the fallback; beside it, the score's own checks. The reasons stay in French, as the model read them. Plain and
 * dense, English (ADR-025); neutral, failures and refusals in the signal red.
 */

const OUTCOME_TONE: Record<CallOutcome, string> = {
  ran: "text-foreground",
  empty: "text-muted-foreground",
  failed: "text-bad",
  refused: "text-bad",
};
const HEAD = "text-[10px] tracking-wide text-muted-foreground uppercase";

export function AnswerTrace({
  answer,
  score,
  defaultOpen = false,
  className = "pl-16",
}: {
  answer: BenchAnswer;
  score: AnswerScore | undefined;
  /** Unfolded from the start (Results' side panel, TC.34 part 8, where the trace is what the PO came for). */
  defaultOpen?: boolean;
  className?: string;
}) {
  const [open, setOpen] = useState(defaultOpen);
  const trace = answer.trace;
  if (!trace) return null;
  const id = `bench-trace-${answer.id}`;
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
        <span className="shrink-0 font-medium">trace</span>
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
          <ScoreChecks score={score} />
        </div>
      )}
    </div>
  );
}

function Calls({ trace }: { trace: Trace }) {
  const refused = trace.calls.some((c) => c.outcome === "refused");
  const ran = trace.calls.some((c) => c.outcome !== "refused");
  return (
    <section aria-label="Tool calls" className="space-y-0.5">
      <p className={HEAD}>
        Tool calls{trace.rounds !== null && <span className="normal-case"> · {trace.rounds} rounds</span>}
      </p>
      {trace.intent && (
        <p>
          Intent read first: <code className="font-mono">{intentText(trace.intent)}</code>
          {trace.intent.seconds !== null && (
            <span className="font-mono text-muted-foreground tabular-nums"> · {trace.intent.seconds.toFixed(1)} s</span>
          )}
        </p>
      )}
      {trace.steered && (
        <p>
          Round 1 offered <code className="font-mono">{trace.steered}</code> alone: code read the message as a what-if.
        </p>
      )}
      {trace.calls.length === 0 && trace.unlisted_refused === 0 ? (
        <p className="text-muted-foreground">No tool call: answered from what the turn already held.</p>
      ) : (
        <ol className="space-y-0.5">
          {trace.calls.map((call, i) => (
            <CallLine key={i} index={i + 1} call={call} />
          ))}
        </ol>
      )}
      {trace.unlisted_refused > 0 && (
        <p className="text-bad">
          {trace.unlisted_refused} more refused by code, not named: a run before refused calls were kept (ADR-100).
        </p>
      )}
      {refused && ran && <p className="text-muted-foreground">Calls refused by code come after those that ran: the run does not record where they fell.</p>}
    </section>
  );
}

function CallLine({ index, call }: { index: number; call: TraceCall }) {
  const args = argsText(call.args);
  return (
    <li className="min-w-0">
      <p className="flex min-w-0 flex-wrap items-baseline gap-x-1.5">
        <span className="w-4 shrink-0 text-right font-mono text-muted-foreground">{index}</span>
        <code className="font-mono font-medium">{call.name}</code>
        {args && <code className="min-w-0 font-mono break-all text-muted-foreground">({args})</code>}
        <span className={OUTCOME_TONE[call.outcome]}>→ {outcomeText(call)}</span>
        {call.ms !== null && <span className="font-mono text-muted-foreground tabular-nums">{call.ms} ms</span>}
        {call.by_code && <span className="rounded px-1 text-[10px] text-muted-foreground ring-1 ring-border ring-inset">prefetch · by code</span>}
      </p>
      {call.detail && (
        <Reason label={call.outcome === "refused" ? "the model was told" : "the tool said"}>{call.detail}</Reason>
      )}
    </li>
  );
}

function Attempts({ trace }: { trace: Trace }) {
  return (
    <section aria-label="Answer attempts" className="space-y-0.5">
      <p className={HEAD}>Answer</p>
      {trace.attempts.map((a) => (
        <div key={a.attempt} className="min-w-0">
          <p>
            <span className="text-bad">Attempt {a.attempt} refused</span> by code&apos;s check:{" "}
            {a.checks.map((c, i) => (
              <span key={c}>
                {i > 0 && ", "}
                <CheckLabel check={c} />
              </span>
            ))}
          </p>
          <Reason label="the reasons">{a.reason}</Reason>
        </div>
      ))}
      <p className={cn(trace.fallback && "text-bad")}>{capitalize(attemptsLine(trace))}.</p>
      {trace.clarified && <p>Code asked the PO back.</p>}
      {trace.dropped_links.length > 0 && (
        <p>
          Links dropped by code (objects the turn never read): <code className="font-mono">{trace.dropped_links.join(", ")}</code>
        </p>
      )}
      {trace.reworded.length > 0 && (
        <p>
          Section links reworded by code: <code className="font-mono">{trace.reworded.join(", ")}</code>
        </p>
      )}
    </section>
  );
}

function CheckLabel({ check }: { check: RefusalCheck }) {
  return (
    <abbr title={REFUSAL_HINTS[check]} className="no-underline">
      {REFUSAL_LABELS[check]}
    </abbr>
  );
}

/** A message as code or a tool wrote it, in French: kept whole, wrapped, folded under its call or attempt. */
function Reason({ label, children }: { label: string; children: ReactNode }) {
  return (
    <p className="ml-5 border-l pl-2 whitespace-pre-wrap text-muted-foreground">
      <span className="sr-only">{label}: </span>
      <span lang="fr">{children}</span>
    </p>
  );
}

function ScoreChecks({ score }: { score: AnswerScore | undefined }) {
  return (
    <section aria-label="The score's checks" className="min-w-0 space-y-0.5">
      <p className={HEAD}>Score&apos;s checks</p>
      {!score ? (
        <p className="text-muted-foreground">Not scored yet: score the session to see them.</p>
      ) : score.checks.length === 0 ? (
        <p className="text-muted-foreground">{score.reasons.join("; ") || "Nothing for code to check."}</p>
      ) : (
        <ul className="space-y-0.5">
          {score.checks.map((c, i) => (
            <li key={`${c.name}-${i}`} className="flex gap-1">
              <span aria-hidden className={cn("shrink-0", c.ok === false && "text-bad", c.ok === true && "text-ok")}>
                {c.ok === null ? "?" : c.ok ? "✓" : "✗"}
              </span>
              <span className="sr-only">{c.ok === null ? "not checked" : c.ok ? "ok" : "failed"}: </span>
              <span className="min-w-0">{c.detail}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

const capitalize = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);
