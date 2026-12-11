"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { AlertTriangle, Plus } from "lucide-react";
import type { ReactNode } from "react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { useCanAct } from "@/app/console/_components/can-act";
import { QueryError } from "@/app/console/_components/status";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";
import { AddModelsModal } from "./add-models";
import { llmApi, type CatalogModel, type CatalogProvider } from "./api";
import { modelHref, PAGES, PROVIDER_PARAM } from "./catalog";
import { SearchField, Select } from "./fields";
import { ConfirmModal } from "./modal";
import { ModelEditModal } from "./model-editor";
import { Chip, ErrorLine, LLM_KEYS, PageSection, SetInEnv, StateMark, useConnections, useRefreshCatalog, VerificationMark, WriteButton } from "./parts";
import { filterModels, isFiltered, keyParams, servedState, unknownWindow, usesDefaults, type Served, type StateFilter } from "./views";
import { COMMON, DEFAULT_HOST_WORDS, MARKS, MODELS as W, PROVIDERS, type HostWords } from "./words";

/*
 * Settings → Models, the kit's part (ADR-121; owner, 2026-12-11; UI models v2, coded from its FigCraft design): the
 * catalog the graphs choose from, in two sections, Inference and Embeddings, never grouped by provider (the Providers
 * page says where each runs). A row, two quiet lines at most: the model id (its label and key parameters under it),
 * its provider (whether it serves the model now under it; each enabled provider is read on open), its scope, its
 * capabilities as words, its verification as a dot and its date (a failure says what it missed), the graphs it is
 * used by, then its actions: « Verify » while it has not passed (the next step), « Edit » and « Remove » on hover or
 * focus, each opening the console's modal. On top, one calm row: a search, the provider (the URL sets it:
 * `?provider=local`, a provider card's link), the verification state, the count with « Clear » when filtered, and the
 * one primary « Add models », the shared modal (the model file lives in its « Type it » tab). An empty catalog shows
 * one sentence and the primary only. A chat model whose window is unknown gets one quiet line under its id (the
 * host words what it then assumes). The Embeddings section lists what the host says, read-only.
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
  const [state, setState] = useState<StateFilter>("");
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
  const filter = { query, provider, state };
  const shown = filterModels(all, filter);
  const clear = () => {
    setQuery("");
    setState("");
    setProvider("");
  };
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
          filters={!models.data || all.length > 0}
          query={query}
          onQuery={setQuery}
          provider={provider}
          onProvider={setProvider}
          providers={providers.data ?? []}
          state={state}
          onState={setState}
          count={models.data ? W.shown(shown.length, all.length) : null}
          onClear={isFiltered(filter) ? clear : null}
          canAct={canAct}
          onAdd={() => setAdding(true)}
        />
        {models.error && <QueryError error={models.error} />}
        {models.data ? (
          all.length === 0 ? (
            <Empty />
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
              onClear={clear}
            />
          )
        ) : (
          !models.error && <LoadingTable />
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

/** An empty catalog: one sentence, and what « Add models » does (the toolbar holds the primary). */
function Empty() {
  return (
    <div className="space-y-1 rounded-xl border border-dashed px-4 py-8 text-center" data-empty>
      <p className="text-sm">{W.empty}</p>
      <p className="text-xs text-muted-foreground">{W.emptyHint}</p>
    </div>
  );
}

/**
 * One calm row: the search, the provider, the verification state, how many are shown (« Clear » when a filter is
 * set), and the page's one primary at the end. An empty catalog keeps the primary only (`filters` false).
 */
function Toolbar({
  filters,
  query,
  onQuery,
  provider,
  onProvider,
  providers,
  state,
  onState,
  count,
  onClear,
  canAct,
  onAdd,
}: {
  filters: boolean;
  query: string;
  onQuery: (query: string) => void;
  provider: string;
  onProvider: (provider: string) => void;
  providers: readonly CatalogProvider[];
  state: StateFilter;
  onState: (state: StateFilter) => void;
  count: string | null;
  onClear: (() => void) | null;
  canAct: boolean;
  onAdd: () => void;
}) {
  const known = provider === "" || providers.some((p) => p.id === provider);
  return (
    <div className="flex flex-wrap items-center gap-2" data-toolbar>
      {filters && (
        <>
          <SearchField value={query} onChange={onQuery} label={W.search} className="w-64" />
          <Select value={provider} aria-label={W.provider} onChange={(e) => onProvider(e.target.value)} className="w-44">
            <option value="">{W.allProviders}</option>
            {providers.map((p) => (
              <option key={p.id} value={p.id}>
                {p.label}
              </option>
            ))}
            {!known && <option value={provider}>{provider}</option>}
          </Select>
          <Select value={state} aria-label={W.state} onChange={(e) => onState(e.target.value as StateFilter)} className="w-38">
            {(Object.keys(W.states) as StateFilter[]).map((s) => (
              <option key={s} value={s}>
                {W.states[s]}
              </option>
            ))}
          </Select>
          {count && <span className="pl-1 text-xs text-muted-foreground tabular-nums">{count}</span>}
          {onClear && (
            <Button size="xs" variant="ghost" onClick={onClear} data-clear>
              {W.clear}
            </Button>
          )}
        </>
      )}
      <div className="ml-auto">
        <WriteButton canAct={canAct} variant="default" size="default" onClick={onAdd}>
          <Plus aria-hidden /> {W.add}
        </WriteButton>
      </div>
    </div>
  );
}

