"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { LoaderCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { actionTitle } from "@/lib/account";
import { ApiError } from "@/lib/api";
import { cn } from "@/lib/utils";
import { READ_ONLY_HOVER, useCanAct } from "../_components/can-act";
import { api, type CheckLineView, type CheckName, type CheckReport } from "../_lib/api";
import { CHECKS, MAKE_ONLY, type CheckAction } from "./actions";
import { ago } from "./run-format";
import { useModelBusy } from "./runner";

/**
 * The Checks group (TC.9), on Pipeline → Utilities since TC.23: the self-checks of the stack (the knowledge index's
 * since TU.4), each the same Python its make target runs, here inside copilot-api (`POST /console/checks/{name}`). A
 * check answers in seconds, as a pass/fail list; its last report since the API started is kept (`GET /console/checks`).
 * The model check waits while a run uses the model (the pipeline's status poll, `useModelBusy`).
 */

function Dot({ line }: { line: CheckLineView }) {
  const state = line.ok ? "ok" : line.required ? "fail" : "not required";
  return (
    <span
      className={cn(
        "mt-1 inline-block size-2 shrink-0 rounded-full",
        line.ok ? "bg-ok-dot" : line.required ? "bg-bad-dot" : "bg-warn-dot",
      )}
      aria-label={state}
      title={state}
    />
  );
}

function Lines({ report }: { report: CheckReport }) {
  return (
    <ul className="space-y-1 text-xs">
      {report.lines.map((line) => (
        <li key={line.name} className="flex min-w-0 gap-2">
          <Dot line={line} />
          <span className="min-w-0">
            <span className="font-medium">{line.name}</span>
            {line.seconds !== null && <span className="ml-1 font-mono text-[11px] text-muted-foreground">{line.seconds.toFixed(2)} s</span>}
            <span
              className={cn("block break-words text-muted-foreground", !line.ok && line.required && "text-bad")}
              title={line.detail}
            >
              {line.detail}
            </span>
          </span>
        </li>
      ))}
    </ul>
  );
}

function CheckCell({
  check,
  last,
  now,
  modelBusy,
}: {
  check: CheckAction;
  last: CheckReport | null | undefined;
  now: number;
  modelBusy: boolean;
}) {
  const queryClient = useQueryClient();
  const canAct = useCanAct() || check.readOnly;
  const run = useMutation({
    mutationFn: () => api.runCheck(check.id),
    onSuccess: (report) =>
      queryClient.setQueryData<Record<CheckName, CheckReport | null>>(["checks"], (old) => ({
        ...(old ?? { model: null, connectors: null, storage: null, database: null, knowledge: null, privacy: null }),
        [check.id]: report,
      })),
  });
  const blocked = check.usesModel && modelBusy ? "A run is using the model: check it once the run is done." : null;
  const report = run.data ?? last ?? null;
  const Icon = check.icon;
  return (
    <div className="flex min-w-0 flex-col gap-2 bg-background p-4">
      <div className="flex items-center gap-2">
        <span className="text-sm font-semibold">{check.label}</span>
        <code className="truncate font-mono text-[11px] text-muted-foreground" title={`make ${check.target}`}>
          make {check.target}
        </code>
        <Button
          size="sm"
          variant="outline"
          className={cn("ml-auto", !canAct && READ_ONLY_HOVER)}
          disabled={run.isPending || blocked !== null || !canAct}
          title={actionTitle(canAct, blocked ?? undefined)}
          onClick={() => run.mutate()}
        >
          {run.isPending ? <LoaderCircle className="animate-spin" aria-hidden /> : <Icon aria-hidden />}
          {run.isPending ? "Checking" : "Run"}
        </Button>
      </div>
      <p className="text-xs text-muted-foreground">{check.blurb}</p>
      <div className="mt-auto space-y-2 pt-1">
        {run.error && (
          <p className="text-xs text-bad">
            Refused. {run.error instanceof ApiError ? `HTTP ${run.error.status}: ` : ""}
            {run.error.message}
          </p>
        )}
        {report ? (
          <>
            <p className="text-xs">
              <span
                className={cn("mr-1.5 inline-block size-2 rounded-full align-middle", report.ok ? "bg-ok-dot" : "bg-bad-dot")}
                aria-hidden
              />
              <strong>{report.ok ? "passed" : "failed"}</strong>{" "}
              <span className="text-muted-foreground">
                {ago(report.at, now)} · {report.seconds.toFixed(1)} s
              </span>
            </p>
            <Lines report={report} />
          </>
        ) : (
          <p className="text-xs text-muted-foreground">Not run since the API started.</p>
        )}
      </div>
    </div>
  );
}

export function Checks() {
  const last = useQuery({ queryKey: ["checks"], queryFn: api.checks });
  const modelBusy = useModelBusy();
  return (
    <section className="overflow-hidden rounded-xl border bg-background" aria-label="Checks">
      <header className="flex flex-wrap items-baseline gap-x-4 gap-y-1 px-4 py-3">
        <h2 className="text-sm font-semibold">Checks</h2>
        <p className="text-xs text-muted-foreground">
          The same Python as the make targets, run inside copilot-api. Docker-level commands stay make-only (
          {MAKE_ONLY.map((target, i) => (
            <span key={target}>
              {i > 0 && ", "}
              <code className="font-mono">{target}</code>
            </span>
          ))}
          ): the API runs in a container and never drives Docker.
        </p>
      </header>
      <div className="grid gap-px border-t bg-border md:grid-cols-2 xl:grid-cols-3">
        {CHECKS.map((check) => (
          <CheckCell key={check.id} check={check} last={last.data?.[check.id]} now={last.dataUpdatedAt} modelBusy={modelBusy} />
        ))}
      </div>
    </section>
  );
}
