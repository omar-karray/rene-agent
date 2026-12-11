"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { Eye, EyeOff, Plus } from "lucide-react";
import Link from "next/link";
import { useState, type MouseEvent, type ReactNode } from "react";
import { useCanAct } from "@/app/console/_components/can-act";
import { QueryError } from "@/app/console/_components/status";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";
import { AddModelsModal } from "./add-models";
import { llmApi, type CatalogProvider, type Connection, type KeyOut } from "./api";
import { modelsHref, PAGES, type ProviderPreset } from "./catalog";
import { Field, INPUT } from "./fields";
import { ActionHint } from "./hint";
import { ConfirmModal, ModalFrame, ModalShell } from "./modal";
import {
  connectionQuery,
  ErrorLine,
  Fact,
  FoldButton,
  LLM_KEYS,
  PageSection,
  RowMenu,
  SetInEnv,
  StateMark,
  useRefreshCatalog,
  useToggleSet,
  WriteButton,
} from "./parts";
import { ProviderDialog } from "./provider-form";
import { cardState, readStatus, servedCounts, type CardTone } from "./views";
import {
  COMMON,
  CONNECTION,
  DEFAULT_HOST_WORDS,
  KEY_MODAL,
  MARKS,
  PROVIDER_FORM,
  PROVIDERS as W,
  STATE,
  type HostWords,
} from "./words";

/*
 * Settings → Providers, the kit's part (ADR-121; owner, 2026-12-11): two sections, Inference then Embeddings, one card
 * shape in both (`ServiceCard`). Folded, a card is one line: its name and id, its state (a dot and a word: connected,
 * not tested, failing, disabled; its key when it matters), its default model, and its actions (« Test », « Add
 * models… », « ⋯ »). Unfolded, its facts: protocol, privacy, base URL, key (never its value), the host's own facts (the
 * `.env` names it reads), concurrency, the last « Test » (latency and « N served · N in the catalog · N new ») and
 * « N models in the catalog », a link to the Models page filtered on it. No list of model ids in a card.
 *
 * « Add models… » is always there on an enabled provider (no test first): the shared « Add models » modal, on this
 * provider. « Add a provider », « Edit », « Replace key » and « Delete » are modals too. An `.env` provider is read-only:
 * « Set in .env » instead of « ⋯ ». The host gives each card its default model and facts (`extras`), the Embeddings
 * section's cards (`embeddings`, built on `ServiceCard`), what goes under them (`children`), and its words.
 */

/** What the host adds to a provider's card: its default model (null: none set), facts after its key. */
export type ProviderExtras = { defaultModel?: string | null; facts?: ReactNode };

export function ProvidersPage({
  extras,
  presets,
  words = DEFAULT_HOST_WORDS,
  embeddings,
  children,
}: {
  extras?: (provider: CatalogProvider) => ProviderExtras;
  presets?: readonly ProviderPreset[];
  words?: HostWords;
  /** The Embeddings section's cards; absent: no such section. */
  embeddings?: ReactNode;
  children?: ReactNode;
}) {
  const canAct = useCanAct();
  const refresh = useRefreshCatalog();
  const catalog = useQuery({ queryKey: LLM_KEYS.providers, queryFn: llmApi.providers });
  const opened = useToggleSet(); // folded by default
  // a modal's subject is kept while it closes, so its content does not flip during the fade
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<CatalogProvider | null>(null);
  const [adding, setAdding] = useState({ provider: "", open: false });
  const [keyFor, setKeyFor] = useState<{ provider: CatalogProvider | null; open: boolean }>({ provider: null, open: false });
  const [deleting, setDeleting] = useState<{ provider: CatalogProvider | null; open: boolean }>({ provider: null, open: false });
  const remove = useMutation({
    mutationFn: (id: string) => llmApi.deleteProvider(id),
    onSuccess: () => {
      setDeleting((d) => ({ ...d, open: false }));
      return refresh();
    },
  });
  const openForm = (provider: CatalogProvider | null) => {
    setEditing(provider);
    setFormOpen(true);
  };
  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-1">
          <h1 className="text-xl font-semibold tracking-tight">{W.title}</h1>
          <p className="max-w-3xl text-sm text-muted-foreground">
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
        <WriteButton canAct={canAct} variant="default" size="default" onClick={() => openForm(null)}>
          <Plus aria-hidden /> {PROVIDER_FORM.addTitle}
        </WriteButton>
      </div>
      <PageSection title={W.sections.inference.title} lead={W.sections.inference.lead} data-section="inference">
        {catalog.error && <QueryError error={catalog.error} />}
        {catalog.data ? (
          <div className="space-y-2">
            {catalog.data.map((p) => (
              <ProviderCard
                key={p.id}
                provider={p}
                extras={extras?.(p) ?? {}}
                open={opened.has(p.id)}
                onToggle={() => opened.toggle(p.id)}
                onEdit={() => openForm(p)}
                onKey={() => setKeyFor({ provider: p, open: true })}
                onDelete={() => {
                  remove.reset();
                  setDeleting({ provider: p, open: true });
                }}
                onAddModels={() => setAdding({ provider: p.id, open: true })}
              />
            ))}
          </div>
        ) : (
          !catalog.error && <Skeleton className="h-40" />
        )}
      </PageSection>
      {embeddings && (
        <PageSection title={W.sections.embeddings.title} lead={W.sections.embeddings.lead} data-section="embeddings">
          <div className="space-y-2">{embeddings}</div>
        </PageSection>
      )}
      {children}
      <ProviderDialog open={formOpen} onOpenChange={setFormOpen} editing={editing} presets={presets} />
      <AddModelsModal
        open={adding.open}
        onOpenChange={(open) => setAdding((a) => ({ ...a, open }))}
        initialProvider={adding.provider}
        words={words}
      />
      <KeyModal
        open={keyFor.open}
        onOpenChange={(open) => setKeyFor((k) => ({ ...k, open }))}
        provider={keyFor.provider}
      />
      <ConfirmModal
        open={deleting.open}
        onOpenChange={(open) => setDeleting((d) => ({ ...d, open }))}
        title={W.deleteTitle(deleting.provider?.id ?? "")}
        body={W.deleteBody(deleting.provider?.models ?? 0)}
        action={W.deleteAction}
        pendingLabel={W.deleting}
        pending={remove.isPending}
        error={remove.error}
        onConfirm={() => deleting.provider && remove.mutate(deleting.provider.id)}
      />
    </div>
  );
}

