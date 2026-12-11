"use client";

/**
 * René's part of a turn's trace (TC.34a, ADR-120), drawn beside the bench's chat: the intent read first, the steered
 * round, each tool call in order with its arguments and what came of it (ran with its rows, empty, failed with the
 * tool's error, refused by code with the message the model got; a prefetch is code's), each answer attempt code's
 * check refused with its checks and reasons, the links code dropped or reworded, the fallback. The bench's own panel
 * shows the rest (code's checks of the answer, the model calls, why a turn ended). Plain and dense; failures and
 * refusals in the signal red; the reasons in French, as the model read them.
 */
import type { ReactNode } from "react";
import type { Answer, AnswerScore, Followed } from "@/components/bench/api";
import { cn } from "@/lib/utils";
import {
  argsText,
  asFacts,
  asTrace,
  attemptsLine,
  factsLine,
  intentText,
  outcomeText,
  traceSummary,
  type CallOutcome,
  type RefusalCheck,
  type Trace,
  type TraceCall,
} from "./trace-model";
import { TRACE } from "./trace-words";

const OUTCOME_TONE: Record<CallOutcome, string> = {
  ran: "text-foreground",
  empty: "text-muted-foreground",
  failed: "text-bad",
  refused: "text-bad",
};
const HEAD = "text-[10px] tracking-wide text-muted-foreground uppercase";

export function ReneTrace({ followed }: { followed: Followed }) {
  const trace = asTrace(followed.trace);
  if (!trace) return <p className="text-xs text-muted-foreground">{TRACE.noTrace}</p>;
  return (
    <div className="space-y-2 text-[11px]">
      <p className="text-muted-foreground">{traceSummary(trace)}</p>
      <Calls trace={trace} />
      <Attempts trace={trace} />
    </div>
  );
}

/** What code counted in the answer, in a line (nothing when it counted nothing). */
export function ReneAnswerFacts({ score }: { answer?: Answer | null; score: AnswerScore | null }) {
  const facts = asFacts(score?.facts);
  const line = facts ? factsLine(facts) : "";
  if (!line) return null;
  return <p className="text-[11px] text-muted-foreground tabular-nums">{line}</p>;
}

export function Calls({ trace }: { trace: Trace }) {
  const refused = trace.calls.some((c) => c.outcome === "refused");
  const ran = trace.calls.some((c) => c.outcome !== "refused");
  const steered = trace.steered ? TRACE.steered(trace.steered) : null;
  return (
    <section aria-label={TRACE.head.calls} className="space-y-0.5">
      <p className={HEAD}>
        {TRACE.head.calls}
        {trace.rounds !== null && <span className="normal-case">{TRACE.rounds(trace.rounds)}</span>}
      </p>
      {trace.intent && (
        <p>
          {TRACE.intent} <code className="font-mono">{intentText(trace.intent)}</code>
          {trace.intent.seconds !== null && (
            <span className="font-mono text-muted-foreground tabular-nums">{TRACE.seconds(trace.intent.seconds)}</span>
          )}
        </p>
      )}
      {steered && (
        <p>
          {steered.before}
          <code className="font-mono">{steered.tool}</code>
          {steered.after}
        </p>
      )}
      {trace.calls.length === 0 && trace.unlisted_refused === 0 ? (
        <p className="text-muted-foreground">{TRACE.noCall}</p>
      ) : (
        <ol className="space-y-0.5">
          {trace.calls.map((call, i) => (
            <CallLine key={i} index={i + 1} call={call} />
          ))}
        </ol>
      )}
      {trace.unlisted_refused > 0 && <p className="text-bad">{TRACE.unlisted(trace.unlisted_refused)}</p>}
      {refused && ran && <p className="text-muted-foreground">{TRACE.refusedAfter}</p>}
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
        {call.ms !== null && <span className="font-mono text-muted-foreground tabular-nums">{TRACE.ms(call.ms)}</span>}
        {call.by_code && (
          <span className="rounded px-1 text-[10px] text-muted-foreground ring-1 ring-border ring-inset">{TRACE.prefetch}</span>
        )}
      </p>
      {call.detail && <Reason label={call.outcome === "refused" ? TRACE.toldModel : TRACE.toolSaid}>{call.detail}</Reason>}
    </li>
  );
}

export function Attempts({ trace }: { trace: Trace }) {
  return (
    <section aria-label={TRACE.head.answer} className="space-y-0.5">
      <p className={HEAD}>{TRACE.head.answer}</p>
      {trace.attempts.map((a) => (
        <div key={a.attempt} className="min-w-0">
          <p>
            <span className="text-bad">{TRACE.attemptRefused(a.attempt)}</span>
            {TRACE.byCheck}
            {a.checks.map((c, i) => (
              <span key={c}>
                {i > 0 && ", "}
                <CheckLabel check={c} />
              </span>
            ))}
          </p>
          <Reason label={TRACE.reasons}>{a.reason}</Reason>
        </div>
      ))}
      <p className={cn(trace.fallback && "text-bad")}>{capitalize(attemptsLine(trace))}.</p>
      {trace.clarified && <p>{TRACE.clarified}</p>}
      {trace.dropped_links.length > 0 && (
        <p>
          {TRACE.dropped}
          <code className="font-mono">{trace.dropped_links.join(", ")}</code>
        </p>
      )}
      {trace.reworded.length > 0 && (
        <p>
          {TRACE.reworded}
          <code className="font-mono">{trace.reworded.join(", ")}</code>
        </p>
      )}
    </section>
  );
}

function CheckLabel({ check }: { check: RefusalCheck }) {
  return (
    <abbr title={TRACE.checkHint[check]} className="no-underline">
      {TRACE.check[check] ?? check}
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

const capitalize = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);
