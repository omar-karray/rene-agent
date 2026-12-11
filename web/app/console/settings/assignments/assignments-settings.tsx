"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { AssignmentTable } from "@/components/kit/console/assignments";
import { PAGES } from "@/components/kit/console/catalog";
import { Skeleton } from "@/components/ui/skeleton";
import { api as productApi } from "@/lib/api";
import { formatKey } from "@/lib/keys";
import type { LlmHealth, ProviderHealth } from "@/lib/health";
import { api, type GraphModel, type ModelsView, type RunView } from "../../_lib/api";
import { graphModel, ModelPicker, providerLabel, useModels } from "../../_components/model-picker";
import { QueryError, StatusDot } from "../../_components/status";
import { RENE_GRAPHS } from "../rene";

/*
 * Settings → Assignments (TC.14's Models page, moved by ADR-121): every model choice of the console in one place. On
 * top, the environment default and each provider's health; below, the kit's assignment table
 * (`components/kit/console/assignments.tsx`): one row per graph René's API lists, with what it needs from a model
 * (tools, JSON schema), the same chip as Runs → Graphs and the runner (one API, `GET`/`PUT /console/models`, so they
 * always agree), its eval scores per provider and model, and its last run's provider and model when one is among the
 * recent runs. The chip lists every model and greys those the graph cannot take: a model is offered once its
 * verification (Settings → Models) passed what the graph needs.
 */

const RECENT_RUNS = 50; // the last run of a graph is shown when it is among these (no endpoint of its own)

const PROVIDER_STATUS: Record<ProviderHealth["status"], "ok" | "down"> = {
  ok: "ok",
  unreachable: "down",
  misconfigured: "down",
  model_missing: "down",
};

const LINK = "underline underline-offset-2";

export function AssignmentsSettings() {
  const models = useModels();
  const health = useQuery({ queryKey: ["health", "llm"], queryFn: productApi.llmHealth, refetchInterval: 30_000 });
  const runs = useQuery({ queryKey: ["runs", RECENT_RUNS], queryFn: () => api.runs(RECENT_RUNS) });

  return (
    <div className="space-y-6">
      <div className="space-y-1">
        <h1 className="text-xl font-semibold tracking-tight">Assignments</h1>
        <p className="text-sm text-muted-foreground">
          Which model each graph calls. A change applies to the graph&apos;s next run; a run in progress keeps its model.
          A model is offered once its verification passed what the graph needs (
          <Link href={PAGES.models} className={LINK}>
            Models
          </Link>
          ). Embeddings are not chosen here: they stay on the self-hosted server or in process. Where each provider
          runs, its keys and a connection test:{" "}
          <Link href={PAGES.providers} className={LINK}>
            Providers
          </Link>
          .
        </p>
      </div>
      {models.error && <QueryError error={models.error} />}
      {models.data ? (
        <>
          <Providers view={models.data} health={health.data} />
          <AssignmentTable
            graphs={models.data.graphs}
            describe={(graph) => RENE_GRAPHS[graph.graph] ?? { name: graph.graph, does: "" }}
            picker={(graph) => <ModelPicker graph={graph} view={models.data} />}
            details={(graph) => (
              <Choice graph={graph} view={models.data} last={runs.data?.find((r) => r.graph === graph.graph)} />
            )}
          />
        </>
      ) : (
        !models.error && <Skeleton className="h-96" />
      )}
    </div>
  );
}

/** The environment default, and each provider's health and models (a console provider: no health line here). */
function Providers({ view, health }: { view: ModelsView; health: LlmHealth | undefined }) {
  const defaultModel = view.providers.find((p) => p.provider === view.default)?.model;
  return (
    <section className="grid gap-4 rounded-xl border bg-background p-4 md:grid-cols-[auto_1fr]" aria-label="Providers">
      <div className="space-y-2">
        <p className="text-xs text-muted-foreground">Each graph calls the model chosen below.</p>
        <p className="text-xs text-muted-foreground">
          Environment default: <span className="text-foreground">{providerLabel(view, view.default)}</span>
          {defaultModel && <span className="font-mono"> · {defaultModel}</span>} (LLM_PROVIDER)
        </p>
      </div>
      <ul className="space-y-2 text-sm">
        {view.providers.map((p) => {
          const h = health?.providers.find((x) => x.provider === p.provider);
          return (
            <li key={p.provider} className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5">
              {h && <StatusDot status={p.refusal ? "degraded" : PROVIDER_STATUS[h.status]} className="size-2" />}
              <span className="font-medium">{providerLabel(view, p.provider)}</span>
              <span className="font-mono text-xs text-muted-foreground">{p.models.join(", ") || "no model"}</span>
              {h && (
                <span className="text-xs text-muted-foreground">
                  {h.status.replace("_", " ")}
                  {h.latency_ms !== null && ` · ${h.latency_ms} ms`}
                </span>
              )}
              {p.refusal && <span className="basis-full text-xs text-muted-foreground">{p.refusal}</span>}
            </li>
          );
        })}
      </ul>
    </section>
  );
}

/** Under a graph's chip: where its choice comes from (the environment default), and its last run. */
function Choice({ graph, view, last }: { graph: GraphModel; view: ModelsView; last: RunView | undefined }) {
  return (
    <>
      {graph.source === "default" && (
        <p className="text-[11px] text-muted-foreground">
          default (env: {providerLabel(view, graph.only?.provider ?? view.default)} ·{" "}
          <span className="font-mono">{graphModel(graph, view)}</span>)
        </p>
      )}
      {last && (
        <p className="text-[11px] text-muted-foreground">
          Last run {formatKey("run", last.id)}: {last.provider ?? "?"}
          {last.model && <span className="font-mono"> · {last.model}</span>}
        </p>
      )}
    </>
  );
}
