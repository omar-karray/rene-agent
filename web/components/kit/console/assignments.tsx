"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { Sparkles } from "lucide-react";
import { useState, type ReactNode } from "react";
import { useCanAct } from "@/app/console/_components/can-act";
import { cn } from "@/lib/utils";
import { llmApi, type CatalogModel } from "./api";
import { modelHref } from "./catalog";
import { RadioRow, SearchField } from "./fields";
import { ModalFrame, ModalShell } from "./modal";
import { UnknownWindow } from "./models";
import { Chip, LLM_KEYS, ServedMark, useCachedConnections, WriteButton } from "./parts";
import {
  DEFAULT_ROW,
  pickerRows,
  servedState,
  windowWarning,
  type Choice,
  type PickerRow,
  type ProviderOption,
  type Served,
} from "./views";
import { ASSIGNMENTS as W, COMMON, DEFAULT_HOST_WORDS, MARKS, type HostWords } from "./words";

/*
 * Settings → Assignments, the kit's part (ADR-121): a table, one row per graph of the host: its name and what it does,
 * its needs as chips (what a model's verification must have passed), the model it runs on now, its last run, and
 * « Change ». « Change » opens the console's modal with a picker (owner, 2026-12-11: « standardised in what it
 * displays »): the step's name and what it does in the lead, a search, then one row per model it may take, each with
 * its provider, whether it is served now and « current » on the one in use; the environment default first, the models
 * the guard refuses last, greyed with why; a model never verified that the guard lets through (an `.env` model) is
 * selectable and marked. One click selects a row; « Use this model » waits while the current one is selected.
 * A graph that fits each call in its model's window (`window`, from the API's needs) is warned under its model when
 * that model's window is unknown (the host words what it then assumes), with a link to the model.
 * The host reads its graphs from its API, words them (`describe`), says what each runs on now (`current`), lists its
 * providers (`choices`) and saves a choice (`onSave`); the kit knows no graph by name.
 */

/** A graph as the assignment table needs it: its id, its needs, and the models it may not take (catalog id → why). */
export type AssignedGraph = {
  graph: string;
  /** It needs a model that passed the tool steps of its verification; absent from an API older than the catalog. */
  tools?: boolean;
  /** It needs a model that passed the JSON step. */
  json_schema?: boolean;
  /** It fits each call in its model's window: a model whose window is unknown is warned about (never greyed). */
  window?: boolean;
  /** Catalog id (`provider/model`) → why this graph cannot take it; the picker greys those. */
  blocked?: Record<string, string>;
};

/** How the host names a graph and says what it does. */
export type GraphWords = { name: string; does: string };

/** What a graph runs on now, as the table shows it; `id`: its catalog id (`provider/model`), for its window. */
export type CurrentModel = { providerLabel: string; model: string; fromDefault: boolean; id?: string };

/** What the picker offers a graph: its providers, its choice now, and the environment default's name (null: none). */
export type GraphChoices = { providers: ProviderOption[]; current: Choice; defaultLabel: string | null };

type Subject = { words: GraphWords; graph: AssignedGraph; choices: GraphChoices; onSave: (choice: Choice) => Promise<unknown> };

const HEAD = "px-4 py-2 text-left text-[11px] font-medium text-muted-foreground";
const CELL = "px-4 py-3 align-top";