/** A click on the header's own surface, not on one of its controls (the fold, a hint, an action, « ⋯ » and its menu). */
function onHeaderSurface(e: MouseEvent<HTMLElement>): boolean {
  const target = e.target as HTMLElement;
  return !target.closest("button, a, input, select, [role], [tabindex]");
}

/**
 * The card shape of both sections: a header line (the name and its id, the state, the default model, the actions)
 * that folds and unfolds the facts below it. Exported for the host's Embeddings cards.
 */
export function ServiceCard({
  name,
  id,
  tone,
  state,
  stateHint = null,
  defaultModel,
  actions,
  open,
  onToggle,
  children,
  ...data
}: {
  name: string;
  /** Its id, muted beside its name. */
  id?: string;
  tone: CardTone;
  /** The state's words (« connected », « key set »). */
  state: readonly string[];
  /** What the state means in full (a failing test's detail), on hover. */
  stateHint?: string | null;
  /** Its default model; null: none set; undefined: the host says nothing. */
  defaultModel?: string | null;
  actions: ReactNode;
  open: boolean;
  onToggle: () => void;
  /** The facts, shown unfolded. */
  children: ReactNode;
} & { [key: `data-${string}`]: string | undefined }) {
  const mark = <StateMark tone={tone} words={state} />;
  return (
    <section className="rounded-xl border bg-background" aria-label={name} data-open={open} {...data}>
      <header
        className="flex cursor-pointer flex-wrap items-center gap-x-4 gap-y-1.5 px-2.5 py-2"
        onClick={(e) => onHeaderSurface(e) && onToggle()}
      >
        <div className="flex min-w-0 items-center gap-1.5 sm:w-64">
          <FoldButton open={open} label={W.toggleCard(name)} onToggle={onToggle} className="min-w-0 text-sm">
            <span className="truncate">{name}</span>
          </FoldButton>
          {id && <span className="truncate font-mono text-xs text-muted-foreground">{id}</span>}
        </div>
        <div className="flex items-center sm:w-44">
          {stateHint ? (
            <ActionHint hint={stateHint}>
              <span tabIndex={0} className="rounded-sm outline-none focus-visible:ring-2 focus-visible:ring-ring/25">
                {mark}
              </span>
            </ActionHint>
          ) : (
            mark
          )}
        </div>
        <div className="flex min-w-0 flex-1 items-baseline gap-1.5 text-xs" data-default-model>
          {defaultModel === undefined ? null : defaultModel ? (
            <>
              <span className="shrink-0 text-muted-foreground">{W.defaultModel}</span>
              <span className="truncate font-mono">{defaultModel}</span>
            </>
          ) : (
            <span className="text-muted-foreground">{W.noDefault}</span>
          )}
        </div>
        <div className="ml-auto flex items-center gap-1.5">{actions}</div>
      </header>
      {open && (
        <div className="border-t px-4 py-3 text-xs" data-facts>
          {children}
        </div>
      )}
    </section>
  );
}

