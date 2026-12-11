"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { Lock } from "lucide-react";
import Link from "next/link";
import { Fragment, useState } from "react";
import { useCanAct } from "@/app/console/_components/can-act";
import { QueryError } from "@/app/console/_components/status";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";
import { AddFromProvider } from "./add-from-provider";
import { llmApi, type CatalogModel } from "./api";
import { formatPrice, groupByProvider, modelHref, PAGES, verificationLabel } from "./catalog";
import { ModelEditor } from "./model-editor";
import { ModelFile } from "./model-file";
import { ConfirmDelete, ErrorLine, LLM_KEYS, useRefreshCatalog, WriteButton } from "./parts";
import { COMMON, DEFAULT_HOST_WORDS, MODELS as W, type HostWords } from "./words";

/*
 * Settings → Models, the kit's part (ADR-121): the catalog of models, one row per model a provider serves and the
 * console added. Each says what it can do (capabilities), what it costs per million tokens, whether the product or
 * only the lab may use it (scope), and its last verification: the probe's tool call, tool loop and JSON schema, run on
 * the provider's own client. A graph is only given a model whose verification passed what it needs (Assignments greys
 * the others). Added from a provider's served ids; carried between stacks as a YAML model file. A row is disabled, or
 * deleted once no graph runs on it (confirmed in the row). The host words whom each scope serves (`words`).
 */

export function ModelsPage({ words = DEFAULT_HOST_WORDS }: { words?: HostWords }) {
  const models = useQuery({ queryKey: LLM_KEYS.models, queryFn: llmApi.models });
  const [panel, setPanel] = useState<"add" | "file" | null>(null);
  const canAct = useCanAct();
  return (
    <div className="space-y-6">
      <div className="space-y-1">
        <h1 className="text-xl font-semibold tracking-tight">{W.title}</h1>
        <p className="text-sm text-muted-foreground">
          {W.intro.lead}
          <Link href={PAGES.assignments} className="underline underline-offset-2">
            {W.intro.assignments}
          </Link>
          {W.intro.end}
        </p>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <WriteButton
          canAct={canAct}
          aria-expanded={panel === "add"}
          onClick={() => setPanel(panel === "add" ? null : "add")}
        >
          {W.addFromProvider}
        </WriteButton>
        <Button
          size="sm"
          variant="ghost"
          aria-expanded={panel === "file"}
          onClick={() => setPanel(panel === "file" ? null : "file")}
        >
          {W.modelFile}
        </Button>
      </div>
      {panel === "add" && <AddFromProvider words={words} onDone={() => setPanel(null)} />}
      {panel === "file" && <ModelFile />}
      {models.error && <QueryError error={models.error} />}
      {models.data ? (
        models.data.length === 0 ? (
          <p className="rounded-xl border border-dashed p-4 text-sm text-muted-foreground">{W.empty}</p>
        ) : (
          <CatalogTable models={models.data} words={words} />
        )
      ) : (
        !models.error && <Skeleton className="h-96" />
      )}
    </div>
  );
}

const HEAD = "px-3 py-2 text-left text-[11px] font-medium text-muted-foreground";
const CELL = "px-3 py-2 align-top";

