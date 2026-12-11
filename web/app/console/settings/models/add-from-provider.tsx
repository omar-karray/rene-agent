"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { llmApi, type Scope } from "../../_lib/api";
import { useCanAct } from "../../_components/can-act";
import { QueryError } from "../../_components/status";
import { ConnectionResult, ErrorLine, LLM_KEYS, SELECT, useRefreshCatalog, WriteButton } from "../_parts/llm";

/*
 * « Add from provider » (ADR-121): pick a provider, read what it serves (`GET …/connection`, no text sent), tick the
 * ids to add (one already in the catalog is marked and cannot be ticked), choose their scope, add them. A model added
 * is never verified: « Verify » on its row runs the probe before any graph may take it.
 */

const MAX_IDS = 50; // the API's bound per request

export function AddFromProvider({ onDone }: { onDone: () => void }) {
  const canAct = useCanAct();
  const refresh = useRefreshCatalog();
  const providers = useQuery({ queryKey: LLM_KEYS.providers, queryFn: llmApi.providers });
  const [provider, setProvider] = useState("");
  const [picked, setPicked] = useState<ReadonlySet<string>>(new Set());
  const [scope, setScope] = useState<Scope>("product");
  const connection = useQuery({
    queryKey: LLM_KEYS.connection(provider),
    queryFn: () => llmApi.connection(provider),
    enabled: provider !== "",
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

  return (
    <section className="space-y-3 rounded-xl border bg-background p-4 text-xs" aria-label="Add from provider">
      <header className="flex flex-wrap items-center gap-2">
        <h2 className="text-sm font-medium">Add from provider</h2>
        <select
          className={SELECT}
          value={provider}
          onChange={(e) => {
            setProvider(e.target.value);
            setPicked(new Set());
            add.reset();
          }}
          aria-label="Provider"
        >
          <option value="">Choose a provider…</option>
          {providers.data?.map((p) => (
            <option key={p.id} value={p.id} disabled={!p.enabled}>
              {p.label} ({p.id}){p.enabled ? "" : " · disabled"}
            </option>
          ))}
        </select>
      </header>
      {providers.error && <QueryError error={providers.error} />}
      {provider !== "" && connection.isPending && <Skeleton className="h-24" />}
      {connection.error && <QueryError error={connection.error} />}
      {connection.data && (
        <>
          <ConnectionResult result={{ ...connection.data, served: [] }} />
          {connection.data.served.length > 0 ? (
            <ul className="max-h-72 space-y-0.5 overflow-y-auto rounded-md border p-2" aria-label="Served ids">
              {connection.data.served.map((s) => (
                <li key={s.id}>
                  <label className={s.in_catalog ? "flex items-center gap-2 text-muted-foreground" : "flex items-center gap-2"}>
                    <input
                      type="checkbox"
                      className="accent-foreground"
                      checked={s.in_catalog || picked.has(s.id)}
                      disabled={s.in_catalog}
                      onChange={() => toggle(s.id)}
                    />
                    <span className="font-mono break-all">{s.id}</span>
                    {s.in_catalog && <span>in the catalog</span>}
                  </label>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-muted-foreground">It serves no model it lists.</p>
          )}
          <div className="flex flex-wrap items-center gap-2">
            <label className="flex items-center gap-1">
              Scope
              <select className={SELECT} value={scope} onChange={(e) => setScope(e.target.value as Scope)}>
                <option value="product">product: René&apos;s graphs and the lab</option>
                <option value="lab">lab: the generators and the bench only</option>
              </select>
            </label>
            <WriteButton
              canAct={canAct}
              variant="default"
              disabled={picked.size === 0 || picked.size > MAX_IDS || add.isPending}
              title={picked.size > MAX_IDS ? `At most ${MAX_IDS} at a time` : undefined}
              onClick={() => add.mutate()}
            >
              {add.isPending ? "Adding…" : `Add ${picked.size || ""} model${picked.size === 1 ? "" : "s"}`}
            </WriteButton>
            <Button size="sm" variant="ghost" onClick={onDone}>
              Close
            </Button>
          </div>
          <ErrorLine error={add.error} />
          {add.data && (
            <p className="text-muted-foreground" aria-live="polite">
              Added {add.data.added.length}
              {add.data.already.length > 0 && `, ${add.data.already.length} already in the catalog`}. Verify each
              before a graph may take it.
            </p>
          )}
        </>
      )}
    </section>
  );
}
