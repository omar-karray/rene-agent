"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import {
  api,
  type EmbeddingsView,
  type HealthStatus,
  type KeyState,
  type ProviderCheck,
  type ProviderView,
} from "../../_lib/api";
import { QueryError, StatusDot } from "../../_components/status";

/*
 * Settings → Providers (TC.21, ADR-078): each LLM provider's configuration, read-only, and a connection test. Keys and
 * URLs live in `.env` and are never typed here: a key row says « set » or « not set », never a value. A change is an
 * edit of `.env` then `docker compose up -d copilot-api` (a plain restart does not reload it). The self-hosted provider
 * is any OpenAI-compatible server, so swapping LM Studio for llama.cpp, Ollama or vLLM changes `.env` only.
 */

const CHECK_STATUS: Record<HealthStatus, "ok" | "degraded" | "down"> = {
  ok: "ok",
  model_missing: "degraded",
  misconfigured: "down",
  unreachable: "down",
};

export function ProvidersSettings() {
  const view = useQuery({ queryKey: ["console", "providers"], queryFn: api.providers });
  return (
    <div className="space-y-6">
      <div className="space-y-1">
        <h1 className="text-xl font-semibold tracking-tight">Providers</h1>
        <p className="text-sm text-muted-foreground">
          Where each model runs and what configures it, read-only. Which model each graph calls is chosen on Models.
        </p>
      </div>
      {view.error && <QueryError error={view.error} />}
      {view.data ? (
        <>
          <div className="grid gap-4 lg:grid-cols-2">
            {view.data.providers.map((p) => (
              <ProviderCard key={p.id} provider={p} />
            ))}
          </div>
          <EmbeddingsCard embeddings={view.data.embeddings} />
          <Help apply={view.data.apply} />
        </>
      ) : (
        !view.error && <Skeleton className="h-96" />
      )}
    </div>
  );
}

/** One provider: where it runs, its keys, its models, its rules, and « Test connection ». */
function ProviderCard({ provider: p }: { provider: ProviderView }) {
  const check = useMutation({ mutationFn: () => api.checkProvider(p.id) });
  return (
    <section className="flex flex-col gap-3 rounded-xl border bg-background p-4" aria-label={p.label}>
      <header className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5">
        <h2 className="font-medium">{p.label}</h2>
        <span className="font-mono text-xs text-muted-foreground">{p.id}</span>
        <span className="text-xs text-muted-foreground">· {p.kind}</span>
        {!p.configured && <span className="text-xs text-warn">not configured</span>}
      </header>
      <dl className="grid grid-cols-[8rem_1fr] gap-x-3 gap-y-1 text-xs">
        <Fact term="Base URL" mono>
          {p.base_url ?? "not set"}
        </Fact>
        <Fact term="Default model" mono>
          {p.model || "not set"}
        </Fact>
        <Fact term="Product models" mono>
          {p.models.join(", ") || "none"}
        </Fact>
        {p.lab_models.length > 0 && (
          <Fact term="Lab models" mono>
            {p.lab_models.join(", ")}
          </Fact>
        )}
        <Fact term="Concurrency">{p.concurrency} at a time</Fact>
        <Fact term="PII masking">{p.masked ? "every call (rule 12)" : "not needed: the text stays on our server"}</Fact>
      </dl>
      <KeyRows keys={p.keys} />
      {p.refusal && <p className="text-xs text-muted-foreground">Cannot be chosen now: {p.refusal}</p>}
      <div className="mt-auto flex flex-col items-start gap-2 border-t pt-3">
        <Button size="sm" variant="outline" onClick={() => check.mutate()} disabled={check.isPending}>
          {check.isPending ? "Testing…" : "Test connection"}
        </Button>
        {check.error && <p className="text-xs text-bad">{check.error.message}</p>}
        {check.data && <CheckResult result={check.data} />}
      </div>
    </section>
  );
}

