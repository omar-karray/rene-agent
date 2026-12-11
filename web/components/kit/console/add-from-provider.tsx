"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { Check, Search } from "lucide-react";
import { useState } from "react";
import { useCanAct } from "@/app/console/_components/can-act";
import { QueryError } from "@/app/console/_components/status";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";
import { llmApi, type CatalogProvider, type Scope, type ServedId } from "./api";
import { Chip, ConnectionResult, ErrorLine, FIELD, LLM_KEYS, SELECT, SidePanel, useRefreshCatalog, WriteButton } from "./parts";
import { selectable, servedCounts, servedRows, toggleAll } from "./views";
import { ADD_FROM_PROVIDER as W, COMMON, DEFAULT_HOST_WORDS, type HostWords } from "./words";

/*
 * « Add from provider » (ADR-121), a side panel: pick a provider, it reads what the provider serves (`GET
 * …/connection`, no text sent) and lists every id against the catalog. An id already in the catalog is ticked, greyed
 * and marked « In the catalog », first in the list, so it cannot be mistaken for a new one; a new id has its checkbox.
 * A search narrows the list, « Select all new » ticks what is shown, a scope applies to the batch, « Add N models »
 * adds them. A model added is never verified: « Verify » on its row runs the probe before any graph may take it.
 */

const MAX_IDS = 50; // the API's bound per request

export function AddFromProviderPanel({
  open,
  onOpenChange,
  words = DEFAULT_HOST_WORDS,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  words?: HostWords;
}) {
  const canAct = useCanAct();
  const refresh = useRefreshCatalog();
  const providers = useQuery({ queryKey: LLM_KEYS.providers, queryFn: llmApi.providers, enabled: open });
  const [provider, setProvider] = useState("");
  const [query, setQuery] = useState("");
  const [picked, setPicked] = useState<ReadonlySet<string>>(new Set());
  const [scope, setScope] = useState<Scope>("product");
  const connection = useQuery({
    queryKey: LLM_KEYS.connection(provider),
    queryFn: () => llmApi.connection(provider),
    enabled: open && provider !== "",
    retry: false,
  });
  const add = useMutation({
    mutationFn: () => llmApi.addModels(provider, [...picked], scope),
    onSuccess: () => setPicked(new Set()),
    onSettled: refresh,
  });
  const toggle = (id: string) =>
    setPicked((current) => {
      const next = new Set(current);
      if (!next.delete(id)) next.add(id);
      return next;
    });

  const footer = (
    <div className="flex flex-wrap items-center gap-2 text-xs">
      <label className="flex items-center gap-1.5 text-muted-foreground">
        {W.scope}
        <select className={SELECT} value={scope} onChange={(e) => setScope(e.target.value as Scope)}>
          <option value="product">{words.scopes.product}</option>
          <option value="lab">{words.scopes.lab}</option>
        </select>
      </label>
      <div className="ml-auto flex gap-2">
        <Button size="sm" variant="ghost" onClick={() => onOpenChange(false)}>
          {COMMON.close}
        </Button>
        <WriteButton
          canAct={canAct}
          variant="default"
          disabled={picked.size === 0 || picked.size > MAX_IDS || add.isPending}
          title={picked.size > MAX_IDS ? W.atMost(MAX_IDS) : undefined}
          onClick={() => add.mutate()}
        >
          {add.isPending ? W.adding : W.add(picked.size)}
        </WriteButton>
      </div>
    </div>
  );

  return (
    <SidePanel open={open} onOpenChange={onOpenChange} title={W.title} lead={W.lead} footer={footer}>
      <div className="space-y-4 text-xs">
        <ProviderSelect
          providers={providers.data ?? []}
          value={provider}
          onChange={(id) => {
            setProvider(id);
            setPicked(new Set());
            setQuery("");
            add.reset();
          }}
        />
        {providers.error && <QueryError error={providers.error} />}
        {provider !== "" && connection.isPending && <Skeleton className="h-40" />}
        {connection.error && <QueryError error={connection.error} />}
        {connection.data && (
          <>
            <ConnectionResult result={{ ...connection.data, served: [] }} />
            <ServedPicker
              served={connection.data.served}
              query={query}
              picked={picked}
              onQuery={setQuery}
              onToggle={toggle}
              onToggleAll={(rows) => setPicked(toggleAll(picked, rows))}
            />
          </>
        )}
        <ErrorLine error={add.error} />
        {add.data && (
          <p className="text-muted-foreground" aria-live="polite">
            {W.added(add.data.added.length, add.data.already.length)}
          </p>
        )}
      </div>
    </SidePanel>
  );
}

