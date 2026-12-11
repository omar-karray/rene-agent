"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useState, type ReactNode } from "react";
import { useCanAct } from "@/app/console/_components/can-act";
import { QueryError } from "@/app/console/_components/status";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { llmApi, type CatalogProvider, type KeyOut } from "./api";
import { PAGES } from "./catalog";
import { KeyField } from "./key-field";
import { ConfirmDelete, ConnectionResult, ErrorLine, Fact, LLM_KEYS, PrivacyMark, useRefreshCatalog, WriteButton } from "./parts";
import { AddProvider, EditProvider, type ProviderPreset } from "./provider-form";
import { COMMON, PROVIDERS as W } from "./words";

/*
 * Settings → Providers, the kit's part (ADR-121): where each model runs. The environment's providers are edited in
 * `.env` and read-only here, with the reason; a provider added here keeps its key sealed with `SECRETS_KEY`, never
 * shown again: a key row says « set » or « not set ». Each one says its privacy (third-party: a padlock, every call
 * masked, rule 12), its key, whether it can run, and tests its connection (`GET {base}/models`, no text sent). A
 * console provider is edited and deleted in its card (deleted with its models and its key, once no graph runs on
 * them; the confirmation sits in the card). The host adds its own facts to a card (`extras`) and its own sections
 * under the list (`children`).
 */

/** What the host adds to a provider's card: facts after its key, and a block under its facts. */
export type ProviderExtras = { facts?: ReactNode; below?: ReactNode };

export function ProvidersPage({
  extras,
  presets,
  children,
}: {
  extras?: (provider: CatalogProvider) => ProviderExtras;
  presets?: readonly ProviderPreset[];
  children?: ReactNode;
}) {
  const catalog = useQuery({ queryKey: LLM_KEYS.providers, queryFn: llmApi.providers });
  return (
    <div className="space-y-6">
      <div className="space-y-1">
        <h1 className="text-xl font-semibold tracking-tight">{W.title}</h1>
        <p className="text-sm text-muted-foreground">
          {W.intro.lead}
          <Link href={PAGES.models} className="underline underline-offset-2">
            {W.intro.models}
          </Link>
          {W.intro.middle}
          <Link href={PAGES.assignments} className="underline underline-offset-2">
            {W.intro.assignments}
          </Link>
          {W.intro.end}
        </p>
      </div>
      {catalog.error && <QueryError error={catalog.error} />}
      {catalog.data ? (
        <div className="grid gap-4 lg:grid-cols-2">
          {catalog.data.map((p) => (
            <ProviderCard key={p.id} provider={p} extras={extras?.(p) ?? {}} />
          ))}
        </div>
      ) : (
        !catalog.error && <Skeleton className="h-96" />
      )}
      <AddProvider presets={presets} />
      {children}
    </div>
  );
}

/** What a card's footer shows beside its buttons: nothing, the edit form, or the deletion to confirm. */
type Mode = "idle" | "editing" | "deleting";

