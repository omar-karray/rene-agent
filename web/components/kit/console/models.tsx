"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { ChevronDown, ChevronRight, Plus, Search } from "lucide-react";
import Link from "next/link";
import { Fragment, useState } from "react";
import { useCanAct } from "@/app/console/_components/can-act";
import { QueryError } from "@/app/console/_components/status";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";
import { AddFromProviderPanel } from "./add-from-provider";
import { llmApi, type CatalogModel } from "./api";
import { formatPrice, modelHref, PAGES } from "./catalog";
import { ModelEditor } from "./model-editor";
import { ModelFile } from "./model-file";
import {
  CapabilityChips,
  Chip,
  ConfirmDialog,
  ErrorLine,
  FIELD,
  KeyChip,
  LLM_KEYS,
  PrivacyChip,
  RowMenu,
  SELECT,
  SidePanel,
  useRefreshCatalog,
  VerificationChip,
  WriteButton,
} from "./parts";
import { catalogGroups, filterModels, NO_FILTER, type CatalogFilter, type CatalogGroup, type VerificationFilter } from "./views";
import { COMMON, DEFAULT_HOST_WORDS, MODEL_FILE, MODELS as W, type HostWords } from "./words";

/*
 * Settings → Models, the kit's part (ADR-121): the catalog, grouped by provider. A group's header says the provider,
 * its privacy and its key state, and folds; a row says the model, its capabilities as chips, its verification (verified
 * with its date, failed with what it did not pass on hover, or never), its price in and out per million tokens, its
 * scope and whether it is enabled. A row's actions sit behind one « ⋯ »: Verify, Edit parameters and price (a side
 * panel), Disable or Enable, Delete (a confirmation dialog). A search and a verification filter on top; « Add from
 * provider » and the model file open side panels. The host words whom each scope serves (`words`).
 */

type Panel = { kind: "add" } | { kind: "file" } | { kind: "edit"; model: CatalogModel } | null;

export function ModelsPage({ words = DEFAULT_HOST_WORDS }: { words?: HostWords }) {
  const canAct = useCanAct();
  const refresh = useRefreshCatalog();
  const models = useQuery({ queryKey: LLM_KEYS.models, queryFn: llmApi.models });
  const providers = useQuery({ queryKey: LLM_KEYS.providers, queryFn: llmApi.providers });
  const [filter, setFilter] = useState<CatalogFilter>(NO_FILTER);
  const [panel, setPanel] = useState<Panel>(null);
  const [deleting, setDeleting] = useState<CatalogModel | null>(null);
  const remove = useMutation({
    mutationFn: (id: string) => llmApi.deleteModel(id),
    onSuccess: () => {
      setDeleting(null);
      return refresh();
    },
  });
  const all = models.data ?? [];
  const shown = filterModels(all, filter);
  return (
    <div className="space-y-5">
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
      <Toolbar
        filter={filter}
        onFilter={setFilter}
        count={W.shown(shown.length, all.length)}
        canAct={canAct}
        onAdd={() => setPanel({ kind: "add" })}
        onFile={() => setPanel({ kind: "file" })}
      />
      {models.error && <QueryError error={models.error} />}
      {models.data ? (
        all.length === 0 ? (
          <Empty>{W.empty}</Empty>
        ) : shown.length === 0 ? (
          <Empty>{W.noMatch}</Empty>
        ) : (
          <CatalogTable
            groups={catalogGroups(shown, providers.data)}
            onEdit={(model) => setPanel({ kind: "edit", model })}
            onDelete={(model) => {
              remove.reset();
              setDeleting(model);
            }}
          />
        )
      ) : (
        !models.error && <Skeleton className="h-96" />
      )}
      <AddFromProviderPanel open={panel?.kind === "add"} onOpenChange={(o) => !o && setPanel(null)} words={words} />
      <SidePanel open={panel?.kind === "file"} onOpenChange={(o) => !o && setPanel(null)} title={MODEL_FILE.title} lead={W.fileLead}>
        <ModelFile />
      </SidePanel>
      <SidePanel
        open={panel?.kind === "edit"}
        onOpenChange={(o) => !o && setPanel(null)}
        title={panel?.kind === "edit" ? W.editTitle(panel.model.id) : W.editParams}
        lead={W.editLead}
      >
        {panel?.kind === "edit" && (
          <ModelEditor key={panel.model.id} model={panel.model} words={words} onDone={() => setPanel(null)} />
        )}
      </SidePanel>
      <ConfirmDialog
        open={deleting !== null}
        onOpenChange={(o) => !o && setDeleting(null)}
        title={W.deleteTitle(deleting?.id ?? "")}
        body={W.deleteBody}
        pending={remove.isPending}
        error={remove.error}
        onConfirm={() => deleting && remove.mutate(deleting.id)}
        onCancel={() => setDeleting(null)}
      />
    </div>
  );
}

