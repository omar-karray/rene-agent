"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronDown, Layers, X } from "lucide-react";
import { useT } from "@/components/locale";
import { ObjectKey } from "@/components/object-key";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Progress } from "@/components/ui/progress";
import { ApiError, api } from "@/lib/api";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatKey } from "@/lib/keys";
import { BATCH_DEFAULT, BATCH_MAX, type BatchItem, type BatchReport } from "@/lib/product";
import { batchProgress, batchRunning } from "@/lib/stories";
import { cn } from "@/lib/utils";
import { BacklogSentence } from "../_components/backlog-key";
import { ErrorNote } from "../_components/error-note";
import { PanelLink } from "../_components/feedback-sheet";
import { SignalBadge, type Signal } from "../_components/status";
import { Num } from "../_components/text";

/*
 * « Rédiger les N premières » (review §4 and §8.6, decision 12: N = 5; rev 2, design-2/stories/spec.md item 4): the
 * top N features of the plan drafted in the background (`POST /stories/batch`), each its own review. A header button
 * whose menu holds the settings; while the batch runs, a one-line strip over the list (« Lot RUN-430 · rédaction en
 * cours : 2 sur 5 », its bar) whose « Détail » opens the report per request (drafted, its story; skipped, why; failed).
 * The report is followed every 1.5 s while it runs (`GET /stories/batch/{run_id}`); on load, the latest batch (`GET
 * /stories/batch`), so a reloaded page finds a batch still running. Each draft, and the end, makes the list stale:
 * drafted items arrive in « Pour vous » as they come.
 */

const POLL_MS = 1500;

/** The latest batch's report; null while there has been none (404). */
async function latestBatch(): Promise<BatchReport | null> {
  try {
    return await api.latestBatch();
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
}

export type Batch = {
  report: BatchReport | undefined;
  running: boolean;
  /** The strip shows: a batch runs, or one this visit saw running has ended and the PO has not hidden it. */
  shown: boolean;
  lost: boolean;
  start: (n: number, includeSetAside: boolean) => void;
  starting: boolean;
  startError: Error | null;
  dismiss: () => void;
};

/** The batch the page follows: the one started here, else the latest. */
export function useBatch(): Batch {
  const queryClient = useQueryClient();
  const [started, setStarted] = useState<number | null>(null);
  const [dismissed, setDismissed] = useState<number | null>(null);
  const latest = useQuery({ queryKey: ["stories-batch", "latest"], queryFn: latestBatch, retry: false });
  const runId = started ?? latest.data?.run_id ?? null;
  const report = useQuery({
    queryKey: ["stories-batch", runId],
    queryFn: () => api.batch(runId as number),
    enabled: runId !== null,
    initialData: started === null && latest.data ? latest.data : undefined,
    refetchInterval: (query) => (batchRunning(query.state.data) ? POLL_MS : false),
  });
  const start = useMutation({
    mutationFn: ({ n, includeSetAside }: { n: number; includeSetAside: boolean }) =>
      api.startBatch({ n, include_set_aside: includeSetAside }),
    onSuccess: ({ run_id }) => setStarted(run_id),
  });

  // A new story appears with each draft; once the batch ends, the list and the plan are read again.
  const running = batchRunning(report.data);
  const drafted = report.data?.drafted ?? 0;
  const seen = useRef({ drafted, running });
  const [sawRunning, setSawRunning] = useState<number | null>(null);
  if (running && runId !== null && sawRunning !== runId) setSawRunning(runId);
  useEffect(() => {
    if (seen.current.drafted !== drafted || (seen.current.running && !running)) {
      void queryClient.invalidateQueries({ queryKey: ["stories"] });
      void queryClient.invalidateQueries({ queryKey: ["request"] });
    }
    seen.current = { drafted, running };
  }, [drafted, running, queryClient]);

  return {
    report: report.data,
    running,
    shown: report.data !== undefined && (running || ((started === runId || sawRunning === runId) && dismissed !== runId)),
    lost: report.isError,
    start: (n, includeSetAside) => start.mutate({ n, includeSetAside }),
    starting: start.isPending,
    startError: start.error,
    dismiss: () => setDismissed(runId),
  };
}

/** The header's « Rédiger les 5 premières »: its menu holds the number, « Reprendre aussi… » and the start. */
export function BatchButton({ batch }: { batch: Batch }) {
  const t = useT();
  const b = t.stories.batch;
  const [open, setOpen] = useState(false);
  const [n, setN] = useState(String(BATCH_DEFAULT));
  const [includeSetAside, setIncludeSetAside] = useState(false);
  const count = Number(n);
  const valid = Number.isInteger(count) && count >= 1 && count <= BATCH_MAX;
  const busy = batch.running || batch.starting;
  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button variant="outline" size="sm" aria-label={t.stories.header.batchMenu}>
          <Layers aria-hidden />
          {b.start(valid ? count : BATCH_DEFAULT)}
          <ChevronDown aria-hidden className="opacity-60" />
        </Button>
      </PopoverTrigger>
      <PopoverContent align="end" className="flex w-80 flex-col gap-3">
        <p className="text-sm font-medium">{b.title}</p>
        <p className="text-xs text-muted-foreground">{b.hint(valid ? count : BATCH_DEFAULT)}</p>
        <label className="flex items-center justify-between gap-3 text-sm">
          <span className="text-muted-foreground">{b.count}</span>
          <Input
            type="number"
            min={1}
            max={BATCH_MAX}
            value={n}
            onChange={(e) => setN(e.target.value)}
            aria-invalid={!valid}
            className="h-8 w-20 font-mono tabular-nums"
            disabled={busy}
          />
        </label>
        <label className="flex items-start gap-2 text-sm">
          <input
            type="checkbox"
            checked={includeSetAside}
            onChange={(e) => setIncludeSetAside(e.target.checked)}
            disabled={busy}
            className="mt-0.5 size-4 shrink-0 accent-foreground"
          />
          <span className="text-muted-foreground">{b.includeSetAside}</span>
        </label>
        {batch.startError && <ErrorNote error={batch.startError} byStatus={{ 409: b.conflict }} tone="warn" />}
        <Button
          size="sm"
          className="self-end"
          disabled={!valid || busy}
          onClick={() => {
            batch.start(count, includeSetAside);
            setOpen(false);
          }}
        >
          {batch.starting ? b.starting : b.start(valid ? count : BATCH_DEFAULT)}
        </Button>
      </PopoverContent>
    </Popover>
  );
}

