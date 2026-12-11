"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import Link from "next/link";
import { useState, type MouseEvent, type ReactNode } from "react";
import { useCanAct } from "@/app/console/_components/can-act";
import { QueryError } from "@/app/console/_components/status";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";
import { AddFromProviderPanel } from "./add-from-provider";
import { llmApi, type CatalogProvider, type KeyOut } from "./api";
import { PAGES, type ProviderPreset } from "./catalog";
import { ActionHint } from "./hint";
import { KeyField } from "./key-field";
import {
  Chip,
  ConfirmDialog,
  ConnectionResult,
  connectionQuery,
  ErrorLine,
  Fact,
  FoldButton,
  LLM_KEYS,
  PrivacyChip,
  RowMenu,
  useRefreshCatalog,
  useToggleSet,
  WriteButton,
} from "./parts";
import { ProviderDialog } from "./provider-form";
import { cardStatus, type CardStatus, type CardTone } from "./views";
import { COMMON, CONNECTION, DEFAULT_HOST_WORDS, MARKS, PROVIDER_FORM, PROVIDERS as W, type HostWords } from "./words";

/*
 * Settings → Providers, the kit's part (ADR-121): where each model runs. One card per provider, folded by default to
 * one line: its label and id, its protocol and privacy (third-party: a padlock, every call masked, rule 12), a status
 * dot with its words (enabled or not, key set or not, the last « Test connection » when one ran this session), and
 * « ⋯ ». Its header (or its chevron) unfolds its facts on one grid: base URL, key (« set », sealed or named in `.env`,
 * never its value), the host's own facts, its models in the catalog, its concurrency, whether it can run; then
 * « Test connection » (`GET {base}/models`, no text sent), whose answer counts what it serves, holds in the catalog and
 * could add, and offers « Add models… »: « Add from provider » opened on this provider, the one place to choose. The
 * page remembers which cards are open for its life only. A console provider's other actions sit behind « ⋯ »: Edit (the
 * same dialog as « Add a provider »), Replace key (in the card), Disable, Delete (a dialog; refused while a graph runs
 * on one of its models). An `.env` provider is read-only, with the reason. The host adds facts to a card (`extras`),
 * sections under the list (`children`), and whom a model's scope serves (`words`).
 */

/** What the host adds to a provider's card: facts after its key, and a block under its facts. */
export type ProviderExtras = { facts?: ReactNode; below?: ReactNode };

export function ProvidersPage({
  extras,
  presets,
  words = DEFAULT_HOST_WORDS,
  children,
}: {
  extras?: (provider: CatalogProvider) => ProviderExtras;
  presets?: readonly ProviderPreset[];
  words?: HostWords;
  children?: ReactNode;
}) {
  const canAct = useCanAct();
  const refresh = useRefreshCatalog();
  const catalog = useQuery({ queryKey: LLM_KEYS.providers, queryFn: llmApi.providers });
  const opened = useToggleSet(); // folded by default
  // the dialog's mode is kept while it closes, so its content does not flip during the fade
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<CatalogProvider | null>(null);
  // « Add models… »: the panel is keyed by each opening, so it starts on that card's provider, nothing ticked
  const [adding, setAdding] = useState({ provider: "", opening: 0 });
  const [addOpen, setAddOpen] = useState(false);
  const [deleting, setDeleting] = useState<CatalogProvider | null>(null);
  const remove = useMutation({
    mutationFn: (id: string) => llmApi.deleteProvider(id),
    onSuccess: () => {
      setDeleting(null);
      return refresh();
    },
  });
  const openForm = (provider: CatalogProvider | null) => {
    setEditing(provider);
    setFormOpen(true);
  };
  return (
    <div className="space-y-6">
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
        <WriteButton canAct={canAct} variant="default" onClick={() => openForm(null)}>
          <Plus aria-hidden /> {PROVIDER_FORM.addTitle}
        </WriteButton>
      </div>
      {catalog.error && <QueryError error={catalog.error} />}
      {catalog.data ? (
        <div className="grid items-start gap-3 lg:grid-cols-2">
          {catalog.data.map((p) => (
            <ProviderCard
              key={p.id}
              provider={p}
              extras={extras?.(p) ?? {}}
              open={opened.has(p.id)}
              onToggle={() => opened.toggle(p.id)}
              onEdit={() => openForm(p)}
              onDelete={() => {
                remove.reset();
                setDeleting(p);
              }}
              onAddModels={() => {
                setAdding((a) => ({ provider: p.id, opening: a.opening + 1 }));
                setAddOpen(true);
              }}
            />
          ))}
        </div>
      ) : (
        !catalog.error && <Skeleton className="h-96" />
      )}
      {children}
      <ProviderDialog open={formOpen} onOpenChange={setFormOpen} editing={editing} presets={presets} />
      <AddFromProviderPanel
        key={adding.opening}
        open={addOpen}
        onOpenChange={setAddOpen}
        initialProvider={adding.provider}
        words={words}
      />
      <ConfirmDialog
        open={deleting !== null}
        onOpenChange={(o) => !o && setDeleting(null)}
        title={W.deleteTitle(deleting?.id ?? "")}
        body={W.deleteBody(deleting?.models ?? 0)}
        pending={remove.isPending}
        error={remove.error}
        onConfirm={() => deleting && remove.mutate(deleting.id)}
        onCancel={() => setDeleting(null)}
      />
    </div>
  );
}

