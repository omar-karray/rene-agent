"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { Check } from "lucide-react";
import { useMemo, useState } from "react";
import { QueryError } from "@/app/console/_components/status";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { cn } from "@/lib/utils";
import { llmApi, type CatalogProvider, type Scope, type ServedId } from "./api";
import { formatTokens } from "./catalog";
import { CheckRow, Field, SearchField, Select, TEXTAREA } from "./fields";
import { ModalFrame, ModalShell } from "./modal";
import { ModelFile } from "./model-file";
import { Chip, LLM_KEYS, StateMark, useConnection, useConnections, useRefreshCatalog } from "./parts";
import {
  addTab,
  addTarget,
  cardState,
  selectable,
  servedCounts,
  servedRows,
  toggleAll,
  toggled,
  typedIds,
  type AddTab,
  type Listing,
} from "./views";
import { ADD_MODELS as W, CONNECTION, DEFAULT_HOST_WORDS, MODELS, STATE, type HostWords } from "./words";

/*
 * « Add models » (ADR-121), one `lg` modal shared by a provider's card and the Models page. Left, the enabled
 * providers with their state; right, what the selected one serves: « From the provider » reads its models (`GET
 * …/connection`, no text sent, the same query entry as the card's « Test ») and lists each id against the catalog, an
 * id already there ticked, greyed and marked « in the catalog », first; a search narrows the list, « Select all new »
 * ticks what is shown. « Type it » takes ids typed one per line (a provider that cannot list its models opens there),
 * and holds the model file (the whole catalog as YAML, export and import). The scope applies to the batch; the footer's
 * primary says « Add N models ». A model added is never verified: « Verify » runs the probe before a graph may take it.
 *
 * Opened from a card, that provider is selected; from the Models page, the filter's provider or the first enabled
 * one. A closed modal unmounts its content, so each opening starts fresh, nothing ticked.
 */

const MAX_IDS = 50; // the API's bound per request

export function AddModelsModal({
  open,
  onOpenChange,
  initialProvider = "",
  words = DEFAULT_HOST_WORDS,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** The provider selected when it opens ("": the first enabled one). */
  initialProvider?: string;
  words?: HostWords;
}) {
  return (
    <ModalShell open={open} onOpenChange={onOpenChange} size="lg">
      <AddModels initialProvider={initialProvider} words={words} onClose={() => onOpenChange(false)} />
    </ModalShell>
  );
}

function AddModels({ initialProvider, words, onClose }: { initialProvider: string; words: HostWords; onClose: () => void }) {
  return <AddModelsFrame state={useAddModels(initialProvider, onClose)} words={words} onClose={onClose} />;
}

/** The modal's state: the provider selected, what it serves, the tab, the ids ticked or typed, the scope, the add. */
export function useAddModels(initialProvider: string, onDone: () => void) {
  const refresh = useRefreshCatalog();
  const providers = useQuery({ queryKey: LLM_KEYS.providers, queryFn: llmApi.providers });
  const catalog = useQuery({ queryKey: LLM_KEYS.models, queryFn: llmApi.models });
  const enabled = (providers.data ?? []).filter((p) => p.enabled);
  const [chosen, setChosen] = useState<string | null>(null);
  const provider = chosen ?? addTarget(enabled, initialProvider);
  const connection = useConnection(provider, provider !== "");
  const listing: Listing =
    connection.error || (connection.data && connection.data.status !== "ok") ? "failed" : connection.data ? "listed" : "pending";
  const [chosenTab, setTab] = useState<AddTab | null>(null);
  const tab = addTab(chosenTab, listing);
  const [query, setQuery] = useState("");
  const [picked, setPicked] = useState<ReadonlySet<string>>(new Set());
  const [typed, setTyped] = useState("");
  const [scope, setScope] = useState<Scope>("product");
  const inCatalog = useMemo(
    () => new Set((catalog.data ?? []).filter((m) => m.provider_id === provider).map((m) => m.served_id)),
    [catalog.data, provider],
  );
  const typedSplit = typedIds(typed, inCatalog);
  const ids = tab === "provider" ? [...picked] : typedSplit.fresh;
  const add = useMutation({
    mutationFn: () => llmApi.addModels(provider, ids, scope),
    onSuccess: onDone,
    onSettled: refresh,
  });
  const choose = (id: string) => {
    setChosen(id);
    setPicked(new Set());
    setQuery("");
    setTab(null);
    add.reset();
  };
  return {
    providers,
    enabled,
    provider,
    choose,
    connection,
    listing,
    tab,
    setTab,
    query,
    setQuery,
    picked,
    toggle: (id: string) => setPicked((current) => toggled(current, id)),
    toggleAll: (rows: ServedId[]) => setPicked((current) => toggleAll(current, rows)),
    typed,
    setTyped,
    already: typedSplit.already,
    ids,
    scope,
    setScope,
    add,
  };
}

