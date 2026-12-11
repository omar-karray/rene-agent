"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { Fact, ErrorLine } from "@/components/kit/console/parts";
import { ProvidersPage, type ProviderExtras } from "@/components/kit/console/providers";
import { Button } from "@/components/ui/button";
import {
  api,
  type EmbeddingsView,
  type HealthStatus,
  type KeyState,
  type ProviderCheck,
  type ProviderView,
} from "../../_lib/api";
import { QueryError, StatusDot } from "../../_components/status";
import { RENE_HOST_WORDS } from "../rene";

/*
 * Settings → Providers (TC.21, ADR-078; ADR-121): the kit's providers page (`components/kit/console/providers.tsx`)
 * with René's own pieces. The environment's view (`GET /console/providers`) adds to each `.env` provider its default
 * and lab models and its `.env` key names; under the list, the embeddings card (they are never a cloud API) and where
 * each kind of provider is changed.
 */

export function ProvidersSettings() {
  const env = useQuery({ queryKey: ["console", "providers"], queryFn: api.providers });
  const extras = (id: string): ProviderExtras => {
    const view = env.data?.providers.find((e) => e.id === id);
    return view ? { facts: <EnvFacts view={view} />, below: <KeyRows keys={view.keys} /> } : {};
  };
  return (
    <ProvidersPage extras={(p) => extras(p.id)} words={RENE_HOST_WORDS}>
      {env.error && <QueryError error={env.error} />}
      {env.data && <EmbeddingsCard embeddings={env.data.embeddings} />}
      <Help apply={env.data?.apply} />
    </ProvidersPage>
  );
}

/** An environment provider's default model and lab models, as `.env` sets them. */
function EnvFacts({ view }: { view: ProviderView }) {
  return (
    <>
      <Fact term="Default model" mono>
        {view.model || "not set"}
      </Fact>
      {view.lab_models.length > 0 && (
        <Fact term="Lab models" mono>
          {view.lab_models.join(", ")}
        </Fact>
      )}
    </>
  );
}

/** The embeddings: backend, model, and whose server answers them. */
function EmbeddingsCard({ embeddings: e }: { embeddings: EmbeddingsView }) {
  const check = useMutation({ mutationFn: () => api.checkProvider("local") });
  const where =
    e.backend === "local"
      ? "in process (fastembed), no server"
      : e.server === "own"
        ? "its own server (EMBEDDINGS_URL)"
        : "the self-hosted LLM's server (EMBEDDINGS_URL not set)";
  return (
    <section className="flex flex-col gap-3 rounded-xl border bg-background p-4" aria-label="Embeddings">
      <header className="flex flex-wrap items-baseline gap-x-2">
        <h2 className="font-medium">Embeddings</h2>
        <span className="text-xs text-muted-foreground">· always self-hosted or in process, never a cloud API</span>
      </header>
      <dl className="grid grid-cols-[8rem_1fr] gap-x-3 gap-y-1 text-xs">
        <Fact term="Backend">{e.backend === "server" ? "model server" : "in process"}</Fact>
        <Fact term="Model" mono>
          {e.model}
        </Fact>
        <Fact term="Runs on">{where}</Fact>
        {e.base_url && (
          <Fact term="Base URL" mono>
            {e.base_url}
          </Fact>
        )}
      </dl>
      <KeyRows keys={e.keys} />
      {e.backend === "server" && (
        <div className="flex flex-col items-start gap-2 border-t pt-3">
          <Button size="sm" variant="outline" onClick={() => check.mutate()} disabled={check.isPending}>
            {check.isPending ? "Testing…" : "Test embeddings"}
          </Button>
          <ErrorLine error={check.error} />
          {check.data && !check.data.embeddings && (
            <p className="text-xs text-muted-foreground">The self-hosted check did not test the embeddings.</p>
          )}
          {check.data?.embeddings && <EmbeddingsResult result={check.data.embeddings} />}
        </div>
      )}
    </section>
  );
}

const CHECK_STATUS: Record<HealthStatus, "ok" | "degraded" | "down"> = {
  ok: "ok",
  model_missing: "degraded",
  misconfigured: "down",
  unreachable: "down",
};

/** The embeddings' check, from the self-hosted provider's check (TC.21): served or not, on which server. */
function EmbeddingsResult({ result: r }: { result: NonNullable<ProviderCheck["embeddings"]> }) {
  return (
    <p className="flex flex-wrap items-center gap-x-2 text-xs" aria-live="polite">
      <StatusDot status={CHECK_STATUS[r.status]} className="size-2" />
      <span className="font-mono">{r.model}</span>
      <span className={r.served ? "text-ok" : "text-bad"}>{r.served ? "served" : "not served"}</span>
      <span className="text-muted-foreground">
        on {r.server === "own" ? "its own server" : "the self-hosted LLM's server"}
        {r.latency_ms !== null && ` · ${r.latency_ms} ms`}
      </span>
      {r.detail && <span className="text-muted-foreground">{r.detail}</span>}
    </p>
  );
}

/** The `.env` keys: set or not, never a value; a legacy name says when it is the one that sets the key. */
function KeyRows({ keys }: { keys: KeyState[] }) {
  return (
    <ul className="space-y-0.5 text-xs" aria-label=".env keys">
      {keys.map((k) => (
        <li key={k.name} className="flex flex-wrap items-baseline gap-x-2">
          <span className="font-mono">{k.name}</span>
          <span className={k.set ? "text-ok" : "text-muted-foreground"}>{k.set ? "set" : "not set"}</span>
          {k.via && <span className="text-muted-foreground">through {k.via} (legacy name, still read)</span>}
          {k.secret && <span className="text-muted-foreground">· secret</span>}
        </li>
      ))}
    </ul>
  );
}

/** Where each kind of provider is changed. */
function Help({ apply }: { apply: string | undefined }) {
  return (
    <section
      className="space-y-1.5 rounded-xl border border-dashed p-4 text-xs text-muted-foreground"
      aria-label="How to change"
    >
      <p>
        The environment&apos;s providers live in <span className="font-mono">.env</span>: after a change,{" "}
        {apply ? (
          <code className="rounded bg-muted px-1 py-0.5 font-mono text-foreground">{apply}</code>
        ) : (
          "recreate copilot-api"
        )}{" "}
        (a plain restart does not reload it), then « Test connection ». A provider added here is changed here: its key is
        sealed with <span className="font-mono">SECRETS_KEY</span> at once and never sent back, not even to an admin.
      </p>
      <p>
        A self-hosted provider is any OpenAI-compatible server (LM Studio, llama.cpp&apos;s{" "}
        <span className="font-mono">llama-server --jinja</span>, Ollama, vLLM): it needs{" "}
        <span className="font-mono">/chat/completions</span> with tool calls and json_schema output, and{" "}
        <span className="font-mono">/models</span>. A third-party provider&apos;s calls are always masked. A model runs
        for a graph once its verification passed what the graph needs (Models, then Assignments).
      </p>
    </section>
  );
}