function ProviderSelect({
  providers,
  value,
  onChange,
}: {
  providers: readonly CatalogProvider[];
  value: string;
  onChange: (id: string) => void;
}) {
  return (
    <label className="flex flex-wrap items-center gap-2">
      <span className="font-medium text-muted-foreground">{W.provider}</span>
      <select className={cn(SELECT, "min-w-56")} value={value} onChange={(e) => onChange(e.target.value)} aria-label={W.provider}>
        <option value="">{W.choose}</option>
        {providers.map((p) => (
          <option key={p.id} value={p.id} disabled={!p.enabled}>
            {p.label} ({p.id}){p.enabled ? "" : ` · ${COMMON.disabled}`}
          </option>
        ))}
      </select>
    </label>
  );
}

/**
 * The served ids against the catalog: the counts, a search, « Select all new », and one row per id. An id in the
 * catalog is ticked, greyed and says so; a new one has its checkbox. Exported for the render test.
 */
export function ServedPicker({
  served,
  query,
  picked,
  onQuery,
  onToggle,
  onToggleAll,
}: {
  served: readonly ServedId[];
  query: string;
  picked: ReadonlySet<string>;
  onQuery: (query: string) => void;
  onToggle: (id: string) => void;
  onToggleAll: (rows: ServedId[]) => void;
}) {
  if (served.length === 0) return <p className="text-muted-foreground">{W.servesNone}</p>;
  const counts = servedCounts(served);
  const rows = servedRows(served, query);
  const fresh = selectable(rows);
  const allPicked = fresh.length > 0 && fresh.every((id) => picked.has(id));
  return (
    <div className="space-y-2">
      <p className="text-muted-foreground tabular-nums">{W.counts(counts.served, counts.inCatalog, counts.added)}</p>
      <div className="flex flex-wrap items-center gap-3">
        <div className="relative min-w-48 flex-1">
          <Search className="pointer-events-none absolute top-1/2 left-2 size-3.5 -translate-y-1/2 text-muted-foreground" aria-hidden />
          <Input
            value={query}
            onChange={(e) => onQuery(e.target.value)}
            placeholder={W.search}
            aria-label={W.search}
            className={cn(FIELD, "pl-7")}
          />
        </div>
        <label className="flex items-center gap-1.5">
          <input
            type="checkbox"
            className="accent-foreground"
            checked={allPicked}
            disabled={fresh.length === 0}
            onChange={() => onToggleAll(rows)}
          />
          {W.selectAll(fresh.length)}
        </label>
      </div>
      {rows.length === 0 ? (
        <p className="text-muted-foreground">{W.noMatch}</p>
      ) : (
        <ul className="divide-y rounded-lg border" aria-label={W.servedIds}>
          {rows.map((s) => (
            <li key={s.id} data-in-catalog={s.in_catalog || undefined}>
              <label
                className={cn(
                  "flex items-center gap-2.5 px-3 py-2",
                  s.in_catalog ? "bg-muted/40 text-muted-foreground" : "cursor-pointer hover:bg-muted/30",
                )}
              >
                <input
                  type="checkbox"
                  className="accent-foreground"
                  checked={s.in_catalog || picked.has(s.id)}
                  disabled={s.in_catalog}
                  onChange={() => onToggle(s.id)}
                />
                <span className="min-w-0 flex-1 font-mono break-all">{s.id}</span>
                {s.in_catalog && (
                  <Chip tone="ok">
                    <Check className="size-3" aria-hidden />
                    {W.inCatalog}
                  </Chip>
                )}
              </label>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
