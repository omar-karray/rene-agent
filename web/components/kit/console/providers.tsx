"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import Link from "next/link";
import { useState, type ReactNode } from "react";
import { useCanAct } from "@/app/console/_components/can-act";
import { QueryError } from "@/app/console/_components/status";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { llmApi, type CatalogProvider, type KeyOut } from "./api";
import { PAGES } from "./catalog";
import { ActionHint } from "./hint";
import { KeyField } from "./key-field";
import {
  Chip,
  ConfirmDialog,
  ConnectionResult,
  ErrorLine,
  Fact,
  LLM_KEYS,
  PrivacyChip,
  RowMenu,
  SidePanel,
  useRefreshCatalog,
  WriteButton,
} from "./parts";
import { AddProvider, EditProvider, type ProviderPreset } from "./provider-form";
import { COMMON, PROVIDER_FORM, PROVIDERS as W } from "./words";

/*
 * Settings → Providers, the kit's part (ADR-121): where each model runs. One card per provider, its facts on one grid:
 * base URL, key (« set », sealed or named in `.env`, never its value), the host's own facts, its models in the
 * catalog, its concurrency, whether it can run. Its header says its protocol, its source and its privacy (third-party:
 * a padlock, every call masked, rule 12). « Test connection » (`GET {base}/models`, no text sent) answers inline; a
 * console provider's other actions sit behind one « ⋯ »: Edit (a side panel, the same grid as « Add a provider »),
 * Replace key (in the card), Disable, Delete (a dialog; refused while a graph runs on one of its models). An `.env`
 * provider is read-only, with the reason. The host adds facts to a card (`extras`) and sections under the list
 * (`children`).
 */

/** What the host adds to a provider's card: facts after its key, and a block under its facts. */
export type ProviderExtras = { facts?: ReactNode; below?: ReactNode };

type Panel = { kind: "add" } | { kind: "edit"; provider: CatalogProvider } | null;

export function ProvidersPage({
  extras,
  presets,
  children,
}: {
  extras?: (provider: CatalogProvider) => ProviderExtras;
  presets?: readonly ProviderPreset[];
  children?: ReactNode;
}) {
  const canAct = useCanAct();
  const refresh = useRefreshCatalog();
  const catalog = useQuery({ queryKey: LLM_KEYS.providers, queryFn: llmApi.providers });
  const [panel, setPanel] = useState<Panel>(null);
  const [deleting, setDeleting] = useState<CatalogProvider | null>(null);
  const remove = useMutation({
    mutationFn: (id: string) => llmApi.deleteProvider(id),
    onSuccess: () => {
      setDeleting(null);
      return refresh();
    },
  });
  const close = () => setPanel(null);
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
        <WriteButton canAct={canAct} variant="default" onClick={() => setPanel({ kind: "add" })}>
          <Plus aria-hidden /> {PROVIDER_FORM.addTitle}
        </WriteButton>
      </div>
      {catalog.error && <QueryError error={catalog.error} />}
      {catalog.data ? (
        <div className="grid gap-4 lg:grid-cols-2">
          {catalog.data.map((p) => (
            <ProviderCard
              key={p.id}
              provider={p}
              extras={extras?.(p) ?? {}}
              onEdit={() => setPanel({ kind: "edit", provider: p })}
              onDelete={() => {
                remove.reset();
                setDeleting(p);
              }}
            />
          ))}
        </div>
      ) : (
        !catalog.error && <Skeleton className="h-96" />
      )}
      {children}
      <SidePanel
        open={panel !== null}
        onOpenChange={(o) => !o && close()}
        title={panel?.kind === "edit" ? PROVIDER_FORM.editTitle(panel.provider.id) : PROVIDER_FORM.addTitle}
        lead={panel?.kind === "edit" ? PROVIDER_FORM.editLead : PROVIDER_FORM.addLead}
      >
        {panel?.kind === "add" && <AddProvider presets={presets} onDone={close} />}
        {panel?.kind === "edit" && <EditProvider key={panel.provider.id} provider={panel.provider} onDone={close} />}
      </SidePanel>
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

/** One provider: its header's marks, its facts on one grid, « Test connection » and its actions. Exported for tests. */
export function ProviderCard({
  provider: p,
  extras,
  onEdit,
  onDelete,
}: {
  provider: CatalogProvider;
  extras: ProviderExtras;
  onEdit: () => void;
  onDelete: () => void;
}) {
  const canAct = useCanAct();
  const refresh = useRefreshCatalog();
  const [keyOpen, setKeyOpen] = useState(false);
  const check = useMutation({ mutationFn: () => llmApi.connection(p.id) });
  const toggle = useMutation({ mutationFn: () => llmApi.editProvider(p.id, { enabled: !p.enabled }), onSettled: refresh });
  const editable = p.source === "console";
  return (
    <section className="flex flex-col rounded-xl border bg-background" aria-label={p.label}>
      <header className="flex flex-wrap items-center gap-2 border-b px-4 py-3">
        <h2 className="font-medium">{p.label}</h2>
        <span className="font-mono text-xs text-muted-foreground">{p.id}</span>
        <Chip tone="muted">{W.protocol[p.protocol]}</Chip>
        <PrivacyChip masked={p.masked} />
        {!p.enabled && <Chip tone="warn">{COMMON.disabled}</Chip>}
        <div className="ml-auto flex items-center gap-1">
          <ActionHint hint={W.testHint}>
            <Button size="xs" variant="outline" onClick={() => check.mutate()} disabled={check.isPending}>
              {check.isPending ? W.testing : W.test}
            </Button>
          </ActionHint>
          {editable ? (
            <RowMenu
              what={p.id}
              canAct={canAct}
              actions={[
                { label: W.editProvider, onSelect: onEdit, write: true },
                { label: p.key.set ? W.replaceKey : W.setKey, onSelect: () => setKeyOpen(true), write: true },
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
      <div className="flex flex-1 flex-col gap-3 px-4 py-3">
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
        <ErrorLine error={toggle.error} />
        <ErrorLine error={check.error} />
        {check.data && (
          <div className="border-t pt-3">
            <ConnectionResult result={check.data} />
          </div>
        )}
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
