"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useCanAct } from "@/app/console/_components/can-act";
import { QueryError } from "@/app/console/_components/status";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { llmApi, type Scope } from "./api";
import { ConnectionResult, ErrorLine, LLM_KEYS, SELECT, useRefreshCatalog, WriteButton } from "./parts";
import { ADD_FROM_PROVIDER as W, COMMON, CONNECTION, DEFAULT_HOST_WORDS, type HostWords } from "./words";

/*
 * « Add from provider » (ADR-121): pick a provider, read what it serves (`GET …/connection`, no text sent), tick the
 * ids to add (one already in the catalog is marked and cannot be ticked), choose their scope, add them. A model added
 * is never verified: « Verify » on its row runs the probe before any graph may take it.
 */

const MAX_IDS = 50; // the API's bound per request

export function AddFromProvider({ words = DEFAULT_HOST_WORDS, onDone }: { words?: HostWords; onDone: () => void }) {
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
    <section className="space-y-3 rounded-xl border bg-background p-4 text-xs" aria-label={W.title}>
      <header className="flex flex-wrap items-center gap-2">
        <h2 className="text-sm font-medium">{W.title}</h2>
        <select
          className={SELECT}
          value={provider}
          onChange={(e) => {
            setProvider(e.target.value);
            setPicked(new Set());
            add.reset();
          }}
          aria-label={W.provider}
        >
          <option value="">{W.choose}</option>
          {providers.data?.map((p) => (
            <option key={p.id} value={p.id} disabled={!p.enabled}>
              {p.label} ({p.id}){p.enabled ? "" : ` · ${COMMON.disabled}`}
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
            <ul className="max-h-72 space-y-0.5 overflow-y-auto rounded-md border p-2" aria-label={W.servedIds}>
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
                    {s.in_catalog && <span>{CONNECTION.inCatalog}</span>}
                  </label>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-muted-foreground">{W.servesNone}</p>
          )}
          <div className="flex flex-wrap items-center gap-2">
            <label className="flex items-center gap-1">
              {W.scope}
              <select className={SELECT} value={scope} onChange={(e) => setScope(e.target.value as Scope)}>
                <option value="product">{words.scopes.product}</option>
                <option value="lab">{words.scopes.lab}</option>
              </select>
            </label>
            <WriteButton
              canAct={canAct}
              variant="default"
              disabled={picked.size === 0 || picked.size > MAX_IDS || add.isPending}
              title={picked.size > MAX_IDS ? W.atMost(MAX_IDS) : undefined}
              onClick={() => add.mutate()}
            >
              {add.isPending ? W.adding : W.add(picked.size)}
            </WriteButton>
            <Button size="sm" variant="ghost" onClick={onDone}>
              {COMMON.close}
            </Button>
          </div>
          <ErrorLine error={add.error} />
          {add.data && (
            <p className="text-muted-foreground" aria-live="polite">
              {W.added(add.data.added.length, add.data.already.length)}
            </p>
          )}
        </>
      )}
    </section>
  );
}