function Empty({ children }: { children: string }) {
  return <p className="rounded-xl border border-dashed p-6 text-center text-sm text-muted-foreground">{children}</p>;
}

/** The search, the verification filter, how many are shown, and the page's two actions. */
function Toolbar({
  filter,
  onFilter,
  count,
  canAct,
  onAdd,
  onFile,
}: {
  filter: CatalogFilter;
  onFilter: (filter: CatalogFilter) => void;
  count: string;
  canAct: boolean;
  onAdd: () => void;
  onFile: () => void;
}) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      <div className="relative w-full max-w-72">
        <Search className="pointer-events-none absolute top-1/2 left-2 size-3.5 -translate-y-1/2 text-muted-foreground" aria-hidden />
        <Input
          value={filter.query}
          onChange={(e) => onFilter({ ...filter, query: e.target.value })}
          placeholder={W.search}
          aria-label={W.search}
          className={cn(FIELD, "pl-7")}
        />
      </div>
      <select
        className={SELECT}
        value={filter.status}
        aria-label={W.statusLabel}
        onChange={(e) => onFilter({ ...filter, status: e.target.value as VerificationFilter })}
      >
        {(["all", "passed", "failed", "never"] as const).map((s) => (
          <option key={s} value={s}>
            {W.status[s]}
          </option>
        ))}
      </select>
      <span className="text-xs text-muted-foreground tabular-nums">{count}</span>
      <div className="ml-auto flex gap-2">
        <Button size="sm" variant="ghost" onClick={onFile}>
          {W.modelFile}
        </Button>
        <WriteButton canAct={canAct} variant="default" onClick={onAdd}>
          <Plus aria-hidden /> {W.addFromProvider}
        </WriteButton>
      </div>
    </div>
  );
}

const HEAD = "px-3 py-2 text-left text-[11px] font-medium text-muted-foreground";
const CELL = "px-3 py-2.5 align-middle";
const COLUMNS = 7;