/** One provider: where it runs, its privacy and key, whether it runs, « Test connection », and its own actions. */
function ProviderCard({ provider: p, extras }: { provider: CatalogProvider; extras: ProviderExtras }) {
  const canAct = useCanAct();
  const refresh = useRefreshCatalog();
  const [mode, setMode] = useState<Mode>("idle");
  const check = useMutation({ mutationFn: () => llmApi.connection(p.id) });
  const toggle = useMutation({
    mutationFn: () => llmApi.editProvider(p.id, { enabled: !p.enabled }),
    onSettled: refresh,
  });
  const remove = useMutation({ mutationFn: () => llmApi.deleteProvider(p.id), onSuccess: refresh });
  const editable = p.source === "console";
  return (
    <section className="flex flex-col gap-3 rounded-xl border bg-background p-4" aria-label={p.label}>
      <header className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5">
        <h2 className="font-medium">{p.label}</h2>
        <span className="font-mono text-xs text-muted-foreground">{p.id}</span>
        <span className="text-xs text-muted-foreground">
          · {W.protocol[p.protocol]} · {W.source[p.source]}
        </span>
        {!p.enabled && <span className="text-xs text-warn">{COMMON.disabled}</span>}
      </header>
      <dl className="grid grid-cols-[8rem_1fr] gap-x-3 gap-y-1 text-xs">
        <Fact term={W.facts.baseUrl} mono>
          {p.base_url ?? COMMON.notSet}
        </Fact>
        <Fact term={W.facts.privacy}>
          <PrivacyMark privacy={p.privacy} masked={p.masked} />
        </Fact>
        <Fact term={W.facts.key}>
          <KeyLine keyState={p.key} />
        </Fact>
        {extras.facts}
        <Fact term={W.facts.inCatalog}>
          <Link href={PAGES.models} className="underline-offset-2 hover:underline">
            {W.models(p.models)}
          </Link>
        </Fact>
        <Fact term={W.facts.concurrency}>{W.atATime(p.concurrency)}</Fact>
      </dl>
      {extras.below}
      <p className={p.refusal ? "text-xs text-muted-foreground" : "text-xs text-ok"}>
        {p.refusal ? W.cannotRun(p.refusal) : W.canRun}
      </p>
      <div className="mt-auto flex flex-col items-start gap-2 border-t pt-3">
        <div className="flex flex-wrap items-center gap-2">
          <Button size="sm" variant="outline" onClick={() => check.mutate()} disabled={check.isPending}>
            {check.isPending ? W.testing : W.test}
          </Button>
          {editable ? (
            <>
              <WriteButton canAct={canAct} onClick={() => toggle.mutate()} disabled={toggle.isPending}>
                {p.enabled ? COMMON.disable : COMMON.enable}
              </WriteButton>
              <WriteButton
                canAct={canAct}
                variant="ghost"
                aria-expanded={mode === "editing"}
                onClick={() => setMode(mode === "editing" ? "idle" : "editing")}
              >
                {COMMON.edit}
              </WriteButton>
              <WriteButton
                canAct={canAct}
                variant="ghost"
                aria-expanded={mode === "deleting"}
                onClick={() => {
                  remove.reset();
                  setMode(mode === "deleting" ? "idle" : "deleting");
                }}
              >
                {COMMON.delete}
              </WriteButton>
            </>
          ) : (
            <span className="text-xs text-muted-foreground">{W.envReadOnly}</span>
          )}
        </div>
        {editable && mode === "editing" && <EditProvider provider={p} onDone={() => setMode("idle")} />}
        {editable && mode === "deleting" && (
          <ConfirmDelete
            question={W.confirmDelete(p.id, p.models)}
            pending={remove.isPending}
            error={remove.error}
            canAct={canAct}
            onConfirm={() => remove.mutate()}
            onCancel={() => setMode("idle")}
          />
        )}
        {editable && <KeyField providerId={p.id} hasKey={p.key.set} />}
        <ErrorLine error={toggle.error} />
        <ErrorLine error={check.error} />
        {check.data && <ConnectionResult result={check.data} />}
      </div>
    </section>
  );
}

/** A key's state, never its value: set where (console, sealed; or which `.env` name), by whom and when (admin). */
function KeyLine({ keyState: k }: { keyState: KeyOut }) {
  if (!k.set) return <span className="text-muted-foreground">{COMMON.notSet}</span>;
  const where = k.via === "env" ? W.key.inEnv(k.env_name) : W.key.sealed;
  const who = [k.set_by, k.set_at?.slice(0, 10)].filter(Boolean).join(", ");
  return (
    <span>
      <span className="text-ok">{W.key.set}</span> <span className="text-muted-foreground">{where}</span>
      {who && <span className="text-muted-foreground"> · {who}</span>}
    </span>
  );
}