/**
 * One inference provider. Its last « Test » is the query entry « Add models » reads too, so it outlives the fold and
 * shows in the folded line. Exported for the render tests.
 */
export function ProviderCard({
  provider: p,
  extras,
  open,
  onToggle,
  onEdit,
  onKey,
  onDelete,
  onAddModels,
}: {
  provider: CatalogProvider;
  extras: ProviderExtras;
  open: boolean;
  onToggle: () => void;
  onEdit: () => void;
  onKey: () => void;
  onDelete: () => void;
  onAddModels: () => void;
}) {
  const canAct = useCanAct();
  const refresh = useRefreshCatalog();
  // Read on open when enabled (a disabled provider is never read); « Test » reads it again.
  const connection = useQuery({ ...connectionQuery(p.id), enabled: p.enabled });
  const toggle = useMutation({ mutationFn: () => llmApi.editProvider(p.id, { enabled: !p.enabled }), onSettled: refresh });
  const editable = p.source === "console";
  const s = cardState(p, readStatus(connection));
  const latency = p.enabled && connection.data?.latency_ms != null ? CONNECTION.latency(connection.data.latency_ms) : null;
  const words = [STATE[s.state], latency, s.key === "set" ? MARKS.keySet : s.key === "none" ? MARKS.noKey : null].filter(
    (w): w is string => w !== null,
  );
  const failed = connection.data && connection.data.status !== "ok" ? connection.data.detail || CONNECTION.status[connection.data.status] : null;
  return (
    <ServiceCard
      data-provider={p.id}
      name={p.label}
      id={p.id}
      tone={s.tone}
      state={words}
      stateHint={p.refusal ?? failed ?? connection.error?.message ?? null}
      defaultModel={extras.defaultModel}
      open={open}
      onToggle={onToggle}
      actions={
        <>
          <ActionHint hint={W.testHint}>
            <Button
              size="xs"
              variant="ghost"
              onClick={() => connection.refetch()}
              disabled={connection.isFetching || !p.enabled}
            >
              {connection.isFetching ? W.testing : W.test}
            </Button>
          </ActionHint>
          <WriteButton
            canAct={canAct}
            size="xs"
            title={W.addModelsHint}
            why={W.addModelsOff}
            disabled={!p.enabled}
            onClick={onAddModels}
          >
            {W.addModels}
          </WriteButton>
          {editable ? (
            <RowMenu
              what={p.id}
              canAct={canAct}
              actions={[
                { label: W.edit, onSelect: onEdit, write: true },
                { label: p.key.set ? W.replaceKey : W.setKey, onSelect: onKey, write: true },
                { label: p.enabled ? COMMON.disable : COMMON.enable, onSelect: () => toggle.mutate(), write: true },
                { label: COMMON.delete, onSelect: onDelete, write: true, destructive: true },
              ]}
            />
          ) : (
            <SetInEnv hint={W.envReadOnly} />
          )}
        </>
      }
    >
      <ProviderFacts
        provider={p}
        extras={extras}
        connection={connection.data}
        error={connection.error}
        reading={connection.isFetching}
      />
      <ErrorLine error={toggle.error} />
    </ServiceCard>
  );
}

/** An unfolded card's facts: what it is, how it is reached, its last « Test », its models in the catalog. */
function ProviderFacts({
  provider: p,
  extras,
  connection,
  error,
  reading,
}: {
  provider: CatalogProvider;
  extras: ProviderExtras;
  connection: Connection | undefined;
  error: Error | null;
  reading: boolean;
}) {
  return (
    <div className="space-y-2.5">
      <dl className="grid grid-cols-[8rem_minmax(0,1fr)] gap-x-3 gap-y-1.5">
        <Fact term={W.facts.protocol}>{W.protocol[p.protocol]}</Fact>
        <Fact term={W.facts.privacy}>{p.masked ? W.privacy.masked : W.privacy.selfHosted}</Fact>
        <Fact term={W.facts.baseUrl} mono>
          {p.base_url ?? COMMON.notSet}
        </Fact>
        <Fact term={W.facts.key}>
          <KeyLine keyState={p.key} />
        </Fact>
        {extras.facts}
        <Fact term={W.facts.concurrency}>{W.atATime(p.concurrency)}</Fact>
        <Fact term={W.facts.lastTest}>
          <LastTest connection={connection} error={error} reading={reading} enabled={p.enabled} />
        </Fact>
        <Fact term={W.facts.catalog}>
          <Link href={modelsHref(p.id)} className="underline underline-offset-2 hover:text-foreground" data-catalog-link>
            {W.inCatalog(p.models)}
          </Link>
        </Fact>
      </dl>
      {p.refusal && <p className="text-muted-foreground">{W.cannotRun(p.refusal)}</p>}
      {p.source === "env" && <p className="text-muted-foreground">{W.envReadOnly}</p>}
    </div>
  );
}

