"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { AlertTriangle, Plus } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { useCanAct } from "@/app/console/_components/can-act";
import { QueryError } from "@/app/console/_components/status";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";
import { AddModelsModal } from "./add-models";
import { llmApi, type CatalogModel, type CatalogProvider } from "./api";
import { modelHref, PAGES, PROVIDER_PARAM } from "./catalog";
import { SearchField, SELECT } from "./fields";
import { ConfirmModal } from "./modal";
import { ModelEditModal } from "./model-editor";
import {
  Chip,
  ErrorLine,
  LLM_KEYS,
  PageSection,
  ServedMark,
  SetInEnv,
  useConnections,
  useRefreshCatalog,
  VerificationChip,
  WriteButton,
} from "./parts";
import { filterModels, keyParams, servedState, unknownWindow, usesDefaults, type Served } from "./views";
import { COMMON, DEFAULT_HOST_WORDS, MARKS, MODELS as W, PROVIDERS, type HostWords } from "./words";

/*
 * Settings → Models, the kit's part (ADR-121; owner, 2026-12-11): the catalog the graphs choose from, in two sections,
 * Inference and Embeddings, never grouped by provider (the Providers page says where each runs). A row: the model id,
 * a small provider chip, its key parameters (context, max output, capabilities, the parameters sent with each call),
 * one quiet line when its window is unknown (the host words what it then assumes),
 * its verification (with « Verify » until it passed), where it is used (the graphs assigned it, from the host), and
 * whether its provider serves it now (each enabled provider is read on open; « — » while unknown). Its
 * actions, « Edit » and « Remove », open the console's modal. On top: a search, a provider filter that the URL sets
 * (`?provider=local`, a provider card's link), and the one primary « Add models », the shared modal (the model file
 * lives in its « Type it » tab). The Embeddings section lists what the host says, read-only.
 *
 * Reads `useSearchParams`: the host renders it under a `Suspense`.
 */

/** An embedding model as the host lists it (read-only): its id, where it runs, its facts in short. */
export type EmbeddingModel = { id: string; provider: string; details: readonly string[] };

export function ModelsPage({
  words = DEFAULT_HOST_WORDS,
  usedBy = () => [],
  embeddings,
}: {
  words?: HostWords;
  /** The names of the graphs assigned a catalog model, from the host's assignments. */
  usedBy?: (id: string) => readonly string[];
  /** The Embeddings section's models; absent: no such section. */
  embeddings?: readonly EmbeddingModel[];
}) {
  const canAct = useCanAct();
  const refresh = useRefreshCatalog();
  const models = useQuery({ queryKey: LLM_KEYS.models, queryFn: llmApi.models });
  const providers = useQuery({ queryKey: LLM_KEYS.providers, queryFn: llmApi.providers });
  const [provider, setProvider] = useProviderParam();
  const [query, setQuery] = useState("");
  const [adding, setAdding] = useState(false);
  const [editing, setEditing] = useState<{ model: CatalogModel | null; open: boolean }>({ model: null, open: false });
  const [removing, setRemoving] = useState<{ model: CatalogModel | null; open: boolean }>({ model: null, open: false });
  const remove = useMutation({
    mutationFn: (id: string) => llmApi.deleteModel(id),
    onSuccess: () => {
      setRemoving((r) => ({ ...r, open: false }));
      return refresh();
    },
  });
  // Each enabled provider's served list, read on open (shared with the Providers page and « Test »).
  const read = useConnections((providers.data ?? []).filter((p) => p.enabled).map((p) => p.id));
  const all = models.data ?? [];
  const shown = filterModels(all, { query, provider });
  return (
    <div className="space-y-8">
      <div className="space-y-1">
        <h1 className="text-xl font-semibold tracking-tight">{W.title}</h1>
        <p className="max-w-3xl text-sm text-muted-foreground">
          {W.intro.lead}
          <Link href={PAGES.assignments} className="underline underline-offset-2">
            {W.intro.assignments}
          </Link>
          {W.intro.end}
        </p>
      </div>
      <PageSection title={W.sections.inference.title} lead={W.sections.inference.lead} data-section="inference">
        <Toolbar
          query={query}
          onQuery={setQuery}
          provider={provider}
          onProvider={setProvider}
          providers={providers.data ?? []}
          count={W.shown(shown.length, all.length)}
          canAct={canAct}
          onAdd={() => setAdding(true)}
        />
        {models.error && <QueryError error={models.error} />}
        {models.data ? (
          all.length === 0 ? (
            <Empty>{W.empty}</Empty>
          ) : shown.length === 0 ? (
            <Empty>{W.noMatch}</Empty>
          ) : (
            <ModelTable
              models={shown}
              words={words}
              usedBy={usedBy}
              served={(m) => servedState(m.served_id, read.get(m.provider_id)?.data)}
              onEdit={(model) => setEditing({ model, open: true })}
              onRemove={(model) => {
                remove.reset();
                setRemoving({ model, open: true });
              }}
            />
          )
        ) : (
          !models.error && <Skeleton className="h-64" />
        )}
      </PageSection>
      {embeddings && (
        <PageSection title={W.sections.embeddings.title} lead={W.sections.embeddings.lead} data-section="embeddings">
          <EmbeddingTable models={embeddings} />
        </PageSection>
      )}
      <AddModelsModal open={adding} onOpenChange={setAdding} initialProvider={provider} words={words} />
      <ModelEditModal
        model={editing.model}
        open={editing.open}
        onOpenChange={(open) => setEditing((e) => ({ ...e, open }))}
        words={words}
      />
      <ConfirmModal
        open={removing.open}
        onOpenChange={(open) => setRemoving((r) => ({ ...r, open }))}
        title={W.removeTitle(removing.model?.id ?? "")}
        body={W.removeBody}
        action={W.removeAction}
        pendingLabel={W.removing}
        pending={remove.isPending}
        error={remove.error}
        onConfirm={() => removing.model && remove.mutate(removing.model.id)}
      />
    </div>
  );
}

