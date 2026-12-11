"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { ErrorLine, Fact, SetInEnv } from "@/components/kit/console/parts";
import { ProvidersPage, ServiceCard, type ProviderExtras } from "@/components/kit/console/providers";
import type { CardTone } from "@/components/kit/console/views";
import { Button } from "@/components/ui/button";
import { api, type EmbeddingsView, type HealthStatus, type KeyState, type ProviderCheck } from "../../_lib/api";
import { useModels } from "../../_components/model-picker";
import { QueryError } from "../../_components/status";
import { RENE_HOST_WORDS } from "../rene";

/*
 * Settings → Providers (TC.21, ADR-078; ADR-121): the kit's providers page (`components/kit/console/providers.tsx`)
 * with René's own pieces. Each inference card's default model comes from `GET /console/models` (the one the graphs
 * fall back on); an `.env` provider's card adds the `.env` names it reads (names and whether set, never a value), from
 * the environment's view (`GET /console/providers`). The Embeddings section is one card of the same shape, read-only
 * (« Set in .env »): where they run, their model, and their state (the self-hosted check, which reads the embeddings
 * server too: read on open when they run on a server, « Test » reads it again). Under the sections, where each kind of provider is changed.
 */

export function ProvidersSettings() {
  const env = useQuery({ queryKey: ["console", "providers"], queryFn: api.providers });
  const models = useModels();
  const extras = (id: string): ProviderExtras => {
    const choice = models.data?.providers.find((p) => p.provider === id);
    const view = env.data?.providers.find((e) => e.id === id);
    return {
      defaultModel: choice ? choice.model || null : undefined,
      facts: view && view.keys.length > 0 ? <Fact term="Reads from .env">{<KeyNames keys={view.keys} />}</Fact> : undefined,
    };
  };
  return (
    <ProvidersPage
      extras={(p) => extras(p.id)}
      words={RENE_HOST_WORDS}
      embeddings={
        env.error ? <QueryError error={env.error} /> : env.data ? <EmbeddingsCard embeddings={env.data.embeddings} /> : null
      }
    >
      <Help apply={env.data?.apply} />
    </ProvidersPage>
  );
}

/** Where the embeddings run, as the card names it. */
function embeddingsName(e: EmbeddingsView): string {
  if (e.backend === "local") return "In process";
  return e.server === "own" ? "Embeddings server" : "Self-hosted LLM's server";
}

const CHECK_TONE: Record<HealthStatus, CardTone> = {
  ok: "ok",
  model_missing: "degraded",
  misconfigured: "down",
  unreachable: "down",
};

/**
 * The embeddings' check as a query, read on open like the inference cards. It is a POST by its route but a read:
 * `GET {base}/models` on the server that serves them (no text embedded, nothing recorded); in process, nothing to read.
 */
const EMBEDDINGS_CHECK = ["console", "embeddings", "check"] as const;

/** The embeddings as a provider card: their name, state, model; unfolded, the backend and the `.env` names. */
function EmbeddingsCard({ embeddings: e }: { embeddings: EmbeddingsView }) {
  const [open, setOpen] = useState(false);
  const inProcess = e.backend === "local";
  const check = useQuery({
    queryKey: EMBEDDINGS_CHECK,
    queryFn: () => api.checkProvider("local"),
    enabled: !inProcess,
    retry: false,
    staleTime: 60_000,
    refetchOnWindowFocus: false,
  });
  const result = check.data?.embeddings ?? null;
  const tone: CardTone = inProcess ? "ok" : result ? (result.served ? CHECK_TONE[result.status] : "down") : "idle";
  const state = inProcess
    ? "in process"
    : result
      ? result.served && result.status === "ok"
        ? "connected"
        : "failing"
      : check.error
        ? "failing"
        : check.isFetching
          ? "checking…"
          : "not tested";
  const latency = result?.latency_ms != null ? `${result.latency_ms} ms` : null;
  return (
    <ServiceCard
      data-embeddings={e.backend}
      name={embeddingsName(e)}
      tone={tone}
      state={latency ? [state, latency] : [state]}
      stateHint={result?.detail || check.error?.message || null}
      defaultModel={e.model || null}
      open={open}
      onToggle={() => setOpen((o) => !o)}
      actions={
        <>
          {!inProcess && (
            <Button size="xs" variant="ghost" onClick={() => check.refetch()} disabled={check.isFetching}>
              {check.isFetching ? "Testing…" : "Test"}
            </Button>
          )}
          <SetInEnv hint="From .env: edited there, then restart the API" />
        </>
      }
    >
      <dl className="grid grid-cols-[8rem_minmax(0,1fr)] gap-x-3 gap-y-1.5">
        <Fact term="Backend">{inProcess ? "in process (fastembed), no server" : "a model server"}</Fact>
        {!inProcess && (
          <Fact term="Runs on">
            {e.server === "own" ? "its own server (EMBEDDINGS_URL)" : "the self-hosted LLM's server (EMBEDDINGS_URL not set)"}
          </Fact>
        )}
        {e.base_url && (
          <Fact term="Base URL" mono>
            {e.base_url}
          </Fact>
        )}
        {e.keys.length > 0 && (
          <Fact term="Reads from .env">
            <KeyNames keys={e.keys} />
          </Fact>
        )}
        {!inProcess && (
          <Fact term="Last read">
            <EmbeddingsResult check={check.data} reading={check.isFetching} />
          </Fact>
        )}
      </dl>
      <ErrorLine error={check.error} />
    </ServiceCard>
  );
}

/** The embeddings' last check (from the self-hosted provider's check, TC.21): served or not, and how fast. */
function EmbeddingsResult({ check, reading }: { check: ProviderCheck | undefined; reading: boolean }) {
  if (!check) {
    return (
      <span className="text-muted-foreground">
        {reading ? "Asking the server for the model…" : "Not read yet: « Test » asks the server for the model."}
      </span>
    );
  }
  const r = check.embeddings;
  if (!r) return <span className="text-muted-foreground">The self-hosted check did not test the embeddings.</span>;
  return (
    <span className={r.served ? "tabular-nums" : "text-bad tabular-nums"}>
      {r.served ? "served" : "not served"}
      {r.latency_ms !== null && ` · ${r.latency_ms} ms`}
      {r.detail && ` · ${r.detail}`}
    </span>
  );
}

/** The `.env` names read: set or not, never a value; a legacy name says when it is the one that sets it. */
function KeyNames({ keys }: { keys: KeyState[] }) {
  return (
    <ul className="space-y-0.5" aria-label=".env names">
      {keys.map((k) => (
        <li key={k.name} className="flex flex-wrap items-baseline gap-x-2">
          <span className="font-mono">{k.name}</span>
          <span className="text-muted-foreground">{k.set ? "set" : "not set"}</span>
          {k.via && <span className="text-muted-foreground">through {k.via} (legacy name, still read)</span>}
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
        The environment&apos;s providers and the embeddings live in <span className="font-mono">.env</span>: after a
        change,{" "}
        {apply ? (
          <code className="rounded bg-muted px-1 py-0.5 font-mono text-foreground">{apply}</code>
        ) : (
          "recreate copilot-api"
        )}{" "}
        (a plain restart does not reload it), then « Test ». A provider added here is changed here: its key is sealed
        with <span className="font-mono">SECRETS_KEY</span> at once and never sent back, not even to an admin.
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