/** A click on the header's own surface, not on one of its controls (the fold, a chip's hint, « ⋯ » and its menu). */
function onHeaderSurface(e: MouseEvent<HTMLElement>): boolean {
  const target = e.target as HTMLElement;
  return !target.closest("button, a, input, select, [role], [tabindex]");
}

/**
 * One provider: folded, its header's line; open, its facts, « Test connection » and its answer. The last answer is the
 * query entry « Add from provider » reads too, so it outlives the fold and shows in the folded line. Exported for tests.
 */
export function ProviderCard({
  provider: p,
  extras,
  open,
  onToggle,
  onEdit,
  onDelete,
  onAddModels,
}: {
  provider: CatalogProvider;
  extras: ProviderExtras;
  open: boolean;
  onToggle: () => void;
  onEdit: () => void;
  onDelete: () => void;
  onAddModels: () => void;
}) {
  const canAct = useCanAct();
  const refresh = useRefreshCatalog();
  const [keyOpen, setKeyOpen] = useState(false);
  const connection = useQuery({ ...connectionQuery(p.id), enabled: false }); // run by the button only
  const toggle = useMutation({ mutationFn: () => llmApi.editProvider(p.id, { enabled: !p.enabled }), onSettled: refresh });
  const editable = p.source === "console";
  const status = cardStatus(p, connection.data?.status ?? null);
  return (
    <section className="flex flex-col rounded-xl border bg-background" aria-label={p.label} data-provider={p.id} data-open={open}>
      <header
        className={cn("flex cursor-pointer flex-wrap items-center gap-x-2 gap-y-1 px-2.5 py-2", open && "border-b")}
        onClick={(e) => onHeaderSurface(e) && onToggle()}
      >
        <FoldButton open={open} label={W.toggleCard(p.label)} onToggle={onToggle} className="text-sm">
          {p.label}
        </FoldButton>
        <span className="font-mono text-xs text-muted-foreground">{p.id}</span>
        <Chip tone="muted">{W.protocol[p.protocol]}</Chip>
        <PrivacyChip masked={p.masked} />
        <StatusLine status={status} />
        <div className="ml-auto flex items-center">
          {editable ? (
            <RowMenu
              what={p.id}
              canAct={canAct}
              actions={[
                { label: W.editProvider, onSelect: onEdit, write: true },
                {
                  label: p.key.set ? W.replaceKey : W.setKey,
                  onSelect: () => {
                    setKeyOpen(true);
                    if (!open) onToggle();
                  },
                  write: true,
                },
                { label: p.enabled ? COMMON.disable : COMMON.enable, onSelect: () => toggle.mutate(), write: true },
                { label: COMMON.delete, onSelect: onDelete, write: true, destructive: true },
              ]}
            />
          ) : (
            <ActionHint hint={W.envReadOnly}>
              <Chip tone="muted" tabIndex={0}>
                {W.source.env}
              </Chip>
            </ActionHint>
          )}
        </div>
      </header>
      <div className="px-4 pb-2 empty:hidden">
        <ErrorLine error={toggle.error} />
      </div>
      {open && (
        <div className="flex flex-col gap-3 px-4 py-3" data-facts>
          <dl className="grid grid-cols-[8rem_minmax(0,1fr)] gap-x-3 gap-y-1.5 text-xs">
            <Fact term={W.facts.baseUrl} mono>
              {p.base_url ?? COMMON.notSet}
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
          {!editable && <p className="text-[11px] text-muted-foreground">{W.envReadOnly}</p>}
          {editable && keyOpen && <KeyField providerId={p.id} onDone={() => setKeyOpen(false)} />}
          <div className="flex flex-col items-start gap-2 border-t pt-3">
            <ActionHint hint={W.testHint}>
              <Button size="xs" variant="outline" onClick={() => connection.refetch()} disabled={connection.isFetching}>
                {connection.isFetching ? W.testing : W.test}
              </Button>
            </ActionHint>
            <ErrorLine error={connection.error} />
            {connection.data && (
              <ConnectionResult
                result={connection.data}
                addModels={
                  p.enabled && (
                    <WriteButton canAct={canAct} size="xs" title={CONNECTION.addModelsHint} onClick={onAddModels}>
                      {CONNECTION.addModels}
                    </WriteButton>
                  )
                }
              />
            )}
          </div>
        </div>
      )}
    </section>
  );
}

const DOT: Record<CardTone, string> = {
  ok: "bg-ok-dot",
  degraded: "bg-warn-dot",
  down: "bg-bad-dot",
  off: "bg-dot-off",
};

/** The folded card's status: a dot and its words (« enabled · key set · last test: ok »). */
function StatusLine({ status: s }: { status: CardStatus }) {
  const words = [
    s.enabled ? W.status.enabled : W.status.disabled,
    s.keySet ? MARKS.keySet : MARKS.noKey,
    s.connection && W.status.lastTest(CONNECTION.status[s.connection]),
  ].filter(Boolean);
  return (
    <span className="inline-flex items-center gap-1.5 text-[11px] text-muted-foreground" data-status={s.tone}>
      <span className={cn("size-1.5 shrink-0 rounded-full", DOT[s.tone])} aria-hidden />
      {words.join(" · ")}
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
      <span className="text-ok">{W.key.set}</span> <span className="text-muted-foreground">{where}</span>
      {who && <span className="text-muted-foreground"> · {who}</span>}
    </span>
  );
}