/**
 * The table's columns: the model takes the room left; the others keep their width (the design's grid). Below `xl`
 * the scope and the capabilities step aside (the model's page and « Edit » still say them), so the model keeps room.
 */
const COLUMNS = ["", "w-38", "w-20", "w-40", "w-46", "w-56", "w-48"] as const;
const WIDE_ONLY = new Set([2, 3]);
const WIDE_CELL = "hidden xl:table-cell";
const HEAD = "px-4 py-2 text-left text-[11px] font-medium text-muted-foreground";
const CELL = "px-4 py-3 align-middle";
const SECOND = "mt-0.5 block text-xs text-muted-foreground";

function TableFrame({ heads, children }: { heads: readonly ReactNode[]; children: ReactNode }) {
  return (
    <div className="overflow-x-auto rounded-xl border bg-background">
      <table className="w-full min-w-[46rem] table-fixed text-xs">
        <colgroup>
          {heads.map((_, i) => (
            <col key={i} className={cn(COLUMNS[i], WIDE_ONLY.has(i) && "hidden xl:table-column")} />
          ))}
        </colgroup>
        <thead className="border-b">
          <tr>
            {heads.map((h, i) => (
              <th key={i} className={cn(HEAD, WIDE_ONLY.has(i) && WIDE_CELL)}>
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  );
}

const MODEL_HEADS = [
  W.head.model,
  W.head.provider,
  W.head.scope,
  W.head.capabilities,
  W.head.verification,
  W.head.usedBy,
  <span key="actions" className="sr-only">
    {W.head.actions}
  </span>,
];

/** The catalog while it loads: the head and three quiet rows. */
function LoadingTable() {
  return (
    <TableFrame heads={MODEL_HEADS}>
      {[0, 1, 2].map((i) => (
        <tr key={i} className="border-b last:border-b-0" aria-hidden data-loading>
          <td className={CELL}>
            <Skeleton className="h-2.5 w-52" />
            <Skeleton className="mt-2 h-2 w-36" />
          </td>
          {[24, 12, 28, 32, 40].map((w, j) => (
            <td key={j} className={cn(CELL, WIDE_ONLY.has(j + 1) && WIDE_CELL)}>
              <Skeleton className="h-2.5" style={{ width: `${w * 4}px` }} />
            </td>
          ))}
          <td className={CELL} />
        </tr>
      ))}
    </TableFrame>
  );
}

/**
 * A model's label and key values as its second line: the parameters sent with each call and its limits, in mono;
 * « provider defaults » (muted, sans) when nothing is set on the model.
 */
function ParamLine({ model: m }: { model: CatalogModel }) {
  const k = keyParams(m);
  const set = [
    ...k.params.map(([name, value]) => `${name} ${value}`),
    k.context && W.params.context(k.context),
    k.maxOutput && W.params.maxOutput(k.maxOutput),
  ].filter((p): p is string => !!p);
  return (
    <span className={cn(SECOND, "truncate")} data-params>
      {m.label && <span className="text-foreground/80">{m.label} · </span>}
      {usesDefaults(k) ? <span title={W.params.defaultsHint}>{W.params.defaults}</span> : set.join(" · ")}
    </span>
  );
}

/** Whether the provider serves the model now: read from its served list; « not read » while unknown. */
function ServedLine({ served }: { served: Served | null }) {
  const [tone, words] =
    served === "served" ? (["ok", W.servesIt] as const) : served === "not_served" ? (["off", W.servesNot] as const) : (["idle", W.servedUnread] as const);
  return (
    <span className="mt-1 block" title={served === null ? W.servedUnknown : undefined} data-served={served ?? "unknown"}>
      <StateMark tone={tone} words={[words]} />
    </span>
  );
}

/** The inference catalog, one row per model; a filter that keeps none says so in the table. Exported for the render test. */
export function ModelTable({
  models,
  words = DEFAULT_HOST_WORDS,
  usedBy,
  served,
  onEdit,
  onRemove,
  onClear,
}: {
  models: readonly CatalogModel[];
  words?: HostWords;
  usedBy: (id: string) => readonly string[];
  served: (model: CatalogModel) => Served | null;
  onEdit: (model: CatalogModel) => void;
  onRemove: (model: CatalogModel) => void;
  /** « Clear filters » when no model is shown. */
  onClear?: () => void;
}) {
  return (
    <TableFrame heads={MODEL_HEADS}>
      {models.length === 0 ? (
        <tr data-no-match>
          <td colSpan={MODEL_HEADS.length} className="px-4 py-8 text-center">
            <p className="text-sm">{W.noMatch}</p>
            {onClear && (
              <Button size="xs" variant="outline" className="mt-2" onClick={onClear}>
                {W.clearFilters}
              </Button>
            )}
          </td>
        </tr>
      ) : (
        models.map((m) => (
          <ModelRow
            key={m.id}
            model={m}
            scopeHint={words.scopes[m.scope]}
            unknownWindowLine={words.unknownWindow}
            usedBy={usedBy(m.id)}
            served={served(m)}
            onEdit={onEdit}
            onRemove={onRemove}
          />
        ))
      )}
    </TableFrame>
  );
}

function ModelRow({
  model: m,
  scopeHint,
  unknownWindowLine,
  usedBy,
  served,
  onEdit,
  onRemove,
}: {
  model: CatalogModel;
  scopeHint: string;
  unknownWindowLine: string;
  usedBy: readonly string[];
  served: Served | null;
  onEdit: (model: CatalogModel) => void;
  onRemove: (model: CatalogModel) => void;
}) {
  const canAct = useCanAct();
  const refresh = useRefreshCatalog();
  const verify = useMutation({ mutationFn: () => llmApi.verify(m.id), onSettled: refresh });
  const capabilities = m.capabilities.map((c) => MARKS.capability[c]);
  return (
    <tr
      className={cn("group/row border-b last:border-b-0 hover:bg-muted/50 focus-within:bg-muted/50", !m.enabled && "text-muted-foreground")}
      data-model={m.id}
    >
      <td className={CELL}>
        <span className="flex min-w-0 items-center gap-1.5">
          <Link href={modelHref(m.id)} className="truncate font-mono font-medium underline-offset-2 hover:underline" title={m.id}>
            {m.served_id}
          </Link>
          {!m.enabled && <Chip tone="warn">{COMMON.disabled}</Chip>}
        </span>
        <ParamLine model={m} />
        {unknownWindow(m) && <UnknownWindow line={unknownWindowLine} />}
      </td>
      <td className={CELL}>
        <span className="block truncate" data-provider>
          {m.provider_label}
        </span>
        <ServedLine served={served} />
      </td>
      <td className={cn(CELL, WIDE_CELL)}>
        <span title={scopeHint} data-scope>
          {m.scope}
        </span>
      </td>
      <td className={cn(CELL, WIDE_CELL, "text-muted-foreground")} data-capabilities>
        {capabilities.length > 0 ? capabilities.join(" · ") : W.noCapability}
      </td>
      <td className={CELL}>
        <VerificationMark model={m} />
        <ErrorLine error={verify.error} />
      </td>
      <td className={CELL} data-used-by>
        {usedBy.length > 0 ? usedBy.join(", ") : <span className="text-muted-foreground">{W.notAssigned}</span>}
      </td>
      <td className={cn(CELL, "text-right whitespace-nowrap")}>
        <span className="inline-flex items-center justify-end gap-0.5">
          {verify.isPending ? (
            <span className="px-2 text-muted-foreground">{W.verifying}</span>
          ) : (
            m.status !== "passed" && (
              <WriteButton canAct={canAct} size="xs" variant="ghost" title={W.verifyTitle} onClick={() => verify.mutate()} data-verify>
                {W.verify}
              </WriteButton>
            )
          )}
          {/* At rest the row stays quiet; its actions show on hover and when a control in it has the focus. */}
          <span className="inline-flex gap-0.5 opacity-0 transition-opacity group-hover/row:opacity-100 group-focus-within/row:opacity-100" data-row-actions>
            <WriteButton canAct={canAct} size="xs" variant="ghost" onClick={() => onEdit(m)}>
              {W.edit}
            </WriteButton>
            <WriteButton canAct={canAct} size="xs" variant="destructive" onClick={() => onRemove(m)}>
              {W.remove}
            </WriteButton>
          </span>
        </span>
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
      <table className="w-full table-fixed text-xs">
        <colgroup>
          <col />
          <col className="w-[33rem]" />
          <col className="w-48" />
        </colgroup>
        <thead className="border-b">
          <tr>
            <th className={HEAD}>{W.head.model}</th>
            <th className={HEAD}>{W.head.details}</th>
            <th className={HEAD}>
              <span className="sr-only">{W.head.actions}</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {models.map((m) => (
            <tr key={m.id} className="border-b last:border-b-0" data-embedding={m.id}>
              <td className={CELL}>
                <span className="block truncate font-mono font-medium">{m.id}</span>
                <span className={SECOND}>{m.provider}</span>
              </td>
              <td className={cn(CELL, "truncate text-muted-foreground")}>{m.details.join(" · ") || COMMON.none}</td>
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
