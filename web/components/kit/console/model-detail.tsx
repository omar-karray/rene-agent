"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { useCanAct } from "@/app/console/_components/can-act";
import { QueryError } from "@/app/console/_components/status";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";
import { llmApi, type CatalogModelDetail } from "./api";
import { formatPrice, PAGES, verificationLabel } from "./catalog";
import { ErrorLine, Fact, LLM_KEYS, useRefreshCatalog, WriteButton } from "./parts";
import { windowSource } from "./views";
import { COMMON, MODEL_DETAIL as W, MODELS } from "./words";

/*
 * One catalog model, the kit's page (ADR-121): what it is and costs, its last verification step by step (the probe's
 * tool call, tool loop and JSON schema: passed or not, why, the model's own reply and the time it took), the graphs
 * assigned to it, and « Verify » to run the probe again.
 */

export function ModelDetail({ id }: { id: string }) {
  const canAct = useCanAct();
  const refresh = useRefreshCatalog();
  const model = useQuery({ queryKey: LLM_KEYS.model(id), queryFn: () => llmApi.model(id) });
  const verify = useMutation({ mutationFn: () => llmApi.verify(id), onSettled: refresh });
  const m = model.data;
  return (
    <div className="space-y-6">
      <Link
        href={PAGES.models}
        className="inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="size-3" aria-hidden /> {W.back}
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
              title={MODELS.verifyTitle}
              onClick={() => verify.mutate()}
              disabled={verify.isPending}
            >
              {verify.isPending ? MODELS.verifying : MODELS.verify}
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
    <section className="rounded-xl border bg-background p-4" aria-label={MODELS.head.model}>
      <dl className="grid grid-cols-[9rem_1fr] gap-x-3 gap-y-1 text-xs">
        <Fact term={W.facts.provider}>
          {m.provider_label} <span className="font-mono text-muted-foreground">{m.provider_id}</span>
          {m.masked && <span className="text-muted-foreground">{W.masked}</span>}
        </Fact>
        <Fact term={W.facts.servedId} mono>
          {m.served_id}
        </Fact>
        <Fact term={W.facts.capabilities}>{m.capabilities.join(" · ") || COMMON.none}</Fact>
        <Fact term={W.facts.context}>
          {m.context ?? COMMON.none}
          <span className="text-muted-foreground">{W.windowSource[windowSource(m)]}</span>
        </Fact>
        <Fact term={W.facts.maxOutput}>{m.max_output ?? COMMON.none}</Fact>
        <Fact term={W.facts.price}>
          {W.price(formatPrice(m.price_in, m.currency), formatPrice(m.price_out, m.currency))}
        </Fact>
        <Fact term={W.facts.scope}>{m.scope}</Fact>
        <Fact term={W.facts.enabled}>{m.enabled ? W.yes : W.no}</Fact>
        {m.quirks.length > 0 && <Fact term={W.facts.quirks}>{m.quirks.join(", ")}</Fact>}
        {params.length > 0 && (
          <Fact term={W.facts.params} mono>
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
    <section className="space-y-2" aria-label={W.verification}>
      <h2 className="text-sm font-medium">
        {W.verification} <span className={cn("font-normal", VERIFICATION_TONE[m.status])}>{verificationLabel(m.status, m.verified_at)}</span>
      </h2>
      {m.steps.length === 0 ? (
        <p className="text-xs text-muted-foreground">{W.never}</p>
      ) : (
        <ol className="divide-y rounded-xl border bg-background text-xs">
          {m.steps.map((s) => (
            <li key={s.name} className="grid gap-1 p-3 md:grid-cols-[9rem_1fr]">
              <p className="flex items-baseline gap-2">
                <span className="font-medium">{W.steps[s.name]}</span>
                <span className={s.passed ? "text-ok" : "text-bad"}>{s.passed ? W.passed : W.failed}</span>
              </p>
              <div className="min-w-0 space-y-1">
                <p className="text-muted-foreground">
                  {s.detail || COMMON.none} · <span className="tabular-nums">{s.seconds.toFixed(1)} s</span>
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
    <section className="space-y-1 text-xs" aria-label={W.usedBy}>
      <h2 className="text-sm font-medium">{W.usedBy}</h2>
      {graphs.length === 0 ? (
        <p className="text-muted-foreground">{W.unused}</p>
      ) : (
        <p>
          {graphs.map((g, i) => (
            <span key={g}>
              {i > 0 && " · "}
              <span className="font-mono">{g}</span>
            </span>
          ))}{" "}
          ·{" "}
          <Link href={PAGES.assignments} className="text-muted-foreground underline underline-offset-2">
            {W.assignments}
          </Link>
        </p>
      )}
    </section>
  );
}
