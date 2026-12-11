"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { Skeleton } from "@/components/ui/skeleton";
import { formatPrice, verificationLabel } from "@/lib/llm-catalog";
import { cn } from "@/lib/utils";
import { llmApi, type CatalogModelDetail, type ProbeStepOut } from "../../../_lib/api";
import { useCanAct } from "../../../_components/can-act";
import { QueryError } from "../../../_components/status";
import { ErrorLine, Fact, LLM_KEYS, useRefreshCatalog, WriteButton } from "../../_parts/llm";

/*
 * One catalog model (ADR-121): what it is and costs, its last verification step by step (the probe's tool call, tool
 * loop and JSON schema: passed or not, why, the model's own reply and the time it took), the graphs assigned to it,
 * and « Verify » to run the probe again.
 */

const STEP_NAME: Record<ProbeStepOut["name"], string> = {
  tool_call: "Tool call",
  tool_loop: "Tool loop",
  json_schema: "JSON schema",
};

export function ModelDetail({ id }: { id: string }) {
  const canAct = useCanAct();
  const refresh = useRefreshCatalog();
  const model = useQuery({ queryKey: LLM_KEYS.model(id), queryFn: () => llmApi.model(id) });
  const verify = useMutation({ mutationFn: () => llmApi.verify(id), onSettled: refresh });
  const m = model.data;
  return (
    <div className="space-y-6">
      <Link
        href="/console/settings/models"
        className="inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="size-3" aria-hidden /> Models
      </Link>
      {model.error && <QueryError error={model.error} />}
      {m ? (
        <>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="space-y-1">
              <h1 className="text-xl font-semibold tracking-tight">{m.label || m.served_id}</h1>
              <p className="font-mono text-xs break-all text-muted-foreground">{m.id}</p>
            </div>
            <WriteButton
              canAct={canAct}
              title="Runs the probe on the provider: a tool call, a tool loop, a JSON schema"
              onClick={() => verify.mutate()}
              disabled={verify.isPending}
            >
              {verify.isPending ? "Verifying…" : "Verify"}
            </WriteButton>
          </div>
          <ErrorLine error={verify.error} />
          <Facts model={m} />
          <Steps model={m} />
          <UsedBy graphs={m.used_by} />
        </>
      ) : (
        !model.error && <Skeleton className="h-96" />
      )}
    </div>
  );
}

function Facts({ model: m }: { model: CatalogModelDetail }) {
  const params = Object.entries(m.params);
  return (
    <section className="rounded-xl border bg-background p-4" aria-label="Model">
      <dl className="grid grid-cols-[9rem_1fr] gap-x-3 gap-y-1 text-xs">
        <Fact term="Provider">
          {m.provider_label} <span className="font-mono text-muted-foreground">{m.provider_id}</span>
          {m.masked && <span className="text-muted-foreground"> · masked</span>}
        </Fact>
        <Fact term="Served id" mono>
          {m.served_id}
        </Fact>
        <Fact term="Capabilities">{m.capabilities.join(" · ") || "—"}</Fact>
        <Fact term="Context">{m.context ?? "—"}</Fact>
        <Fact term="Max output">{m.max_output ?? "—"}</Fact>
        <Fact term="Price / M tokens">
          in {formatPrice(m.price_in, m.currency)} · out {formatPrice(m.price_out, m.currency)}
        </Fact>
        <Fact term="Scope">{m.scope}</Fact>
        <Fact term="Enabled">{m.enabled ? "yes" : "no"}</Fact>
        {m.quirks.length > 0 && <Fact term="Quirks">{m.quirks.join(", ")}</Fact>}
        {params.length > 0 && (
          <Fact term="Parameters" mono>
            {params.map(([k, v]) => `${k}: ${JSON.stringify(v)}`).join(" · ")}
          </Fact>
        )}
      </dl>
    </section>
  );
}

const VERIFICATION_TONE = { passed: "text-ok", failed: "text-bad", never: "text-muted-foreground" } as const;

function Steps({ model: m }: { model: CatalogModelDetail }) {
  return (
    <section className="space-y-2" aria-label="Verification">
      <h2 className="text-sm font-medium">
        Verification <span className={cn("font-normal", VERIFICATION_TONE[m.status])}>{verificationLabel(m.status, m.verified_at)}</span>
      </h2>
      {m.steps.length === 0 ? (
        <p className="text-xs text-muted-foreground">Never verified: no graph may take it until it passes.</p>
      ) : (
        <ol className="divide-y rounded-xl border bg-background text-xs">
          {m.steps.map((s) => (
            <li key={s.name} className="grid gap-1 p-3 md:grid-cols-[9rem_1fr]">
              <p className="flex items-baseline gap-2">
                <span className="font-medium">{STEP_NAME[s.name]}</span>
                <span className={s.passed ? "text-ok" : "text-bad"}>{s.passed ? "passed" : "failed"}</span>
              </p>
              <div className="min-w-0 space-y-1">
                <p className="text-muted-foreground">
                  {s.detail || "—"} · <span className="tabular-nums">{s.seconds.toFixed(1)} s</span>
                </p>
                {s.reply && (
                  <pre className="max-h-48 overflow-auto rounded-md bg-muted/50 p-2 font-mono text-[11px] whitespace-pre-wrap">
                    {s.reply}
                  </pre>
                )}
              </div>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}

function UsedBy({ graphs }: { graphs: string[] }) {
  return (
    <section className="space-y-1 text-xs" aria-label="Used by">
      <h2 className="text-sm font-medium">Used by</h2>
      {graphs.length === 0 ? (
        <p className="text-muted-foreground">No graph is assigned to it.</p>
      ) : (
        <p>
          {graphs.map((g, i) => (
            <span key={g}>
              {i > 0 && " · "}
              <span className="font-mono">{g}</span>
            </span>
          ))}{" "}
          ·{" "}
          <Link href="/console/settings/assignments" className="text-muted-foreground underline underline-offset-2">
            Assignments
          </Link>
        </p>
      )}
    </section>
  );
}
