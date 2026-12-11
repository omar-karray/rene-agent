"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { AssignmentTable, type GraphChoices } from "@/components/kit/console/assignments";
import { catalogId, PAGES } from "@/components/kit/console/catalog";
import { Skeleton } from "@/components/ui/skeleton";
import { api as productApi } from "@/lib/api";
import { formatKey } from "@/lib/keys";
import type { LlmHealth, ProviderHealth } from "@/lib/health";
import { api, type GraphModel, type ModelsView, type RunView } from "../../_lib/api";
import { graphModel, providerLabel, ScoreLines, useModels } from "../../_components/model-picker";
import { QueryError, StatusDot } from "../../_components/status";
import { RENE_GRAPHS, RENE_HOST_WORDS } from "../rene";

/*
 * Settings → Assignments (TC.14's Models page, moved by ADR-121): every model choice of the console in one place. On
 * top, the environment default and each provider's health; below, the kit's assignment table
 * (`components/kit/console/assignments.tsx`): one row per graph René's API lists, with what it needs from a model
 * (tools, JSON schema), the model it runs on now and its eval scores per provider and model, its last run when one is
 * among the recent runs, and « Change », a modal that greys the models the graph cannot take (one API, `GET`/`PUT
 * /console/models`, as Runs → Graphs and the runner, so they always agree): a model is offered once its verification
 * (Settings → Models) passed what the graph needs. The chat, which fits each call in its model's window, is warned
 * under its model when that window is unknown.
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
  const queryClient = useQueryClient();
  const models = useModels();
  const health = useQuery({ queryKey: ["health", "llm"], queryFn: productApi.llmHealth, refetchInterval: 30_000 });
  const runs = useQuery({ queryKey: ["runs", RECENT_RUNS], queryFn: () => api.runs(RECENT_RUNS) });

  return (
    <div className="space-y-6">
      <div className="space-y-1">
        <h1 className="text-xl font-semibold tracking-tight">Assignments</h1>
        <p className="max-w-3xl text-sm text-muted-foreground">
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
            words={RENE_HOST_WORDS}
            describe={(graph) => RENE_GRAPHS[graph.graph] ?? { name: graph.graph, does: "" }}
            current={(graph) => ({
              providerLabel: providerLabel(models.data, graph.provider),
              model: graphModel(graph, models.data),
              fromDefault: graph.source === "default",
              id: catalogId(graph.provider, graphModel(graph, models.data)),
            })}
            details={(graph) => <ScoreLines graph={graph} view={models.data} />}
            lastRun={(graph) => <LastRun last={runs.data?.find((r) => r.graph === graph.graph)} />}
            choices={(graph) => choicesOf(graph, models.data)}
            onSave={async (graph, choice) => {
              await api.setModel(graph.graph, choice);
              await queryClient.invalidateQueries({ queryKey: ["console", "models"] });
            }}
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

/**
 * What the modal offers a graph: a generator on one provider (`only`) its models alone, no environment default; every
 * other graph each provider and the environment default (`LLM_PROVIDER`). A row naming its provider's default model
 * is that provider's default.
 */
function choicesOf(graph: GraphModel, view: ModelsView): GraphChoices {
  const only = graph.only ?? null;
  const providers = (only ? [only] : view.providers).map((p) => ({
    provider: p.provider,
    label: providerLabel(view, p.provider),
    model: p.model,
    models: p.models,
    refusal: p.refusal,
  }));
  const defaultModel = view.providers.find((p) => p.provider === graph.provider)?.model;
  const current =
    graph.source === "default"
      ? only
        ? { provider: only.provider, model: null }
        : null
      : { provider: graph.provider, model: graph.model === defaultModel ? null : graph.model };
  return { providers, current, defaultLabel: only ? null : providerLabel(view, view.default) };
}

/** A graph's last run among the recent ones: its key, provider and model. */
function LastRun({ last }: { last: RunView | undefined }) {
  if (!last) return <span>—</span>;
  return (
    <span>
      {formatKey("run", last.id)} · {last.provider ?? "?"}
      {last.model && <span className="block font-mono">{last.model}</span>}
    </span>
  );
}