/** The last read: its status, latency and counts, its detail when it failed; else reading, not read, or disabled. */
function LastTest({
  connection: c,
  error,
  reading,
  enabled,
}: {
  connection: Connection | undefined;
  error: Error | null;
  reading: boolean;
  enabled: boolean;
}) {
  if (!enabled) return <span className="text-muted-foreground">{W.notReadDisabled}</span>;
  if (error) return <span className="text-bad">{error.message}</span>;
  if (!c) return <span className="text-muted-foreground">{reading ? W.reading : W.notTested}</span>;
  const counts = servedCounts(c.served);
  return (
    <span className={cn("tabular-nums", c.status === "ok" ? "text-foreground" : "text-bad")} data-connection={c.status}>
      {CONNECTION.status[c.status]}
      {c.latency_ms !== null && ` · ${CONNECTION.latency(c.latency_ms)}`}
      {c.status === "ok" ? ` · ${CONNECTION.counts(counts.served, counts.inCatalog, counts.added)}` : c.detail && ` · ${c.detail}`}
    </span>
  );
}

/** A key's state, never its value: set where (console, sealed; or which `.env` name), by whom and when (admin). */
function KeyLine({ keyState: k }: { keyState: KeyOut }) {
  if (!k.set) return <span className="text-muted-foreground">{COMMON.notSet}</span>;
  const where = k.via === "env" ? W.key.inEnv(k.env_name) : W.key.sealed;
  const who = [k.set_by, k.set_at?.slice(0, 10)].filter(Boolean).join(", ");
  return (
    <span>
      {W.key.set} <span className="text-muted-foreground">{where}</span>
      {who && <span className="text-muted-foreground"> · {who}</span>}
    </span>
  );
}

/** « Replace key » of a console provider: a small modal; its content unmounts on close, the key with it. */
function KeyModal({
  open,
  onOpenChange,
  provider,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  provider: CatalogProvider | null;
}) {
  return (
    <ModalShell open={open} onOpenChange={onOpenChange} size="sm">
      {provider && <KeyForm provider={provider} onClose={() => onOpenChange(false)} />}
    </ModalShell>
  );
}

/**
 * A password field with show/hide, cleared the moment it is sent; the key goes in the request body only, and the
 * mutation holds no variables, so it never sits in the query cache either.
 */
function KeyForm({ provider: p, onClose }: { provider: CatalogProvider; onClose: () => void }) {
  const refresh = useRefreshCatalog();
  const [key, setKey] = useState("");
  const [shown, setShown] = useState(false);
  const save = useMutation({
    mutationFn: () => {
      const sent = key;
      setKey("");
      return llmApi.setKey(p.id, sent);
    },
    onSuccess: onClose,
    onSettled: refresh,
  });
  return (
    <ModalFrame
      title={p.key.set ? KEY_MODAL.replaceTitle(p.label) : KEY_MODAL.setTitle(p.label)}
      lead={KEY_MODAL.lead}
      onClose={onClose}
      error={save.error}
      primary={{
        label: KEY_MODAL.save,
        pendingLabel: COMMON.saving,
        pending: save.isPending,
        blocked: key === "" ? KEY_MODAL.empty : null,
        onSubmit: () => save.mutate(),
      }}
    >
      <Field label={KEY_MODAL.label}>
        {(control) => (
          <div className="relative">
            <Input
              {...control}
              type={shown ? "text" : "password"}
              autoComplete="off"
              spellCheck={false}
              value={key}
              onChange={(e) => setKey(e.target.value)}
              className={cn(INPUT, "pr-9 font-mono")}
            />
            <Button
              type="button"
              size="icon-xs"
              variant="ghost"
              aria-label={shown ? KEY_MODAL.hide : KEY_MODAL.show}
              aria-pressed={shown}
              onClick={() => setShown((v) => !v)}
              className="absolute top-1/2 right-1.5 -translate-y-1/2 text-muted-foreground"
            >
              {shown ? <EyeOff aria-hidden /> : <Eye aria-hidden />}
            </Button>
          </div>
        )}
      </Field>
    </ModalFrame>
  );
}