/** The one-line strip over the list: the batch, how far it has gone (a 4 px bar), « Détail » for its report. */
export function RunStrip({ batch }: { batch: Batch }) {
  const t = useT();
  const r = t.stories.run;
  const b = t.stories.batch;
  const report = batch.report;
  if (!batch.shown || !report) return null;
  const progress = batchProgress(report);
  const run = formatKey("run", report.run_id);
  return (
    <section
      aria-label={r.label}
      aria-live="polite"
      className="flex min-h-10 shrink-0 flex-wrap items-center gap-x-3 gap-y-1 rounded-lg border bg-background px-3 py-1.5 text-sm"
    >
      <Layers aria-hidden className="size-4 shrink-0 text-muted-foreground" />
      <Num className="text-xs">
        {batch.running
          ? r.running(run, progress.done, progress.total)
          : r.ended(run, b.status[report.status], b.summary(report.drafted, report.skipped, report.failed))}
      </Num>
      {batch.running && (
        <Progress
          value={progress.total > 0 ? (progress.done / progress.total) * 100 : 0}
          aria-label={b.running(progress.done, progress.total)}
          className="h-1 w-24"
        />
      )}
      {batch.lost && <span className="text-xs text-warn">{b.lost}</span>}
      <div className="ml-auto flex items-center gap-1">
        <Popover>
          <PopoverTrigger asChild>
            <Button variant="ghost" size="xs">
              {r.detail}
            </Button>
          </PopoverTrigger>
          <PopoverContent align="end" collisionPadding={12} className="max-h-(--radix-popover-content-available-height) w-[28rem] overflow-y-auto p-3">
            <BatchReportView report={report} t={t} />
          </PopoverContent>
        </Popover>
        {!batch.running && (
          <Button variant="ghost" size="icon-xs" aria-label={r.dismiss} onClick={batch.dismiss}>
            <X aria-hidden />
          </Button>
        )}
      </div>
    </section>
  );
}

const OUTCOME_SIGNAL: Record<BatchItem["outcome"], Signal> = { drafted: "ok", skipped: "quiet", failed: "attention" };

/** The report per request: its place in the plan, the request, the outcome, and its story or why not. */
function BatchReportView({ report, t }: { report: BatchReport; t: Dictionary }) {
  const b = t.stories.batch;
  if (report.items.length === 0) return <p className="text-sm text-muted-foreground">{b.empty}</p>;
  return (
    <ul className="flex flex-col divide-y text-sm">
      {report.items.map((item) => (
        <li key={item.request_id} className="flex flex-col gap-0.5 py-1.5">
          <p className="flex flex-wrap items-center gap-2">
            <Num className="w-10 shrink-0 text-xs text-muted-foreground">
              {item.position !== null ? b.position(item.position) : b.outside}
            </Num>
            <PanelLink
              to={{ kind: "request", id: item.request_id }}
              className="min-w-0 truncate rounded underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
            >
              <ObjectKey type="request" id={item.request_id} className="text-xs" /> <span lang="fr">{item.title}</span>
            </PanelLink>
            <SignalBadge signal={OUTCOME_SIGNAL[item.outcome]} className="ml-auto">
              {b.outcome[item.outcome]}
            </SignalBadge>
          </p>
          <p className={cn("pl-12 text-xs", item.outcome === "failed" ? "text-warn" : "text-muted-foreground")}>
            {item.outcome === "skipped" && item.skip_reason === "in_backlog" && item.backlog_ref ? (
              <BacklogSentence text={b.inBacklog(item.backlog_ref)} refText={item.backlog_ref} />
            ) : item.outcome === "skipped" && item.skip_reason ? (
              b.skip[item.skip_reason]
            ) : item.outcome === "failed" ? (
              <span lang="en">
                {t.common.technicalDetail} {item.error}
              </span>
            ) : null}
            {item.story_id != null && (
              <>
                {" "}
                <Link
                  href={`/stories?story=${item.story_id}`}
                  className="font-mono underline-offset-4 hover:text-foreground hover:underline"
                >
                  {formatKey("story", item.story_id)}
                </Link>
              </>
            )}
          </p>
        </li>
      ))}
    </ul>
  );
}