export function AssignmentTable<G extends AssignedGraph>({
  graphs,
  words: host = DEFAULT_HOST_WORDS,
  describe,
  current,
  details,
  lastRun,
  choices,
  onSave,
}: {
  graphs: readonly G[];
  words?: HostWords;
  describe: (graph: G) => GraphWords;
  current: (graph: G) => CurrentModel;
  /** What the host says under the model (its eval scores). */
  details?: (graph: G) => ReactNode;
  lastRun?: (graph: G) => ReactNode;
  choices: (graph: G) => GraphChoices;
  onSave: (graph: G, choice: Choice) => Promise<unknown>;
}) {
  const canAct = useCanAct();
  const catalog = useQuery({ queryKey: LLM_KEYS.models, queryFn: llmApi.models });
  // the subject is kept while the modal closes, so its content does not flip during the fade
  const [changing, setChanging] = useState<{ subject: Subject | null; open: boolean }>({ subject: null, open: false });
  return (
    <>
      <div className="overflow-x-auto rounded-xl border bg-background">
        <table className="w-full text-xs">
          <thead className="border-b">
            <tr>
              <th className={HEAD}>{W.head.graph}</th>
              <th className={HEAD}>{W.head.needs}</th>
              <th className={HEAD}>{W.head.model}</th>
              {lastRun && <th className={HEAD}>{W.head.lastRun}</th>}
              <th className={HEAD}>
                <span className="sr-only">{W.head.actions}</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {graphs.map((graph) => {
              const words = describe(graph);
              const now = current(graph);
              return (
                <tr key={graph.graph} className="border-b last:border-b-0" data-graph={graph.graph}>
                  <td className={cn(CELL, "max-w-80")}>
                    <p className="font-medium">
                      {words.name} <span className="font-mono text-[11px] font-normal text-muted-foreground">{graph.graph}</span>
                    </p>
                    <p className="mt-0.5 text-muted-foreground">{words.does}</p>
                  </td>
                  <td className={CELL}>
                    <Needs graph={graph} />
                  </td>
                  <td className={cn(CELL, "min-w-56")}>
                    <ModelMark current={now} />
                    {windowWarning(graph, now.id, catalog.data) && now.id && (
                      <WindowWarning line={host.unknownWindow} href={modelHref(now.id)} />
                    )}
                    {details && <div className="mt-1">{details(graph)}</div>}
                  </td>
                  {lastRun && <td className={cn(CELL, "text-muted-foreground")}>{lastRun(graph)}</td>}
                  <td className={cn(CELL, "w-24 text-right")}>
                    <WriteButton
                      canAct={canAct}
                      size="xs"
                      title={W.changeHint(words.name)}
                      onClick={() =>
                        setChanging({
                          subject: { words, graph, choices: choices(graph), onSave: (choice) => onSave(graph, choice) },
                          open: true,
                        })
                      }
                    >
                      {W.change}
                    </WriteButton>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <AssignmentModal
        open={changing.open}
        onOpenChange={(open) => setChanging((c) => ({ ...c, open }))}
        subject={changing.subject}
      />
    </>
  );
}

/** A graph's needs as chips, and how many models are greyed for it. */
function Needs({ graph }: { graph: AssignedGraph }) {
  if (graph.tools === undefined && graph.json_schema === undefined) return null; // an API older than the catalog
  const needs = [graph.tools && W.tools, graph.json_schema && W.json].filter((n): n is string => !!n);
  const blocked = Object.keys(graph.blocked ?? {}).length;
  return (
    <div className="space-y-1">
      <div className="flex flex-wrap gap-1">
        {needs.length > 0 ? needs.map((n) => <Chip key={n}>{n}</Chip>) : <span className="text-muted-foreground">{W.nothing}</span>}
      </div>
      {blocked > 0 && <p className="text-[11px] text-muted-foreground">{W.greyed(blocked)}</p>}
    </div>
  );
}

/** The model a graph runs on, in the AI violet (a model's mark), and where the choice comes from. */
function ModelMark({ current: c }: { current: CurrentModel }) {
  return (
    <div className="flex flex-wrap items-center gap-1.5">
      <span className="inline-flex h-5 max-w-full min-w-0 items-center gap-1 rounded-full bg-ai-muted px-2 text-[11px] font-medium text-ai ring-1 ring-ai/15 ring-inset">
        <Sparkles className="size-3 shrink-0" aria-hidden />
        <span className="truncate">
          {c.providerLabel} · <span className="font-mono">{c.model || COMMON.notSet}</span>
        </span>
      </span>
      <span className="text-[11px] text-muted-foreground">{c.fromDefault ? W.fromDefault : W.setHere}</span>
    </div>
  );
}

/** The warning under a graph's model when its window is unknown, and a link to set it. */
function WindowWarning({ line, href }: { line: string; href: string }) {
  return (
    <div className="mt-1.5 max-w-96" data-window-warning>
      <UnknownWindow line={line} className="mt-0 text-warn" />
      <Link href={href} className="ml-4 text-[11px] underline underline-offset-2">
        {W.openModel}
      </Link>
    </div>
  );
}

/** « Change »'s modal: the picker for one graph, its catalog and its providers' last « Test » read from the cache. */
function AssignmentModal({
  open,
  onOpenChange,
  subject,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  subject: Subject | null;
}) {
  const catalog = useQuery({ queryKey: LLM_KEYS.models, queryFn: llmApi.models, enabled: open });
  const read = useCachedConnections(subject?.choices.providers.map((p) => p.provider) ?? []);
  return (
    <ModalShell open={open} onOpenChange={onOpenChange} size="md">
      {subject && (
        <AssignmentPicker
          key={subject.graph.graph}
          words={subject.words}
          graph={subject.graph}
          choices={subject.choices}
          catalog={catalog.data ?? []}
          served={(provider, model) => servedState(model, read.get(provider))}
          onSave={subject.onSave}
          onDone={() => onOpenChange(false)}
        />
      )}
    </ModalShell>
  );
}

/**
 * The picker: a search, then one row per model; one click selects a row; « Use this model » waits while the current
 * one is selected. Exported for the render test (a closed modal draws nothing).
 */
export function AssignmentPicker({
  words,
  graph,
  choices,
  catalog,
  served,
  onSave,
  onDone,
}: {
  words: GraphWords;
  graph: AssignedGraph;
  choices: GraphChoices;
  catalog: readonly Pick<CatalogModel, "id" | "status">[];
  served: (provider: string, model: string) => Served | null;
  onSave: (choice: Choice) => Promise<unknown>;
  onDone: () => void;
}) {
  const [query, setQuery] = useState("");
  const all = pickerRows(choices, graph.blocked, catalog);
  const rows = pickerRows(choices, graph.blocked, catalog, query);
  const [selected, setSelected] = useState<string | null>(all.find((r) => r.current)?.key ?? null);
  const pick = all.find((r) => r.key === selected) ?? null;
  const save = useMutation({ mutationFn: () => onSave(pick ? pick.choice : null), onSuccess: onDone });
  const blocked = pick === null ? W.dialog.pick : pick.current ? W.dialog.isCurrent : pick.why;
  return (
    <ModalFrame
      title={W.dialog.title(words.name)}
      lead={W.dialog.lead(words.does)}
      onClose={onDone}
      error={save.error}
      primary={{ label: W.dialog.use, pendingLabel: COMMON.saving, pending: save.isPending, blocked, onSubmit: () => save.mutate() }}
    >
      <SearchField value={query} onChange={setQuery} label={W.dialog.search} autoFocus />
      {all.length === 0 ? (
        <p className="mt-3 text-sm text-muted-foreground">{W.dialog.noModel}</p>
      ) : rows.length === 0 ? (
        <p className="mt-3 text-sm text-muted-foreground">{W.dialog.noMatch}</p>
      ) : (
        <div className="mt-3 space-y-0.5" role="radiogroup" aria-label={W.dialog.models}>
          {rows.map((r) => (
            <PickerRowView
              key={r.key}
              row={r}
              selected={r.key === selected}
              served={r.key === DEFAULT_ROW ? null : served(r.provider, r.model)}
              onSelect={() => setSelected(r.key)}
            />
          ))}
        </div>
      )}
    </ModalFrame>
  );
}

const STATUS_CHIP = {
  failed: { tone: "bad", word: MARKS.failed },
  never: { tone: "warn", word: MARKS.never },
} as const;

/** One row: the model and its provider (or the environment default), its marks on the right, why it is greyed under. */
function PickerRowView({
  row: r,
  selected,
  served,
  onSelect,
}: {
  row: PickerRow;
  selected: boolean;
  served: Served | null;
  onSelect: () => void;
}) {
  const fallback = r.key === DEFAULT_ROW;
  const status = r.status && r.status !== "passed" ? STATUS_CHIP[r.status] : null;
  return (
    <RadioRow
      selected={selected}
      disabled={r.why !== null}
      onSelect={onSelect}
      data-model={fallback ? DEFAULT_ROW : r.model}
      data-current={r.current || undefined}
      data-blocked={r.why !== null || undefined}
    >
      <span className="flex flex-wrap items-center gap-1.5">
        {fallback ? (
          <span className="font-medium">{W.dialog.defaultOption}</span>
        ) : (
          <>
            <span className="font-mono text-xs break-all">{r.model}</span>
            <Chip tone="muted">{r.providerLabel}</Chip>
            {r.isDefault && <Chip tone="muted">{W.dialog.defaultModel}</Chip>}
            {status && <Chip tone={status.tone}>{status.word}</Chip>}
          </>
        )}
        <span className="ml-auto flex items-center gap-2">
          <ServedMark served={served} />
          {r.current && <Chip>{W.dialog.current}</Chip>}
        </span>
      </span>
      {fallback && <span className="text-xs text-muted-foreground">{W.dialog.defaultHint(r.providerLabel)}</span>}
      {r.why && <span className="text-xs">{r.why}</span>}
    </RadioRow>
  );
}
