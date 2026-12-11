"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { Lock } from "lucide-react";
import Link from "next/link";
import { Fragment, useState } from "react";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { formatPrice, groupByProvider, modelHref, verificationLabel } from "@/lib/llm-catalog";
import { cn } from "@/lib/utils";
import { llmApi, type CatalogModel } from "../../_lib/api";
import { useCanAct } from "../../_components/can-act";
import { QueryError } from "../../_components/status";
import { ErrorLine, LLM_KEYS, useRefreshCatalog, WriteButton } from "../_parts/llm";
import { AddFromProvider } from "./add-from-provider";
import { ModelEditor } from "./model-editor";
import { ModelFile } from "./model-file";

/*
 * Settings → Models (ADR-121): the catalog of models, one row per model a provider serves and the console added. Each
 * says what it can do (capabilities), what it costs per million tokens, whether the product or only the lab may use it
 * (scope), and its last verification: the probe's tool call, tool loop and JSON schema, run on the provider's own
 * client. A graph is only given a model whose verification passed what it needs (Assignments greys the others). Added
 * from a provider's served ids; carried between stacks as a YAML model file.
 */

export function ModelCatalog() {
  const models = useQuery({ queryKey: LLM_KEYS.models, queryFn: llmApi.models });
  const [panel, setPanel] = useState<"add" | "file" | null>(null);
  const canAct = useCanAct();
  return (
    <div className="space-y-6">
      <div className="space-y-1">
        <h1 className="text-xl font-semibold tracking-tight">Models</h1>
        <p className="text-sm text-muted-foreground">
          The catalog: each model a provider serves that the console may use, its capabilities, price and last
          verification. A graph is given a model once its verification passed what the graph needs (
          <Link href="/console/settings/assignments" className="underline underline-offset-2">
            Assignments
          </Link>
          ).
        </p>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <WriteButton
          canAct={canAct}
          aria-expanded={panel === "add"}
          onClick={() => setPanel(panel === "add" ? null : "add")}
        >
          Add from provider
        </WriteButton>
        <Button
          size="sm"
          variant="ghost"
          aria-expanded={panel === "file"}
          onClick={() => setPanel(panel === "file" ? null : "file")}
        >
          Model file
        </Button>
      </div>
      {panel === "add" && <AddFromProvider onDone={() => setPanel(null)} />}
      {panel === "file" && <ModelFile />}
      {models.error && <QueryError error={models.error} />}
      {models.data ? (
        models.data.length === 0 ? (
          <p className="rounded-xl border border-dashed p-4 text-sm text-muted-foreground">
            No model in the catalog yet: « Add from provider » lists what a provider serves.
          </p>
        ) : (
          <CatalogTable models={models.data} />
        )
      ) : (
        !models.error && <Skeleton className="h-96" />
      )}
    </div>
  );
}

const HEAD = "px-3 py-2 text-left text-[11px] font-medium text-muted-foreground";
const CELL = "px-3 py-2 align-top";

function CatalogTable({ models }: { models: CatalogModel[] }) {
  return (
    <div className="overflow-x-auto rounded-xl border bg-background">
      <table className="w-full text-xs">
        <thead className="border-b">
          <tr>
            <th className={HEAD}>Model</th>
            <th className={HEAD}>Capabilities</th>
            <th className={cn(HEAD, "text-right")}>In / M tokens</th>
            <th className={cn(HEAD, "text-right")}>Out / M tokens</th>
            <th className={HEAD}>Scope</th>
            <th className={HEAD}>Verification</th>
            <th className={HEAD}>
              <span className="sr-only">Actions</span>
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
                        <Lock className="size-3" aria-hidden /> masked
                      </span>
                    )}
                  </span>
                </th>
              </tr>
              {rows.map((m) => (
                <ModelRow key={m.id} model={m} />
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

/** One model: its row, and under it its editor when open. */
function ModelRow({ model: m }: { model: CatalogModel }) {
  const canAct = useCanAct();
  const refresh = useRefreshCatalog();
  const [editing, setEditing] = useState(false);
  const verify = useMutation({ mutationFn: () => llmApi.verify(m.id), onSettled: refresh });
  const toggle = useMutation({
    mutationFn: () => llmApi.editModel(m.id, { enabled: !m.enabled }),
    onSettled: refresh,
  });
  return (
    <>
      <tr className={cn("border-b last:border-b-0", !m.enabled && "text-muted-foreground")}>
        <td className={CELL}>
          <Link href={modelHref(m.id)} className="font-medium underline-offset-2 hover:underline">
            {m.label || m.served_id}
          </Link>
          <span className="block font-mono text-[11px] break-all text-muted-foreground">{m.id}</span>
          {!m.enabled && <span className="text-[11px] text-warn">disabled</span>}
        </td>
        <td className={CELL}>{m.capabilities.join(" · ") || "—"}</td>
        <td className={cn(CELL, "text-right tabular-nums")}>{formatPrice(m.price_in, m.currency)}</td>
        <td className={cn(CELL, "text-right tabular-nums")}>{formatPrice(m.price_out, m.currency)}</td>
        <td className={CELL}>{m.scope}</td>
        <td className={CELL}>
          <span className={VERIFICATION_TONE[m.status]}>{verificationLabel(m.status, m.verified_at)}</span>
          {m.status !== "never" && (
            <span className="block text-[11px] text-muted-foreground">
              passed: {m.passed.join(", ").replaceAll("_", " ") || "none"}
            </span>
          )}
        </td>
        <td className={cn(CELL, "text-right")}>
          <div className="flex flex-wrap justify-end gap-1">
            <WriteButton
              canAct={canAct}
              size="xs"
              title="Runs the probe on the provider: a tool call, a tool loop, a JSON schema"
              onClick={() => verify.mutate()}
              disabled={verify.isPending}
            >
              {verify.isPending ? "Verifying…" : "Verify"}
            </WriteButton>
            <WriteButton canAct={canAct} size="xs" variant="ghost" aria-expanded={editing} onClick={() => setEditing(!editing)}>
              Edit
            </WriteButton>
            <WriteButton canAct={canAct} size="xs" variant="ghost" onClick={() => toggle.mutate()} disabled={toggle.isPending}>
              {m.enabled ? "Disable" : "Enable"}
            </WriteButton>
          </div>
          <ErrorLine error={verify.error ?? toggle.error} />
        </td>
      </tr>
      {editing && (
        <tr className="border-b bg-muted/20">
          <td colSpan={7} className="px-3 py-3">
            <ModelEditor model={m} onDone={() => setEditing(false)} />
          </td>
        </tr>
      )}
    </>
  );
}