function CatalogTable({ models, words }: { models: CatalogModel[]; words: HostWords }) {
  return (
    <div className="overflow-x-auto rounded-xl border bg-background">
      <table className="w-full text-xs">
        <thead className="border-b">
          <tr>
            <th className={HEAD}>{W.head.model}</th>
            <th className={HEAD}>{W.head.capabilities}</th>
            <th className={cn(HEAD, "text-right")}>{W.head.priceIn}</th>
            <th className={cn(HEAD, "text-right")}>{W.head.priceOut}</th>
            <th className={HEAD}>{W.head.scope}</th>
            <th className={HEAD}>{W.head.verification}</th>
            <th className={HEAD}>
              <span className="sr-only">{W.head.actions}</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {groupByProvider(models).map(([provider, rows]) => (
            <Fragment key={provider}>
              <tr className="border-b bg-muted/30">
                <th colSpan={7} className="px-3 py-1.5 text-left text-xs font-medium">
                  <span className="inline-flex items-center gap-1.5">
                    {rows[0].provider_label}
                    <span className="font-mono font-normal text-muted-foreground">{provider}</span>
                    {rows[0].masked && (
                      <span className="inline-flex items-center gap-0.5 font-normal text-muted-foreground">
                        <Lock className="size-3" aria-hidden /> {W.masked}
                      </span>
                    )}
                  </span>
                </th>
              </tr>
              {rows.map((m) => (
                <ModelRow key={m.id} model={m} words={words} />
              ))}
            </Fragment>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const VERIFICATION_TONE: Record<CatalogModel["status"], string> = {
  passed: "text-ok",
  failed: "text-bad",
  never: "text-muted-foreground",
};

/** What opens under a row's actions: nothing, the editor, or the deletion to confirm. */
type Mode = "idle" | "editing" | "deleting";

/** One model: its row, and under it its editor when open; its deletion confirmed in its actions cell. */
function ModelRow({ model: m, words }: { model: CatalogModel; words: HostWords }) {
  const canAct = useCanAct();
  const refresh = useRefreshCatalog();
  const [mode, setMode] = useState<Mode>("idle");
  const verify = useMutation({ mutationFn: () => llmApi.verify(m.id), onSettled: refresh });
  const toggle = useMutation({
    mutationFn: () => llmApi.editModel(m.id, { enabled: !m.enabled }),
    onSettled: refresh,
  });
  const remove = useMutation({ mutationFn: () => llmApi.deleteModel(m.id), onSuccess: refresh });
  return (
    <>
      <tr className={cn("border-b last:border-b-0", !m.enabled && "text-muted-foreground")}>
        <td className={CELL}>
          <Link href={modelHref(m.id)} className="font-medium underline-offset-2 hover:underline">
            {m.label || m.served_id}
          </Link>
          <span className="block font-mono text-[11px] break-all text-muted-foreground">{m.id}</span>
          {!m.enabled && <span className="text-[11px] text-warn">{COMMON.disabled}</span>}
        </td>
        <td className={CELL}>{m.capabilities.join(" · ") || COMMON.none}</td>
        <td className={cn(CELL, "text-right tabular-nums")}>{formatPrice(m.price_in, m.currency)}</td>
        <td className={cn(CELL, "text-right tabular-nums")}>{formatPrice(m.price_out, m.currency)}</td>
        <td className={CELL}>{m.scope}</td>
        <td className={CELL}>
          <span className={VERIFICATION_TONE[m.status]}>{verificationLabel(m.status, m.verified_at)}</span>
          {m.status !== "never" && (
            <span className="block text-[11px] text-muted-foreground">
              {W.passed(m.passed.join(", ").replaceAll("_", " "))}
            </span>
          )}
        </td>
        <td className={cn(CELL, "text-right")}>
          {mode === "deleting" ? (
            <ConfirmDelete
              question={W.confirmDelete(m.id)}
              size="xs"
              pending={remove.isPending}
              error={remove.error}
              canAct={canAct}
              onConfirm={() => remove.mutate()}
              onCancel={() => setMode("idle")}
            />
          ) : (
            <div className="flex flex-wrap justify-end gap-1">
              <WriteButton
                canAct={canAct}
                size="xs"
                title={W.verifyTitle}
                onClick={() => verify.mutate()}
                disabled={verify.isPending}
              >
                {verify.isPending ? W.verifying : W.verify}
              </WriteButton>
              <WriteButton
                canAct={canAct}
                size="xs"
                variant="ghost"
                aria-expanded={mode === "editing"}
                onClick={() => setMode(mode === "editing" ? "idle" : "editing")}
              >
                {COMMON.edit}
              </WriteButton>
              <WriteButton canAct={canAct} size="xs" variant="ghost" onClick={() => toggle.mutate()} disabled={toggle.isPending}>
                {m.enabled ? COMMON.disable : COMMON.enable}
              </WriteButton>
              <WriteButton
                canAct={canAct}
                size="xs"
                variant="ghost"
                onClick={() => {
                  remove.reset();
                  setMode("deleting");
                }}
              >
                {COMMON.delete}
              </WriteButton>
            </div>
          )}
          <ErrorLine error={verify.error ?? toggle.error} />
        </td>
      </tr>
      {mode === "editing" && (
        <tr className="border-b bg-muted/20">
          <td colSpan={7} className="px-3 py-3">
            <ModelEditor model={m} words={words} onDone={() => setMode("idle")} />
          </td>
        </tr>
      )}
    </>
  );
}
