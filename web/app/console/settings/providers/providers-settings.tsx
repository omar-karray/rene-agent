"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import {
  api,
  llmApi,
  type CatalogProvider,
  type EmbeddingsView,
  type HealthStatus,
  type KeyOut,
  type KeyState,
  type ProviderCheck,
  type ProviderView,
} from "../../_lib/api";
import { useCanAct } from "../../_components/can-act";
import { QueryError, StatusDot } from "../../_components/status";
import {
  ConnectionResult,
  ErrorLine,
  Fact,
  LLM_KEYS,
  PrivacyMark,
  useRefreshCatalog,
  WriteButton,
} from "../_parts/llm";
import { AddProvider } from "./add-provider";
import { ReplaceKey } from "./replace-key";

/*
 * Settings → Providers (TC.21, ADR-078; ADR-121): where each model runs. The environment's providers (`local`,
 * `mistral`) are edited in `.env` and read-only here; a provider added here (Google AI Studio, another OpenAI-compatible
 * server) keeps its key sealed with `SECRETS_KEY`, never shown again: a key row says « set » or « not set ». Each one
 * says its privacy (third-party: a padlock, every call masked, rule 12), its key, whether it can run, and tests its
 * connection (`GET {base}/models`, no text sent). The embeddings card stays: they are never a cloud API.
 */

export function ProvidersSettings() {
  const catalog = useQuery({ queryKey: LLM_KEYS.providers, queryFn: llmApi.providers });
  // The environment's view (TC.21): its `.env` key names, default and lab models, and the embeddings.
  const env = useQuery({ queryKey: ["console", "providers"], queryFn: api.providers });
  return (
    <div className="space-y-6">
      <div className="space-y-1">
        <h1 className="text-xl font-semibold tracking-tight">Providers</h1>
        <p className="text-sm text-muted-foreground">
          Where each model runs, its key and whether it can run now. The catalog of models is on{" "}
          <Link href="/console/settings/models" className="underline underline-offset-2">
            Models
          </Link>
          ; which model each graph calls, on{" "}
          <Link href="/console/settings/assignments" className="underline underline-offset-2">
            Assignments
          </Link>
          .
        </p>
      </div>
      {catalog.error && <QueryError error={catalog.error} />}
      {catalog.data ? (
        <div className="grid gap-4 lg:grid-cols-2">
          {catalog.data.map((p) => (
            <ProviderCard key={p.id} provider={p} env={env.data?.providers.find((e) => e.id === p.id)} />
          ))}
        </div>
      ) : (
        !catalog.error && <Skeleton className="h-96" />
      )}
      <AddProvider />
      {env.error && <QueryError error={env.error} />}
      {env.data && <EmbeddingsCard embeddings={env.data.embeddings} />}
      <Help apply={env.data?.apply} />
    </div>
  );
}

/** One provider: where it runs, its privacy and key, whether it runs, « Test connection », and its own actions. */
function ProviderCard({ provider: p, env }: { provider: CatalogProvider; env: ProviderView | undefined }) {
  const canAct = useCanAct();
  const refresh = useRefreshCatalog();
  const check = useMutation({ mutationFn: () => llmApi.connection(p.id) });
  const toggle = useMutation({
    mutationFn: () => llmApi.editProvider(p.id, { enabled: !p.enabled }),
    onSettled: refresh,
  });
  return (
    <section className="flex flex-col gap-3 rounded-xl border bg-background p-4" aria-label={p.label}>
      <header className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5">
        <h2 className="font-medium">{p.label}</h2>
        <span className="font-mono text-xs text-muted-foreground">{p.id}</span>
        <span className="text-xs text-muted-foreground">
          · {p.protocol === "mistral" ? "Mistral API" : "OpenAI-compatible"} · {p.source === "env" ? ".env" : "console"}
        </span>
        {!p.enabled && <span className="text-xs text-warn">disabled</span>}
      </header>
      <dl className="grid grid-cols-[8rem_1fr] gap-x-3 gap-y-1 text-xs">
        <Fact term="Base URL" mono>
          {p.base_url ?? "not set"}
        </Fact>
        <Fact term="Privacy">
          <PrivacyMark privacy={p.privacy} masked={p.masked} />
        </Fact>
        <Fact term="Key">
          <KeyLine keyState={p.key} />
        </Fact>
        {env && (
          <>
            <Fact term="Default model" mono>
              {env.model || "not set"}
            </Fact>
            {env.lab_models.length > 0 && (
              <Fact term="Lab models" mono>
                {env.lab_models.join(", ")}
              </Fact>
            )}
          </>
        )}
        <Fact term="In the catalog">
          <Link href="/console/settings/models" className="underline-offset-2 hover:underline">
            {p.models} model{p.models === 1 ? "" : "s"}
          </Link>
        </Fact>
        <Fact term="Concurrency">{p.concurrency} at a time</Fact>
      </dl>
      {env && <KeyRows keys={env.keys} />}
      <p className={p.refusal ? "text-xs text-muted-foreground" : "text-xs text-ok"}>
        {p.refusal ? `Cannot run now: ${p.refusal}` : "Can run"}
      </p>
      <div className="mt-auto flex flex-col items-start gap-2 border-t pt-3">
        <div className="flex flex-wrap items-center gap-2">
          <Button size="sm" variant="outline" onClick={() => check.mutate()} disabled={check.isPending}>
            {check.isPending ? "Testing…" : "Test connection"}
          </Button>
          {p.source === "console" ? (
            <WriteButton canAct={canAct} onClick={() => toggle.mutate()} disabled={toggle.isPending}>
              {p.enabled ? "Disable" : "Enable"}
            </WriteButton>
          ) : (
            <span className="text-xs text-muted-foreground">edited in .env</span>
          )}
        </div>
        {p.source === "console" && <ReplaceKey providerId={p.id} hasKey={p.key.set} />}
        <ErrorLine error={toggle.error} />
        <ErrorLine error={check.error} />
        {check.data && <ConnectionResult result={check.data} />}
      </div>
    </section>
  );
}

/** A key's state, never its value: set where (console, sealed; or which `.env` name), by whom and when (admin). */
function KeyLine({ keyState: k }: { keyState: KeyOut }) {
  if (!k.set) return <span className="text-muted-foreground">not set</span>;
  const where = k.via === "env" ? `in .env${k.env_name ? ` (${k.env_name})` : ""}` : "sealed in the console";
  const who = [k.set_by, k.set_at?.slice(0, 10)].filter(Boolean).join(", ");
  return (
    <span>
      <span className="text-ok">set</span> <span className="text-muted-foreground">{where}</span>
      {who && <span className="text-muted-foreground"> · {who}</span>}
    </span>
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