export type AddState = ReturnType<typeof useAddModels>;

/** Why « Add N models » waits, or null. */
function blockedReason(s: AddState): string | null {
  if (s.provider === "") return s.providers.data ? W.noProvider : W.pickProvider;
  if (s.ids.length === 0) return W.nothing;
  if (s.ids.length > MAX_IDS) return W.atMost(MAX_IDS);
  return null;
}

/** The modal's frame: the providers on the left, the tabs on the right, « Add N models ». Exported for the render test. */
export function AddModelsFrame({ state: s, words, onClose }: { state: AddState; words: HostWords; onClose: () => void }) {
  return (
    <ModalFrame
      title={W.title}
      lead={W.lead}
      onClose={onClose}
      error={s.add.error}
      bodyClassName="flex overflow-hidden p-0"
      primary={{
        label: W.add(s.ids.length),
        pendingLabel: W.adding,
        pending: s.add.isPending,
        blocked: blockedReason(s),
        onSubmit: () => s.add.mutate(),
      }}
    >
      <div className="grid min-h-0 flex-1 grid-rows-[auto_minmax(0,1fr)] border-t sm:grid-cols-[13rem_minmax(0,1fr)] sm:grid-rows-1">
        <ProviderList providers={s.enabled} selected={s.provider} onSelect={s.choose} />
        <Tabs value={s.tab} onValueChange={(v) => s.setTab(v as AddTab)} className="min-h-0 gap-0">
          <div className="flex flex-wrap items-center gap-3 border-b px-4 pt-2">
            <TabsList variant="line" className="h-8">
              <TabsTrigger value="provider" className="text-xs">
                {W.tabs.provider}
              </TabsTrigger>
              <TabsTrigger value="type" className="text-xs">
                {W.tabs.type}
              </TabsTrigger>
            </TabsList>
            <label className="ml-auto flex items-center gap-2 pb-2 text-xs text-muted-foreground">
              {W.scope}
              <Select
                size="compact"
                className="max-w-64"
                title={words.scopeHelp}
                value={s.scope}
                onChange={(e) => s.setScope(e.target.value as Scope)}
              >
                <option value="product">{words.scopes.product}</option>
                <option value="lab">{words.scopes.lab}</option>
              </Select>
            </label>
          </div>
          <TabsContent value="provider" className="min-h-0 overflow-y-auto px-4 py-3">
            <FromProvider state={s} />
          </TabsContent>
          <TabsContent value="type" className="min-h-0 overflow-y-auto px-4 py-3">
            <TypeIt state={s} />
          </TabsContent>
        </Tabs>
      </div>
    </ModalFrame>
  );
}

/** The enabled providers, each with its state; the selected one filled. */
function ProviderList({
  providers,
  selected,
  onSelect,
}: {
  providers: readonly CatalogProvider[];
  selected: string;
  onSelect: (id: string) => void;
}) {
  const read = useConnections(providers.filter((p) => p.enabled).map((p) => p.id)); // read on open, shared with the cards
  return (
    <div className="min-h-0 overflow-y-auto border-b p-2 sm:border-r sm:border-b-0" role="radiogroup" aria-label={W.providers}>
      <p className="px-2 pt-1 pb-2 text-[11px] font-medium text-muted-foreground">{W.providers}</p>
      {providers.map((p) => {
        const on = p.id === selected;
        const state = cardState(p, read.get(p.id)?.status ?? null);
        return (
          <button
            key={p.id}
            type="button"
            role="radio"
            aria-checked={on}
            data-provider={p.id}
            onClick={() => onSelect(p.id)}
            className={cn(
              "flex w-full flex-col items-start gap-0.5 rounded-md px-2.5 py-2 text-left text-sm transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring/25",
              on ? "bg-muted font-medium" : "hover:bg-muted/70",
            )}
          >
            <span className="truncate">{p.label}</span>
            <StateMark tone={state.tone} words={[STATE[state.state]]} className="font-normal" />
          </button>
        );
      })}
    </div>
  );
}