/** The provider filter, kept in the URL (`?provider=local`) so a provider card's link opens the page on it. */
function useProviderParam(): [string, (provider: string) => void] {
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const provider = params?.get(PROVIDER_PARAM) ?? "";
  const set = (next: string) => {
    const search = new URLSearchParams(params?.toString() ?? "");
    if (next === "") search.delete(PROVIDER_PARAM);
    else search.set(PROVIDER_PARAM, next);
    const query = search.toString();
    router.replace(query ? `${pathname}?${query}` : pathname, { scroll: false });
  };
  return [provider, set];
}

function Empty({ children }: { children: string }) {
  return <p className="rounded-xl border border-dashed p-6 text-center text-sm text-muted-foreground">{children}</p>;
}

/** The search, the provider filter, how many are shown, and the page's one primary. */
function Toolbar({
  query,
  onQuery,
  provider,
  onProvider,
  providers,
  count,
  canAct,
  onAdd,
}: {
  query: string;
  onQuery: (query: string) => void;
  provider: string;
  onProvider: (provider: string) => void;
  providers: readonly CatalogProvider[];
  count: string;
  canAct: boolean;
  onAdd: () => void;
}) {
  const known = provider === "" || providers.some((p) => p.id === provider);
  return (
    <div className="flex flex-wrap items-center gap-2">
      <SearchField value={query} onChange={onQuery} label={W.search} className="w-full max-w-72" />
      <select className={SELECT} value={provider} aria-label={W.provider} onChange={(e) => onProvider(e.target.value)}>
        <option value="">{W.allProviders}</option>
        {providers.map((p) => (
          <option key={p.id} value={p.id}>
            {p.label}
          </option>
        ))}
        {!known && <option value={provider}>{provider}</option>}
      </select>
      <span className="text-xs text-muted-foreground tabular-nums">{count}</span>
      <div className="ml-auto">
        <WriteButton canAct={canAct} variant="default" size="default" onClick={onAdd}>
          <Plus aria-hidden /> {W.add}
        </WriteButton>
      </div>
    </div>
  );
}

const HEAD = "px-3 py-2 text-left text-[11px] font-medium text-muted-foreground";
const CELL = "px-3 py-2.5 align-middle";

/**
 * A model's key values in one line: the parameters sent with each call, its limits, then its capabilities as muted
 * words; « defaults » (muted) when nothing is set on the model, so the provider's own apply.
 */
function ParamLine({ model: m }: { model: CatalogModel }) {
  const k = keyParams(m);
  const set = [
    ...k.params.map(([name, value]) => `${name} ${value}`),
    k.context && W.params.context(k.context),
    k.maxOutput && W.params.maxOutput(k.maxOutput),
  ].filter((p): p is string => !!p);
  const capabilities = m.capabilities.map((c) => MARKS.capability[c]);
  return (
    <span className="font-mono text-xs" data-params>
      {usesDefaults(k) ? (
        <span className="font-sans text-muted-foreground" title={W.params.defaultsHint}>
          {W.params.defaults}
        </span>
      ) : (
        set.join(" · ")
      )}
      {capabilities.length > 0 && (
        <span className="font-sans text-muted-foreground"> · {capabilities.join(" · ")}</span>
      )}
    </span>
  );
}

/** The inference catalog, one row per model. Exported for the render test. */
export function ModelTable({
  models,
  words = DEFAULT_HOST_WORDS,
  usedBy,
  served,
  onEdit,
  onRemove,
}: {
  models: readonly CatalogModel[];
  words?: HostWords;
  usedBy: (id: string) => readonly string[];
  served: (model: CatalogModel) => Served | null;
  onEdit: (model: CatalogModel) => void;
  onRemove: (model: CatalogModel) => void;
}) {
  return (
    <div className="overflow-x-auto rounded-xl border bg-background">
      <table className="w-full text-xs">
        <thead className="border-b">
          <tr>
            <th className={HEAD}>{W.head.model}</th>
            <th className={HEAD}>{W.head.params}</th>
            <th className={HEAD}>{W.head.verification}</th>
            <th className={HEAD}>{W.head.usedBy}</th>
            <th className={HEAD}>{W.head.served}</th>
            <th className={HEAD}>
              <span className="sr-only">{W.head.actions}</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {models.map((m) => (
            <ModelRow
              key={m.id}
              model={m}
              unknownWindowLine={words.unknownWindow}
              usedBy={usedBy(m.id)}
              served={served(m)}
              onEdit={onEdit}
              onRemove={onRemove}
            />
          ))}
        </tbody>
      </table>
    </div>
  );
}