/** The catalog by provider: a folding header per provider, a row per model. Exported for the render test. */
export function CatalogTable({
  groups,
  onEdit,
  onDelete,
}: {
  groups: readonly CatalogGroup[];
  onEdit: (model: CatalogModel) => void;
  onDelete: (model: CatalogModel) => void;
}) {
  const [folded, setFolded] = useState<ReadonlySet<string>>(new Set());
  const fold = (id: string) =>
    setFolded((current) => {
      const next = new Set(current);
      if (!next.delete(id)) next.add(id);
      return next;
    });
  return (
    <div className="overflow-x-auto rounded-xl border bg-background">
      <table className="w-full text-xs">
        <thead className="border-b">
          <tr>
            <th className={HEAD}>{W.head.model}</th>
            <th className={HEAD}>{W.head.capabilities}</th>
            <th className={HEAD}>{W.head.verification}</th>
            <th className={cn(HEAD, "text-right")}>{W.head.price}</th>
            <th className={HEAD}>{W.head.scope}</th>
            <th className={HEAD}>{W.head.enabled}</th>
            <th className={HEAD}>
              <span className="sr-only">{W.head.actions}</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {groups.map((g) => {
            const open = !folded.has(g.provider);
            return (
              <Fragment key={g.provider}>
                <tr className="border-b bg-muted/30" data-group={g.provider}>
                  <th colSpan={COLUMNS} className="px-2 py-1.5 text-left font-normal">
                    <div className="flex flex-wrap items-center gap-2">
                      <Button
                        size="xs"
                        variant="ghost"
                        aria-expanded={open}
                        aria-label={W.toggleGroup(g.label)}
                        onClick={() => fold(g.provider)}
                        className="gap-1.5 px-1.5 text-xs font-medium"
                      >
                        {open ? <ChevronDown aria-hidden /> : <ChevronRight aria-hidden />}
                        {g.label}
                      </Button>
                      <span className="font-mono text-muted-foreground">{g.provider}</span>
                      <PrivacyChip masked={g.masked} />
                      {g.keySet !== null && <KeyChip set={g.keySet} />}
                      {!g.enabled && <Chip tone="warn">{COMMON.disabled}</Chip>}
                      <span className="ml-auto pr-1 text-[11px] text-muted-foreground">{W.group(g.models.length)}</span>
                    </div>
                  </th>
                </tr>
                {open && g.models.map((m) => <ModelRow key={m.id} model={m} onEdit={onEdit} onDelete={onDelete} />)}
              </Fragment>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

/** One model: its facts in a line, its actions behind « ⋯ ». */
function ModelRow({
  model: m,
  onEdit,
  onDelete,
}: {
  model: CatalogModel;
  onEdit: (model: CatalogModel) => void;
  onDelete: (model: CatalogModel) => void;
}) {
  const canAct = useCanAct();
  const refresh = useRefreshCatalog();
  const verify = useMutation({ mutationFn: () => llmApi.verify(m.id), onSettled: refresh });
  const toggle = useMutation({ mutationFn: () => llmApi.editModel(m.id, { enabled: !m.enabled }), onSettled: refresh });
  return (
    <tr className={cn("border-b last:border-b-0 hover:bg-muted/20", !m.enabled && "text-muted-foreground")} data-model={m.id}>
      <td className={CELL}>
        <Link href={modelHref(m.id)} className="font-medium underline-offset-2 hover:underline">
          {m.label || m.served_id}
        </Link>
        <span className="block font-mono text-[11px] break-all text-muted-foreground">{m.id}</span>
      </td>
      <td className={CELL}>
        <CapabilityChips capabilities={m.capabilities} />
      </td>
      <td className={CELL}>
        {verify.isPending ? <Chip tone="muted">{W.verifying}</Chip> : <VerificationChip model={m} />}
        <ErrorLine error={verify.error ?? toggle.error} />
      </td>
      <td className={cn(CELL, "text-right whitespace-nowrap tabular-nums")}>
        {formatPrice(m.price_in, m.currency)} <span className="text-muted-foreground">/</span> {formatPrice(m.price_out, m.currency)}
      </td>
      <td className={CELL}>{m.scope}</td>
      <td className={CELL}>
        <span className={cn("inline-flex items-center gap-1.5", m.enabled ? "text-foreground" : "text-muted-foreground")}>
          <span className={cn("size-1.5 rounded-full", m.enabled ? "bg-ok-dot" : "bg-dot-off")} aria-hidden />
          {m.enabled ? W.on : W.off}
        </span>
      </td>
      <td className={cn(CELL, "w-10 text-right")}>
        <RowMenu
          what={m.id}
          canAct={canAct}
          actions={[
            { label: W.verify, onSelect: () => verify.mutate(), write: true, disabled: verify.isPending },
            { label: W.editParams, onSelect: () => onEdit(m), write: true },
            { label: m.enabled ? COMMON.disable : COMMON.enable, onSelect: () => toggle.mutate(), write: true },
            { label: COMMON.delete, onSelect: () => onDelete(m), write: true, destructive: true },
          ]}
        />
      </td>
    </tr>
  );
}
