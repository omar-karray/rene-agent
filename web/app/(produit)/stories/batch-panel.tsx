"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Layers } from "lucide-react";
import { ObjectKey } from "@/components/object-key";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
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

/**
 * « Rédiger les N premières » (review §4 and §8.6, decision 12: N = 5): the top N features of the plan drafted in the
 * background (`POST /stories/batch`), each its own review. The report is followed while the batch runs (`GET
 * /stories/batch/{run_id}`, every 1.5 s): « k sur N », then each request drafted (its story's page), skipped with its
 * reason in French, or failed. On load, the latest batch (`GET /stories/batch`), so a reloaded page finds a batch
 * still running. When it ends, the list is read again: its stories wait in « À valider ».
 */
export function BatchPanel({ t }: { t: Dictionary }) {
  const b = t.stories.batch;
  const queryClient = useQueryClient();
  const [n, setN] = useState(String(BATCH_DEFAULT));
  const [includeRejected, setIncludeRejected] = useState(false);
  const [started, setStarted] = useState<number | null>(null);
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
    mutationFn: () => api.startBatch({ n: Number(n), include_rejected: includeRejected }),
    onSuccess: ({ run_id }) => setStarted(run_id),
  });

  // A new story appears with each draft; once the batch ends, the list and the plan are read again.
  const running = batchRunning(report.data);
  const drafted = report.data?.drafted ?? 0;
  const seen = useRef({ drafted, running });
  useEffect(() => {
    if (seen.current.drafted !== drafted || (seen.current.running && !running)) {
      void queryClient.invalidateQueries({ queryKey: ["stories"] });
      void queryClient.invalidateQueries({ queryKey: ["request"] });
    }
    seen.current = { drafted, running };
  }, [drafted, running, queryClient]);

  const count = Number(n);
  const valid = Number.isInteger(count) && count >= 1 && count <= BATCH_MAX;
  return (
    <div className="flex min-w-0 flex-col gap-3">
      <p className="text-xs text-muted-foreground">{b.hint(valid ? count : BATCH_DEFAULT)}</p>
      <div className="flex flex-wrap items-end gap-3">
        <label className="flex flex-col gap-1 text-sm">
          <span className="text-muted-foreground">{b.count}</span>
          <Input
            type="number"
            min={1}
            max={BATCH_MAX}
            value={n}
            onChange={(e) => setN(e.target.value)}
            aria-invalid={!valid}
            className="h-9 w-20 font-mono tabular-nums"
            disabled={running || start.isPending}
          />
        </label>
        <Button onClick={() => start.mutate()} disabled={!valid || running || start.isPending}>
          <Layers aria-hidden />
          {start.isPending ? b.starting : b.start(valid ? count : BATCH_DEFAULT)}
        </Button>
      </div>
      <label className="flex items-center gap-2 text-sm">
        <input
          type="checkbox"
          checked={includeRejected}
          onChange={(e) => setIncludeRejected(e.target.checked)}
          disabled={running || start.isPending}
          className="size-4 accent-foreground"
        />
        <span className="text-muted-foreground">{b.includeRejected}</span>
      </label>
      {start.isError && <ErrorNote error={start.error} byStatus={{ 409: b.conflict }} tone="warn" />}
      {latest.isError && <ErrorNote error={latest.error} tone="warn" />}
      {report.isError && <p className="text-sm text-warn">{b.lost}</p>}
      {report.data && <BatchReportView report={report.data} t={t} />}
    </div>
  );
}

const OUTCOME_SIGNAL: Record<BatchItem["outcome"], Signal> = { drafted: "ok", skipped: "quiet", failed: "attention" };

function BatchReportView({ report, t }: { report: BatchReport; t: Dictionary }) {
  const b = t.stories.batch;
  const progress = batchProgress(report);
  const running = batchRunning(report);
  return (
    <section aria-live="polite" className="flex flex-col gap-2 rounded-lg border p-3">
      <p className="flex flex-wrap items-center justify-between gap-2 text-sm font-medium">
        <span>{b.heading(formatKey("run", report.run_id), b.status[report.status])}</span>
        <Num className="text-xs font-normal text-muted-foreground">{b.summary(report.drafted, report.skipped, report.failed)}</Num>
      </p>
      {running && (
        <div className="flex flex-col gap-1">
          <Progress
            value={progress.total > 0 ? (progress.done / progress.total) * 100 : 0}
            aria-label={b.running(progress.done, progress.total)}
            className="h-1.5"
          />
          <Num className="text-xs text-info">{b.running(progress.done, progress.total)}</Num>
        </div>
      )}
      {report.items.length === 0 ? (
        <p className="text-sm text-muted-foreground">{b.empty}</p>
      ) : (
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
                      href={`/stories/${item.story_id}`}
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
      )}
    </section>
  );
}