/** « From the provider »: what it serves against the catalog, or why it cannot say. */
function FromProvider({ state: s }: { state: AddState }) {
  if (s.provider === "") return <p className="text-sm text-muted-foreground">{s.providers.data ? W.noProvider : W.pickProvider}</p>;
  if (s.connection.error) return <QueryError error={s.connection.error} />;
  const r = s.connection.data;
  if (!r) {
    return (
      <div className="space-y-2" aria-live="polite">
        <p className="text-xs text-muted-foreground">{W.reading}</p>
        <Skeleton className="h-40" />
      </div>
    );
  }
  if (r.status !== "ok") {
    return <p className="text-sm text-muted-foreground">{W.cannotList(r.detail || CONNECTION.status[r.status])}</p>;
  }
  const counts = servedCounts(r.served);
  return (
    <div className="space-y-3">
      <p className="text-xs text-muted-foreground tabular-nums" data-connection={r.status}>
        {CONNECTION.counts(counts.served, counts.inCatalog, counts.added)}
        {r.latency_ms !== null && ` · ${r.latency_ms} ms`}
      </p>
      <ServedPicker
        served={r.served}
        query={s.query}
        picked={s.picked}
        onQuery={s.setQuery}
        onToggle={s.toggle}
        onToggleAll={s.toggleAll}
      />
    </div>
  );
}

/**
 * The served ids against the catalog: a search, « Select all new », one checkbox row per id. An id in the catalog is
 * ticked, greyed and says so; a new one ticks with its whole row. Exported for the render test.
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
  if (served.length === 0) return <p className="text-sm text-muted-foreground">{W.servesNone}</p>;
  const rows = servedRows(served, query);
  const fresh = selectable(rows);
  const allPicked = fresh.length > 0 && fresh.every((id) => picked.has(id));
  return (
    <div className="space-y-2">
      <SearchField value={query} onChange={onQuery} label={W.search} autoFocus />
      <CheckRow checked={allPicked} disabled={fresh.length === 0} onChange={() => onToggleAll(rows)} className="text-xs">
        {W.selectAll(fresh.length)}
      </CheckRow>
      {rows.length === 0 ? (
        <p className="px-2.5 text-sm text-muted-foreground">{W.noMatch}</p>
      ) : (
        <ul className="space-y-0.5" aria-label={W.servedModels}>
          {rows.map((s) => (
            <li key={s.id} data-in-catalog={s.in_catalog || undefined}>
              <CheckRow
                checked={s.in_catalog || picked.has(s.id)}
                disabled={s.in_catalog}
                onChange={() => onToggle(s.id)}
                aside={
                  s.in_catalog && (
                    <Chip tone="muted">
                      <Check className="size-3" aria-hidden />
                      {W.inCatalog}
                    </Chip>
                  )
                }
              >
                <span className="font-mono text-xs break-all">{s.id}</span>
                {s.context != null && (
                  <span className="ml-2 font-mono text-[11px] text-muted-foreground" title={W.windowHint} data-served-window>
                    {MODELS.params.context(formatTokens(s.context))}
                  </span>
                )}
              </CheckRow>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

/** « Type it »: ids typed one per line for the selected provider, then the model file. */
function TypeIt({ state: s }: { state: AddState }) {
  return (
    <div className="space-y-5">
      {s.listing === "failed" && s.connection.data && (
        <p className="text-xs text-muted-foreground">
          {W.cannotList(s.connection.data.detail || CONNECTION.status[s.connection.data.status])}
        </p>
      )}
      <Field label={W.typeLabel} hint={s.already.length > 0 ? W.typedAlready(s.already.join(", ")) : W.typeHint}>
        {(control) => (
          <textarea
            {...control}
            value={s.typed}
            onChange={(e) => s.setTyped(e.target.value)}
            spellCheck={false}
            disabled={s.provider === ""}
            data-autofocus
            placeholder="vendor/model-name"
            className={TEXTAREA}
          />
        )}
      </Field>
      <section className="space-y-2 border-t pt-4" aria-label={W.fileTitle}>
        <header className="space-y-0.5">
          <h3 className="text-xs font-medium">{W.fileTitle}</h3>
          <p className="text-xs text-muted-foreground">{W.fileLead}</p>
        </header>
        <ModelFile />
      </section>
    </div>
  );
}
