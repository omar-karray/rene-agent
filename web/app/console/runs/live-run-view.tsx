"use client";

import { ArrowDown, Check, Circle, CircleDashed, LoaderCircle, X } from "lucide-react";
import { memo, useCallback, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { shortModel } from "@/lib/health";
import type { RunSummary, StepState, StepView, TraceEvent } from "@/lib/run-trace";
import { cn } from "@/lib/utils";
import { CallBySeq } from "./calls-panel";
import { layoutOf } from "./graph-layouts";
import { LiveGraph } from "./live-graph-view";
import { callTotals, isCall, liveState, nodeStarts, pace, runModel, type CallEvent, type Starts } from "./live-run";
import { activity, clock, countsText, grouped, itemVerb, left } from "./run-format";
import { ObjectKey } from "@/components/object-key";
import { formatKey } from "@/lib/keys";

/*
 * René at work (TC.10): the run the runner follows, the way a terminal shows a long job. A header line (who, which
 * model, what he is doing, and the counters), the run's graph live (TC.12, `live-graph-view.tsx`; a graph without a
 * hand layout keeps one row per step with its progress or its duration), then the live log, one line per step and
 * per model call; a step of the graph filters the log to its lines, a call line opens that call's prompt and answer
 * from the call log. Everything is counted here from the trace's events, which hold names and numbers only
 * (api/app/runtime/trace.py).
 */

const STATE_ICONS: Record<StepState, typeof Check> = {
  waiting: Circle,
  running: LoaderCircle,
  done: Check,
  failed: X,
  skipped: CircleDashed,
};
const STATE_WORDS: Record<StepState, string> = {
  waiting: "waiting",
  running: "running",
  done: "done",
  failed: "failed",
  skipped: "not reached",
};

// ── header ──────────────────────────────────────────────────────────────────────────────────────────

function Counter({ value, label, tone }: { value: string; label: string; tone?: "bad" | "warn" }) {
  return (
    <span className={cn("whitespace-nowrap", tone === "bad" && "text-bad", tone === "warn" && "text-warn")}>
      <span className="text-foreground">{value}</span> {label}
    </span>
  );
}

function ReneLine({ events, summary, elapsed }: { events: readonly TraceEvent[]; summary: RunSummary; elapsed: number }) {
  const model = runModel(events);
  const totals = callTotals(events);
  const running = summary.end === null;
  return (
    <div className="space-y-1 font-mono text-xs tabular-nums">
      <p className="flex flex-wrap items-center gap-x-2">
        <span
          aria-hidden
          className={cn("inline-block size-1.5 rounded-full", running ? "animate-pulse bg-foreground" : "bg-muted-foreground/50")}
        />
        <span className="font-semibold">René</span>
        {model && (
          <>
            <span className="text-muted-foreground">·</span>
            <span className="text-ai" title={model}>
              {shortModel(model)}
            </span>
          </>
        )}
        <span className="text-muted-foreground">·</span>
        <span className={cn(summary.end?.type === "error" && "text-bad")}>{activity(summary.graph, summary.end?.type ?? null)}</span>
      </p>
      <p className="flex flex-wrap gap-x-4 gap-y-0.5 pl-3.5 text-muted-foreground">
        <Counter value={clock(elapsed)} label="elapsed" />
        {totals.calls > 0 && (
          <>
            <Counter value={grouped(totals.calls)} label={totals.calls === 1 ? "call" : "calls"} />
            <span className="whitespace-nowrap" title={totals.unreported > 0 ? `${totals.unreported} calls reported no usage` : undefined}>
              <span className="text-foreground">{grouped(totals.inputTokens)}</span> in ·{" "}
              <span className="text-foreground">{grouped(totals.outputTokens)}</span> out tokens
            </span>
            {totals.meanSeconds !== null && <Counter value={`${totals.meanSeconds.toFixed(1)} s`} label="per call" />}
            <Counter value={grouped(totals.retries)} label={totals.retries === 1 ? "retry" : "retries"} tone={totals.retries > 0 ? "warn" : undefined} />
            <Counter value={grouped(totals.failed)} label={totals.failed === 1 ? "error" : "errors"} tone={totals.failed > 0 ? "bad" : undefined} />
          </>
        )}
      </p>
    </div>
  );
}

// ── steps ───────────────────────────────────────────────────────────────────────────────────────────

function StepDetail({ step, state, starts, now }: { step: StepView; state: StepState; starts: Starts; now: number }) {
  const { items } = step;
  if (items && items.total > 0 && state === "running") {
    const speed = pace(items, starts.get(step.id)?.first, now);
    return (
      <span className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1">
        <Progress value={(100 * items.done) / items.total} className="w-32" aria-label={`${items.done} of ${items.total}`} />
        <span className="text-foreground">
          {itemVerb(step.id)} {grouped(items.done)} / {grouped(items.total)}
        </span>
        {speed && (
          <span>
            {speed.perMinute.toFixed(1)} / min · {left(speed.secondsLeft)}
          </span>
        )}
      </span>
    );
  }
  if (state === "running") {
    const since = starts.get(step.id)?.last;
    return <span>{since === undefined ? "" : `${Math.max(0, now - since).toFixed(0)} s`}</span>;
  }
  if (state === "done" || state === "failed") {
    const what = items ? `${itemVerb(step.id)} ${grouped(items.done)} / ${grouped(items.total)} · ` : "";
    return <span>{`${what}${step.seconds.toFixed(1)} s`}</span>;
  }
  return <span>{STATE_WORDS[state]}</span>;
}

function Steps({ events, summary, now }: { events: readonly TraceEvent[]; summary: RunSummary; now: number }) {
  const starts = nodeStarts(events);
  return (
    <ol className="grid grid-cols-[auto_minmax(8rem,max-content)_1fr_auto] items-center gap-x-3 gap-y-1 font-mono text-xs tabular-nums">
      {summary.steps.map((step) => {
        const state = liveState(step, summary);
        const Icon = STATE_ICONS[state];
        const quiet = state === "waiting" || state === "skipped";
        return (
          <li key={step.id} className="contents" title={STATE_WORDS[state]}>
            <Icon
              aria-label={STATE_WORDS[state]}
              className={cn(
                "size-3.5",
                state === "running" && "animate-spin",
                state === "done" && "text-ok",
                state === "failed" && "text-bad",
                quiet && "text-muted-foreground/60",
              )}
            />
            <span className={cn(quiet && "text-muted-foreground")}>{step.id}</span>
            <span className="min-w-0 text-muted-foreground">
              <StepDetail step={step} state={state} starts={starts} now={now} />
            </span>
            <span className="text-right text-muted-foreground">{step.calls > 0 ? `${grouped(step.calls)} calls` : ""}</span>
          </li>
        );
      })}
    </ol>
  );
}

// ── log ─────────────────────────────────────────────────────────────────────────────────────────────

/** « #83  read_feedback  gemma-4-26b  2.4 s  2 901→91 tok », padded into columns: the font is monospace. */
function callText(call: CallEvent): string {
  const tokens =
    typeof call.input_tokens === "number" && typeof call.output_tokens === "number"
      ? `${grouped(call.input_tokens)}→${grouped(call.output_tokens)} tok`
      : "";
  return [
    (call.seq === undefined ? "#?" : `#${call.seq}`).padEnd(6),
    call.node.padEnd(16),
    (call.model ? shortModel(call.model) : "").padEnd(22),
    `${call.seconds.toFixed(1)} s`.padStart(7),
    tokens.padStart(17),
  ].join(" ");
}

function CallStatus({ call }: { call: CallEvent }) {
  if (!call.ok) return <span className="text-bad">failed</span>;
  if (call.retry) return <span className="text-warn">ok · retry</span>;
  return <span className="text-muted-foreground">ok</span>;
}

function LogLine({ event, open, onOpen }: { event: TraceEvent; open: boolean; onOpen: (seq: number) => void }) {
  const at = <span className="mr-3 text-muted-foreground/70 select-none">{clock(event.at).padStart(5)}</span>;
  switch (event.type) {
    case "run":
      return (
        <div className="text-muted-foreground">
          {at}
          {formatKey("run", event.run_id)} {event.graph}
          {event.model ? ` · ${event.model}` : ""}
        </div>
      );
    case "node_start":
      return (
        <div className="text-muted-foreground">
          {at}▸ {event.node}
        </div>
      );
    case "node_end":
      return (
        <div className={cn(event.error ? "text-bad" : "text-foreground")}>
          {at}
          {event.error ? "✗" : "✓"} {event.node} <span className="text-muted-foreground">{event.seconds.toFixed(1)} s</span>
          {event.error ? ` ${event.error}` : <span className="text-muted-foreground">{countsText(event.counts) && `  ${countsText(event.counts)}`}</span>}
        </div>
      );
    case "llm_call": {
      const seq = event.seq;
      const body = (
        <>
          {at}
          <span className={cn(!event.ok && "text-bad")}>{callText(event)}</span> <CallStatus call={event} />
        </>
      );
      if (seq === undefined) return <div>{body}</div>;
      return (
        <button
          type="button"
          onClick={() => onOpen(seq)}
          aria-pressed={open}
          title="Open this call as sent and as answered"
          className={cn("block w-full text-left whitespace-pre hover:bg-muted", open && "bg-muted")}
        >
          {body}
        </button>
      );
    }
    case "done":
      return <div className="font-medium">{at}done</div>;
    case "error":
      return (
        <div className="text-bad">
          {at}error {event.detail}
        </div>
      );
  }
}

/** Newest at the bottom; follows the end unless the reader scrolled up, then offers to follow again. Memoised: the
 * header's clock ticks every second, the log only changes when an event arrives. */
const LiveLog = memo(function LiveLog({
  events,
  step,
  opened,
  onOpen,
}: {
  events: readonly TraceEvent[];
  /** Only this step's lines (its starts, ends and model calls); null: every line. */
  step: string | null;
  opened: number | null;
  onOpen: (seq: number) => void;
}) {
  const box = useRef<HTMLDivElement>(null);
  const [following, setFollowing] = useState(true);
  const lines = useMemo(
    () => events.map((event, index) => ({ event, index })).filter(({ event }) => step === null || ("node" in event && event.node === step)),
    [events, step],
  );
  useLayoutEffect(() => {
    if (following && box.current) box.current.scrollTop = box.current.scrollHeight;
  }, [lines, following]);
  const onScroll = () => {
    const el = box.current;
    if (el) setFollowing(el.scrollHeight - el.scrollTop - el.clientHeight < 24);
  };
  return (
    <div className="relative">
      <div
        ref={box}
        onScroll={onScroll}
        role="log"
        aria-label={step === null ? "Run log" : `Run log, ${step} only`}
        className="scroll-thin h-72 overflow-auto rounded-md border bg-background px-3 py-2 font-mono text-[11px] leading-5 whitespace-pre tabular-nums"
      >
        {lines.map(({ event, index }) => (
          <LogLine key={index} event={event} open={isCall(event) && event.seq === opened} onOpen={onOpen} />
        ))}
      </div>
      {!following && (
        <Button size="sm" variant="secondary" className="absolute right-3 bottom-2 h-6 px-2 text-xs" onClick={() => setFollowing(true)}>
          <ArrowDown aria-hidden /> follow
        </Button>
      )}
    </div>
  );
});

/** Above the log, when the graph is drawn: which lines it shows, and the way back to all of them. */
function LogFilter({ step, count, onClear }: { step: string | null; count: number; onClear: () => void }) {
  return (
    <p className="flex flex-wrap items-center gap-x-2 font-mono text-[11px] text-muted-foreground">
      <span>log</span>
      <span>·</span>
      {step === null ? (
        <>
          <span className="text-foreground">all lines</span>
          <span className="font-sans">· click a step of the graph to see its lines only</span>
        </>
      ) : (
        <>
          <span className="text-foreground">{step}</span>
          <span>
            {grouped(count)} {count === 1 ? "line" : "lines"}
          </span>
          <Button size="sm" variant="ghost" className="h-5 px-1.5 font-mono text-[11px]" onClick={onClear}>
            all
          </Button>
        </>
      )}
    </p>
  );
}

// ── the view ────────────────────────────────────────────────────────────────────────────────────────

export function LiveRun({
  runId,
  events,
  summary,
  elapsed,
}: {
  runId: number;
  events: readonly TraceEvent[];
  summary: RunSummary;
  elapsed: number;
}) {
  const [opened, setOpened] = useState<{ runId: number; seq: number } | null>(null);
  const seq = opened?.runId === runId ? opened.seq : null; // a new run starts with no call open
  const onOpen = useCallback((s: number) => setOpened((o) => (o?.runId === runId && o.seq === s ? null : { runId, seq: s })), [runId]);
  // The step the log is filtered to, kept with its run like the call opened; the same step again clears it.
  const [filtered, setFiltered] = useState<{ runId: number; node: string } | null>(null);
  const step = filtered?.runId === runId ? filtered.node : null;
  const onSelect = useCallback(
    (node: string) => setFiltered((f) => (f?.runId === runId && f.node === node ? null : { runId, node })),
    [runId],
  );
  const layout = layoutOf(summary.graph);
  const stepLines = step === null ? 0 : events.filter((e) => "node" in e && e.node === step).length;
  return (
    <div className="space-y-3">
      <ReneLine events={events} summary={summary} elapsed={elapsed} />
      {layout ? (
        <>
          <LiveGraph layout={layout} events={events} now={elapsed} selected={step} onSelect={onSelect} />
          <LogFilter step={step} count={stepLines} onClear={() => setFiltered(null)} />
        </>
      ) : (
        <Steps events={events} summary={summary} now={elapsed} />
      )}
      <LiveLog events={events} step={layout ? step : null} opened={seq} onOpen={onOpen} />
      {summary.end?.type === "error" && (
        <p role="alert" className="text-sm text-bad">
          Error: <span className="font-mono text-xs">{summary.end.detail}</span>
        </p>
      )}
      {seq !== null && (
        <section aria-label={`Call #${seq}`} className="space-y-2">
          <div className="flex items-center gap-2 text-xs">
            <span className="font-medium">
              Call <span className="font-mono">#{seq}</span> of <ObjectKey type="run" id={runId} />, as sent and as answered
            </span>
            <Button size="sm" variant="ghost" className="ml-auto h-6 px-2 text-xs" onClick={() => setOpened(null)}>
              Close
            </Button>
          </div>
          <CallBySeq key={`${runId}-${seq}`} runId={runId} seq={seq} />
        </section>
      )}
    </div>
  );
}
