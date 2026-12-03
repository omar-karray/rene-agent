"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ExternalLink, RefreshCw } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";
import { api, type Component, type Layer } from "../_lib/api";
import { displayUrl } from "./published-sites";
import { QueryError, StatusDot } from "./status";

const LAYERS: { id: Layer; title: string; blurb: string }[] = [
  { id: "edge", title: "Edge", blurb: "How requests get in, and what is published outside" },
  { id: "apps", title: "Applications", blurb: "Our two services, plus scheduled flows later" },
  { id: "data", title: "Data", blurb: "Relational + vector store, object storage" },
  { id: "integrations", title: "Integrations", blurb: "The PO's real tools: inbox and backlog" },
  { id: "ai", title: "AI", blurb: "Chat models (switchable at runtime), replay, in-process embeddings" },
];

const PROVIDERS = [
  { id: "local", label: "Local (Mac mini)" },
  { id: "mistral", label: "Mistral" },
  { id: "replay", label: "Replay" },
] as const;

function ComponentCard({ c }: { c: Component }) {
  const planned = c.status === "planned";
  return (
    <Card size="sm" className={cn(planned && "opacity-60")} data-testid={`component-${c.id}`} data-status={c.status}>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <StatusDot status={c.status} />
          <span className="truncate">{c.name}</span>
          {c.version && (
            <Badge variant="secondary" className="ml-auto font-mono text-[11px]">
              {c.version}
            </Badge>
          )}
        </CardTitle>
        <CardDescription>{c.role}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-2">
        <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-xs">
          {c.latency_ms !== null && (
            <>
              <dt className="text-muted-foreground">latency</dt>
              <dd className="font-mono">{c.latency_ms} ms</dd>
            </>
          )}
          {Object.entries(c.details).map(([key, value]) => (
            <div key={key} className="contents">
              <dt className="text-muted-foreground">{key}</dt>
              <dd className={cn("break-words", key === "error" && "text-red-600")}>{value}</dd>
            </div>
          ))}
        </dl>
        {c.url && (
          <a
            href={c.url}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1 text-xs font-medium text-foreground underline-offset-4 hover:underline"
          >
            {displayUrl(c.url)} <ExternalLink className="size-3" />
          </a>
        )}
      </CardContent>
    </Card>
  );
}

function ProviderSwitch({ active }: { active: string }) {
  const queryClient = useQueryClient();
  const mutation = useMutation({
    mutationFn: api.setProvider,
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["overview"] }),
  });
  return (
    <div className="flex flex-col items-start gap-1 md:items-end">
      <div className="flex items-center gap-1 rounded-lg border bg-background p-1" role="group" aria-label="LLM provider">
        {PROVIDERS.map((p) => (
          <Button
            key={p.id}
            size="sm"
            variant={active === p.id ? "default" : "ghost"}
            disabled={mutation.isPending}
            onClick={() => mutation.mutate(p.id)}
          >
            {p.label}
          </Button>
        ))}
      </div>
      {mutation.error && <p className="max-w-md text-xs text-red-600">{mutation.error.message}</p>}
    </div>
  );
}

export function SystemOverview() {
  const query = useQuery({ queryKey: ["overview"], queryFn: api.overview, refetchInterval: 10_000 });

  if (query.error) return <QueryError error={query.error} />;
  if (!query.data) {
    return (
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {Array.from({ length: 8 }, (_, i) => (
          <Skeleton key={i} className="h-36" />
        ))}
      </div>
    );
  }

  const { components, counts, active_llm } = query.data;
  return (
    <div className="space-y-8">
      <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
        <div className="space-y-1">
          <h1 className="text-xl font-semibold tracking-tight">Architecture</h1>
          <p className="text-sm text-muted-foreground">
            Browser → Traefik → copilot-web / copilot-api → Postgres · silo · Mailpit · Plane · LLM. Live, every 10 s.
          </p>
          <div className="flex flex-wrap items-center gap-3 pt-1 text-sm">
            {(["ok", "degraded", "down", "planned"] as const).map((s) => (
              <span key={s} className="inline-flex items-center gap-1.5">
                <StatusDot status={s} /> {counts[s]} {s}
              </span>
            ))}
            <span className="inline-flex items-center gap-1 text-xs text-muted-foreground">
              <RefreshCw className={cn("size-3", query.isFetching && "animate-spin")} />
              {new Date(query.dataUpdatedAt).toLocaleTimeString()}
            </span>
          </div>
        </div>
        <ProviderSwitch active={active_llm} />
      </div>

      {LAYERS.map((layer) => {
        const cards = components.filter((c) => c.layer === layer.id);
        if (cards.length === 0) return null;
        return (
          <section key={layer.id} className="space-y-3">
            <div className="flex items-baseline gap-3">
              <h2 className="text-sm font-semibold tracking-wide uppercase">{layer.title}</h2>
              <p className="text-xs text-muted-foreground">{layer.blurb}</p>
            </div>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {cards.map((c) => (
                <ComponentCard key={c.id} c={c} />
              ))}
            </div>
          </section>
        );
      })}
    </div>
  );
}