function ModelRow({
  model: m,
  unknownWindowLine,
  usedBy,
  served,
  onEdit,
  onRemove,
}: {
  model: CatalogModel;
  unknownWindowLine: string;
  usedBy: readonly string[];
  served: Served | null;
  onEdit: (model: CatalogModel) => void;
  onRemove: (model: CatalogModel) => void;
}) {
  const canAct = useCanAct();
  const refresh = useRefreshCatalog();
  const verify = useMutation({ mutationFn: () => llmApi.verify(m.id), onSettled: refresh });
  return (
    <tr className={cn("border-b last:border-b-0 hover:bg-muted/30", !m.enabled && "text-muted-foreground")} data-model={m.id}>
      <td className={cn(CELL, "max-w-80")}>
        <span className="flex flex-wrap items-center gap-1.5">
          <Link href={modelHref(m.id)} className="font-mono font-medium break-all underline-offset-2 hover:underline">
            {m.served_id}
          </Link>
          <Chip tone="muted" data-provider-chip>
            {m.provider_label}
          </Chip>
          {!m.enabled && <Chip tone="warn">{COMMON.disabled}</Chip>}
        </span>
        {m.label && <span className="mt-0.5 block text-[11px] text-muted-foreground">{m.label}</span>}
      </td>
      <td className={cn(CELL, "max-w-72")}>
        <ParamLine model={m} />
        {unknownWindow(m) && <UnknownWindow line={unknownWindowLine} />}
      </td>
      <td className={CELL}>
        <span className="flex flex-wrap items-center gap-1.5">
          {verify.isPending ? <Chip tone="muted">{W.verifying}</Chip> : <VerificationChip model={m} />}
          {m.status !== "passed" && !verify.isPending && (
            <WriteButton canAct={canAct} size="xs" variant="ghost" title={W.verifyTitle} onClick={() => verify.mutate()}>
              {W.verify}
            </WriteButton>
          )}
        </span>
        <ErrorLine error={verify.error} />
      </td>
      <td className={CELL} data-used-by>
        {usedBy.length > 0 ? usedBy.join(", ") : <span className="text-muted-foreground">{W.notAssigned}</span>}
      </td>
      <td className={CELL}>
        {served === null ? (
          <span className="text-muted-foreground" title={W.servedUnknown}>
            {COMMON.none}
          </span>
        ) : (
          <ServedMark served={served} />
        )}
      </td>
      <td className={cn(CELL, "text-right whitespace-nowrap")}>
        <WriteButton canAct={canAct} size="xs" variant="ghost" onClick={() => onEdit(m)}>
          {W.edit}
        </WriteButton>
        <WriteButton canAct={canAct} size="xs" variant="ghost" className="text-bad hover:text-bad" onClick={() => onRemove(m)}>
          {W.remove}
        </WriteButton>
      </td>
    </tr>
  );
}

/** A chat model with no window known: one quiet line under its parameters, an amber mark before it. */
export function UnknownWindow({ line, className }: { line: string; className?: string }) {
  return (
    <span className={cn("mt-1 flex items-start gap-1 text-[11px] leading-snug text-muted-foreground", className)} data-window-unknown>
      <AlertTriangle className="mt-px size-3 shrink-0 text-warn-dot" aria-hidden />
      <span>{line}</span>
    </span>
  );
}

/** The embedding models, read-only: set in `.env`. */
function EmbeddingTable({ models }: { models: readonly EmbeddingModel[] }) {
  return (
    <div className="overflow-x-auto rounded-xl border bg-background">
      <table className="w-full text-xs">
        <thead className="border-b">
          <tr>
            <th className={HEAD}>{W.head.model}</th>
            <th className={HEAD}>{W.head.params}</th>
            <th className={HEAD}>
              <span className="sr-only">{W.head.actions}</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {models.map((m) => (
            <tr key={m.id} className="border-b last:border-b-0" data-embedding={m.id}>
              <td className={cn(CELL, "max-w-80")}>
                <span className="flex flex-wrap items-center gap-1.5">
                  <span className="font-mono font-medium break-all">{m.id}</span>
                  <Chip tone="muted">{m.provider}</Chip>
                </span>
              </td>
              <td className={CELL}>
                <span className="text-muted-foreground">{m.details.join(" · ") || COMMON.none}</span>
              </td>
              <td className={cn(CELL, "text-right")}>
                <SetInEnv hint={PROVIDERS.envReadOnly} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