/** The embeddings: backend, model, and whose server answers them; tested with the self-hosted provider. */
function EmbeddingsCard({ embeddings: e }: { embeddings: EmbeddingsView }) {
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
        <p className="text-xs text-muted-foreground">
          Its connection test runs with the self-hosted provider&apos;s « Test connection ».
        </p>
      )}
    </section>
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

function CheckResult({ result: r }: { result: ProviderCheck }) {
  return (
    <div className="w-full space-y-1.5 text-xs" aria-live="polite">
      <p className="flex flex-wrap items-center gap-x-2">
        <StatusDot status={CHECK_STATUS[r.status]} className="size-2" />
        <span className="font-medium">{r.status.replace("_", " ")}</span>
        {r.latency_ms !== null && <span className="text-muted-foreground">{r.latency_ms} ms</span>}
        {r.detail && r.status !== "model_missing" && <span className="text-muted-foreground">{r.detail}</span>}
      </p>
      {r.models.length > 0 && (
        <ul className="space-y-0.5">
          {r.models.map((m) => (
            <li key={m.model} className="flex flex-wrap gap-x-2">
              <span className="font-mono">{m.model}</span>
              {m.default && <span className="text-muted-foreground">default</span>}
              {m.lab && <span className="text-muted-foreground">lab only</span>}
              <span className={m.served ? "text-ok" : "text-bad"}>{m.served ? "served" : "not served"}</span>
            </li>
          ))}
        </ul>
      )}
      {r.embeddings && (
        <p className="flex flex-wrap items-center gap-x-2">
          <StatusDot status={CHECK_STATUS[r.embeddings.status]} className="size-2" />
          <span>Embeddings</span>
          <span className="font-mono">{r.embeddings.model}</span>
          <span className={r.embeddings.served ? "text-ok" : "text-bad"}>
            {r.embeddings.served ? "served" : "not served"}
          </span>
          <span className="text-muted-foreground">
            on {r.embeddings.server === "own" ? "its own server" : "the same server"}
            {r.embeddings.latency_ms !== null && r.embeddings.server === "own" && ` · ${r.embeddings.latency_ms} ms`}
          </span>
          {r.embeddings.detail && <span className="text-muted-foreground">{r.embeddings.detail}</span>}
        </p>
      )}
      {r.served.length > 0 && (
        <details className="text-muted-foreground">
          <summary className="cursor-pointer">{r.served.length} models served</summary>
          <p className="mt-1 font-mono break-words">{r.served.join(", ")}</p>
        </details>
      )}
    </div>
  );
}

function Fact({ term, mono, children }: { term: string; mono?: boolean; children: React.ReactNode }) {
  return (
    <>
      <dt className="text-muted-foreground">{term}</dt>
      <dd className={mono ? "min-w-0 font-mono break-all" : "min-w-0"}>{children}</dd>
    </>
  );
}

/** Why nothing is editable here, and how a change is made. */
function Help({ apply }: { apply: string }) {
  return (
    <section
      className="space-y-1.5 rounded-xl border border-dashed p-4 text-xs text-muted-foreground"
      aria-label="How to change"
    >
      <p>
        Keys and URLs live in <span className="font-mono">.env</span>, never in this page: a secret typed into a browser
        would end up in places it should not. After a change of <span className="font-mono">.env</span>:{" "}
        <code className="rounded bg-muted px-1 py-0.5 font-mono text-foreground">{apply}</code> (a plain restart does
        not reload it), then « Test connection ».
      </p>
      <p>
        The self-hosted provider is any OpenAI-compatible server (LM Studio, llama.cpp&apos;s{" "}
        <span className="font-mono">llama-server --jinja</span>, Ollama, vLLM): it needs{" "}
        <span className="font-mono">/chat/completions</span> with tool calls and json_schema output,{" "}
        <span className="font-mono">/models</span> and <span className="font-mono">/embeddings</span>. A server that holds
        one model per process serves the embeddings from a second instance: set{" "}
        <span className="font-mono">EMBEDDINGS_URL</span>. Swapping it changes <span className="font-mono">.env</span>{" "}
        only; <span className="font-mono">.env.example</span> lists the keys.
      </p>
    </section>
  );
}
