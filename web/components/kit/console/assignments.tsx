"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { ArrowRight, Sparkles } from "lucide-react";
import { useState, type ReactNode } from "react";
import { useCanAct } from "@/app/console/_components/can-act";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { llmApi, type CatalogModel } from "./api";
import { Chip, ErrorLine, LLM_KEYS, VerificationChip, WriteButton } from "./parts";
import { changes, modelOptions, type Choice, type ModelOption, type ProviderOption } from "./views";
import { ASSIGNMENTS as W, COMMON } from "./words";

/*
 * Settings → Assignments, the kit's part (ADR-121): a table, one row per graph of the host: its name and what it does,
 * its needs as chips (what a model's verification must have passed), the model it runs on now, its last run, and
 * « Change ». « Change » opens a modal: step 1 the provider (or the environment default), step 2 one of its models;
 * a model the graph cannot take is greyed with the guard's reason, a model never verified that the guard lets
 * through (an `.env` model) is selectable and marked; a summary says what changes; « Save ». No select in the table.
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
  /** Catalog id (`provider/model`) → why this graph cannot take it; the modal greys those. */
  blocked?: Record<string, string>;
};

/** How the host names a graph and says what it does. */
export type GraphWords = { name: string; does: string };

/** What a graph runs on now, as the table shows it. */
export type CurrentModel = { providerLabel: string; model: string; fromDefault: boolean };

/** What the modal offers a graph: its providers, its choice now, and the environment default's name (null: none). */
export type GraphChoices = { providers: ProviderOption[]; current: Choice; defaultLabel: string | null };

const HEAD = "px-4 py-2 text-left text-[11px] font-medium text-muted-foreground";
const CELL = "px-4 py-3 align-top";

export function AssignmentTable<G extends AssignedGraph>({
  graphs,
  describe,
  current,
  details,
  lastRun,
  choices,
  onSave,
}: {
  graphs: readonly G[];
  describe: (graph: G) => GraphWords;
  current: (graph: G) => CurrentModel;
  /** What the host says under the model (its eval scores). */
  details?: (graph: G) => ReactNode;
  lastRun?: (graph: G) => ReactNode;
  choices: (graph: G) => GraphChoices;
  onSave: (graph: G, choice: Choice) => Promise<unknown>;
}) {
  const canAct = useCanAct();
  const [changing, setChanging] = useState<G | null>(null);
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
                    {details && <div className="mt-1">{details(graph)}</div>}
                  </td>
                  {lastRun && <td className={cn(CELL, "text-muted-foreground")}>{lastRun(graph)}</td>}
                  <td className={cn(CELL, "w-24 text-right")}>
                    <WriteButton canAct={canAct} size="xs" title={W.changeHint(words.name)} onClick={() => setChanging(graph)}>
                      {W.change}
                    </WriteButton>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {changing && (
        <AssignmentDialog
          name={describe(changing).name}
          graph={changing}
          choices={choices(changing)}
          onSave={(choice) => onSave(changing, choice)}
          onClose={() => setChanging(null)}
        />
      )}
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

function AssignmentDialog({
  name,
  graph,
  choices,
  onSave,
  onClose,
}: {
  name: string;
  graph: AssignedGraph;
  choices: GraphChoices;
  onSave: (choice: Choice) => Promise<unknown>;
  onClose: () => void;
}) {
  const catalog = useQuery({ queryKey: LLM_KEYS.models, queryFn: llmApi.models });
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent closeLabel={COMMON.close} className="sm:max-w-xl">
        <AssignmentChoice name={name} graph={graph} choices={choices} catalog={catalog.data ?? []} onSave={onSave} onDone={onClose} />
      </DialogContent>
    </Dialog>
  );
}

const DEFAULT = "";

/**
 * The modal's body: the provider, then the model, a summary of what changes, « Save ». Starts on the graph's choice
 * now. Exported for the render test (a closed dialog draws nothing).
 */
export function AssignmentChoice({
  name,
  graph,
  choices,
  catalog,
  onSave,
  onDone,
}: {
  name: string;
  graph: AssignedGraph;
  choices: GraphChoices;
  catalog: readonly Pick<CatalogModel, "id" | "status" | "verified_at" | "passed">[];
  onSave: (choice: Choice) => Promise<unknown>;
  onDone: () => void;
}) {
  const canAct = useCanAct();
  const { providers, current, defaultLabel } = choices;
  const [provider, setProvider] = useState<string>(current?.provider ?? (defaultLabel ? DEFAULT : (providers[0]?.provider ?? DEFAULT)));
  const [model, setModel] = useState<string | null>(current?.model ?? null);
  const picked = providers.find((p) => p.provider === provider) ?? null;
  const next: Choice = picked ? { provider: picked.provider, model } : null;
  const options = picked ? modelOptions(picked, graph.blocked, catalog) : [];
  const chosen = options.find((o) => (model === null ? o.isDefault : o.model === model));
  const valid = picked === null ? defaultLabel !== null : chosen !== undefined && chosen.why === null;
  const changed = changes(current, next, providers);
  const save = useMutation({ mutationFn: () => onSave(next), onSuccess: onDone });

  const describe = (c: Choice) => {
    if (c === null) return defaultLabel ? W.dialog.defaultOption : COMMON.notSet;
    const p = providers.find((x) => x.provider === c.provider);
    return `${p?.label ?? c.provider} · ${c.model ?? p?.model ?? ""}`;
  };

  return (
    <>
      <DialogHeader>
        <DialogTitle>{W.dialog.title(name)}</DialogTitle>
        <DialogDescription>{W.dialog.lead}</DialogDescription>
      </DialogHeader>
      <section className="space-y-2" aria-label={W.dialog.provider}>
        <h3 className="text-xs font-medium text-muted-foreground">{W.dialog.provider}</h3>
        <div className="grid gap-1.5 sm:grid-cols-2" role="radiogroup" aria-label={W.dialog.provider}>
          {defaultLabel !== null && (
            <OptionCard
              selected={picked === null}
              onSelect={() => {
                setProvider(DEFAULT);
                setModel(null);
              }}
              title={W.dialog.defaultOption}
              note={W.dialog.defaultHint(defaultLabel)}
            />
          )}
          {providers.map((p) => (
            <OptionCard
              key={p.provider}
              selected={provider === p.provider}
              onSelect={() => {
                setProvider(p.provider);
                setModel(null);
              }}
              title={p.label}
              mono={p.provider}
              note={p.refusal}
              muted={p.refusal !== null}
            />
          ))}
        </div>
      </section>
      {picked && (
        <section className="space-y-2" aria-label={W.dialog.model}>
          <h3 className="text-xs font-medium text-muted-foreground">{W.dialog.model}</h3>
          {options.length === 0 ? (
            <p className="text-xs text-muted-foreground">{W.dialog.noModel}</p>
          ) : (
            <ul className="max-h-64 divide-y overflow-y-auto rounded-lg border" role="radiogroup" aria-label={W.dialog.model}>
              {options.map((o) => (
                <ModelChoiceRow
                  key={o.model}
                  option={o}
                  catalog={catalog}
                  provider={picked.provider}
                  selected={chosen?.model === o.model}
                  onSelect={() => setModel(o.isDefault ? null : o.model)}
                />
              ))}
            </ul>
          )}
        </section>
      )}
      <p className="flex flex-wrap items-center gap-1.5 rounded-lg bg-muted/40 px-3 py-2 text-xs" aria-live="polite">
        {changed ? (
          <>
            <span className="font-medium">{W.dialog.summary}</span>
            <span className="font-mono">{describe(current)}</span>
            <ArrowRight className="size-3 text-muted-foreground" aria-hidden />
            <span className="font-mono">{describe(next)}</span>
          </>
        ) : (
          <span className="text-muted-foreground">{W.dialog.unchanged}</span>
        )}
      </p>
      <ErrorLine error={save.error} />
      <DialogFooter>
        <Button size="sm" variant="ghost" onClick={onDone}>
          {COMMON.cancel}
        </Button>
        <WriteButton canAct={canAct} variant="default" disabled={!valid || !changed || save.isPending} onClick={() => save.mutate()}>
          {save.isPending ? W.dialog.saving : W.dialog.save}
        </WriteButton>
      </DialogFooter>
    </>
  );
}

function OptionCard({
  selected,
  onSelect,
  title,
  mono,
  note,
  muted = false,
}: {
  selected: boolean;
  onSelect: () => void;
  title: string;
  mono?: string;
  note?: string | null;
  muted?: boolean;
}) {
  return (
    <button
      type="button"
      role="radio"
      aria-checked={selected}
      onClick={onSelect}
      className={cn(
        "flex flex-col items-start gap-0.5 rounded-lg border px-3 py-2 text-left text-xs transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring/50",
        selected ? "border-ring bg-muted/50" : "hover:bg-muted/30",
        muted && "text-muted-foreground",
      )}
    >
      <span className="font-medium">
        {title} {mono && <span className="font-mono font-normal text-muted-foreground">{mono}</span>}
      </span>
      {note && <span className="text-[11px] text-muted-foreground">{note}</span>}
    </button>
  );
}

/** One model of step 2: selectable, or greyed with the guard's reason; its verification beside it. */
function ModelChoiceRow({
  option: o,
  catalog,
  provider,
  selected,
  onSelect,
}: {
  option: ModelOption;
  catalog: readonly Pick<CatalogModel, "id" | "status" | "verified_at" | "passed">[];
  provider: string;
  selected: boolean;
  onSelect: () => void;
}) {
  const entry = catalog.find((m) => m.id === `${provider}/${o.model}`);
  const blocked = o.why !== null;
  return (
    <li data-model={o.model} data-blocked={blocked || undefined}>
      <button
        type="button"
        role="radio"
        aria-checked={selected}
        aria-disabled={blocked}
        disabled={blocked}
        onClick={onSelect}
        className={cn(
          "flex w-full items-start gap-2.5 px-3 py-2 text-left text-xs outline-none focus-visible:bg-muted/40",
          selected && "bg-muted/50",
          blocked ? "cursor-not-allowed text-muted-foreground" : "hover:bg-muted/30",
        )}
      >
        <span
          className={cn("mt-0.5 size-3 shrink-0 rounded-full border", selected ? "border-4 border-foreground" : "border-muted-foreground/50")}
          aria-hidden
        />
        <span className="flex min-w-0 flex-1 flex-col gap-1">
          <span className="flex flex-wrap items-center gap-1.5">
            <span className="font-mono break-all">{o.model}</span>
            {o.isDefault && <Chip tone="muted">{W.dialog.defaultModel}</Chip>}
            {entry && <VerificationChip model={entry} />}
          </span>
          {o.why && <span className="text-[11px]">{o.why}</span>}
        </span>
      </button>
    </li>
  );
}
