"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Eye, LoaderCircle, RotateCw, Sparkles } from "lucide-react";
import { useState, type ReactNode } from "react";
import { GEN_ACTION, GenModelChip } from "@/components/generated";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";
import { BENCH } from "../dictionary";
import { useTarget } from "../target";
import { SETS_KEY, setsApi, type Folder, type GenerateRequest, type GeneratorView, type ParamSpec, type PreviewCall, type PromptPreview } from "./api";
import { FolderSelect } from "./folders";
import { ActionHint } from "../action-hint";

/*
 * The generator's modal (owner, 2026-12-11, round 4: « the generator inline is not good »). The system under test's
 * inputs (`inputs`, René's form: categories, layers, tools, subjects, follow-ups, instruction, seed) on top; then what
 * the core offers around any generator: the model that writes (one of the bench's models, each saying why it cannot
 * write now) and its parameters as the generator declares them (temperature, max tokens), the folder the set lands
 * in, and the prompt shown exactly as it will be sent (`POST /preview`: rendered on today's data, no model called;
 * one call per question, then the title's). « Generate » starts the job; its progress (`progress`, drawn by the
 * target) shows here until the set is written, then the page opens it.
 */

const W = BENCH.sets.generator;
const ROLE_TONE: Record<string, string> = { system: "text-gen", user: "text-foreground", assistant: "text-muted-foreground" };

export const defaultParams = (specs: readonly ParamSpec[]) => Object.fromEntries(specs.map((p) => [p.name, p.default]));
const optionKey = (provider: string, model: string) => `${provider}\u0000${model}`;

function Call({ call }: { call: PreviewCall }) {
  return (
    <div className="space-y-2">
      <p className="text-[11px] text-muted-foreground">{W.schema(call.schema_name)}</p>
      {call.messages.map((m, i) => (
        <div key={i} className="rounded-md border">
          <p className={cn("border-b px-2 py-1 text-[11px] font-medium", ROLE_TONE[m.role])}>{W.role[m.role] ?? m.role}</p>
          <pre lang="fr" className="scroll-thin max-h-72 overflow-auto px-2 py-1.5 font-mono text-[11px] leading-relaxed whitespace-pre-wrap">
            {m.content}
          </pre>
        </div>
      ))}
    </div>
  );
}

/** The calls the set would send: one picked at a time (a question's, or the title's). */
export function PromptView({ preview }: { preview: PromptPreview }) {
  const calls = [...preview.questions, ...(preview.title ? [preview.title] : [])];
  const [at, setAt] = useState(0);
  const call = calls[Math.min(at, calls.length - 1)];
  const label = (c: PreviewCall) => (c.index === null ? W.callTitle : W.callQuestion(c.index, c.angle, c.layer, c.follows));
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
        <span>{W.calls(preview.questions.length)}</span>
        <Select value={String(at)} onValueChange={(v) => setAt(Number(v))}>
          <SelectTrigger size="sm" aria-label={W.call} className="ml-auto max-w-96 text-xs">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {calls.map((c, i) => (
              <SelectItem key={i} value={String(i)} className="text-xs">
                {label(c)}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>
      {preview.shortfall.map((s) => (
        <p key={s.layer} className="text-xs text-warn">
          {W.shortfall(s.layer, s.asked, s.got)}
        </p>
      ))}
      {call && <Call call={call} />}
    </div>
  );
}

function WriterFields({
  view,
  writer,
  onWriter,
  params,
  onParams,
}: {
  view: GeneratorView;
  writer: string;
  onWriter: (key: string) => void;
  params: Record<string, number>;
  onParams: (params: Record<string, number>) => void;
}) {
  return (
    <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_auto_auto]">
      <div className="space-y-1 text-xs text-muted-foreground">
        {W.model}
        <Select value={writer} onValueChange={onWriter}>
          <SelectTrigger size="sm" aria-label={W.modelLabel} className="w-full text-xs">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {view.models.map((m) => (
              <SelectItem
                key={optionKey(m.provider, m.model)}
                value={optionKey(m.provider, m.model)}
                disabled={Boolean(m.refused)}
                title={m.refused ? W.refusedModel(m.refused) : undefined}
                className="text-xs"
              >
                {W.modelOption(m.provider, m.model)}
                {m.default && <span className="text-muted-foreground"> · {W.defaultModel}</span>}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>
      {view.params.map((p) => (
        <ActionHint key={p.name} hint={p.help}>
          <label className="space-y-1 text-xs text-muted-foreground">
            {p.label}
            <Input
              type="number"
              min={p.min}
              max={p.max}
              step={p.step}
              value={params[p.name] ?? p.default}
              onChange={(e) => {
                const n = e.target.valueAsNumber;
                if (!Number.isNaN(n)) onParams({ ...params, [p.name]: Math.min(p.max, Math.max(p.min, p.integer ? Math.round(n) : n)) });
              }}
              className="h-8 w-28 tabular-nums"
            />
          </label>
        </ActionHint>
      ))}
    </div>
  );
}

/** The modal's content, mounted while it is open (its choices start afresh each time). */
export function GeneratorBody({
  onOpenChange,
  inputs,
  settings,
  blocked,
  running,
  progress,
  folders,
  onStarted,
}: {
  onOpenChange: (open: boolean) => void;
  /** The system under test's inputs (its form, without a submit). */
  inputs: ReactNode;
  /** What its inputs say now, as the generator takes them; null while they cannot. */
  settings: Record<string, unknown> | null;
  /** Why its inputs cannot send now, or null. */
  blocked: string | null;
  /** A set is being written (one at a time). */
  running: boolean;
  /** The job's progress, drawn by the system under test. */
  progress: ReactNode;
  folders: Folder[];
  /** The job started: the page awaits its set. */
  onStarted: (set: string) => void;
}) {
  const queryClient = useQueryClient();
  const view = useQuery({ queryKey: [...SETS_KEY, "generator"], queryFn: setsApi.generator });
  const [picked, setPicked] = useState<string | null>(null);
  const [params, setParams] = useState<Record<string, number> | null>(null);
  const [folder, setFolder] = useState<string | null>(null);
  const writerKey = picked ?? (view.data ? optionKey(view.data.provider, view.data.model) : "");
  const [provider, model] = writerKey.split("\u0000");
  const values = params ?? (view.data ? defaultParams(view.data.params) : {});
  const request: GenerateRequest | null =
    settings && view.data ? { settings, writer: { provider, model, params: values }, folder } : null;
  const asked = request ? JSON.stringify({ settings: request.settings }) : "";

  const preview = useMutation({ mutationFn: (body: GenerateRequest) => setsApi.preview(body) });
  const [previewed, setPreviewed] = useState<string | null>(null);
  const start = useMutation({
    mutationFn: (body: GenerateRequest) => setsApi.generate(body),
    onSuccess: ({ set }) => {
      void queryClient.invalidateQueries({ queryKey: [...SETS_KEY, "job"] });
      onStarted(set);
    },
  });
  const why = blocked ?? (running ? W.running : null);

  return (
    <>

    <section aria-label={W.inputs}>{inputs}</section>

    <section aria-label={W.model} className="space-y-3 rounded-lg border p-3">
      {view.error && <p className="text-xs text-bad">{view.error.message}</p>}
      {view.data ? (
        <div className="flex flex-wrap items-end gap-4">
          <div className="min-w-0 flex-1">
            <WriterFields view={view.data} writer={writerKey} onWriter={setPicked} params={values} onParams={setParams} />
          </div>
          <div className="space-y-1 text-xs text-muted-foreground">
            {W.folder}
            <FolderSelect folders={folders} value={folder} onChange={setFolder} />
          </div>
        </div>
      ) : (
        !view.error && <Skeleton className="h-14" />
      )}
    </section>

    <section aria-label={W.prompt} className="space-y-2 rounded-lg border p-3">
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="text-sm font-medium">{W.prompt}</h3>
        {view.data && <GenModelChip provider={provider} model={model} />}
        <Button
          size="sm"
          variant="outline"
          className="ml-auto"
          disabled={!request || preview.isPending}
          onClick={() => {
            if (!request) return;
            setPreviewed(asked);
            preview.mutate(request);
          }}
        >
          {preview.isPending ? <LoaderCircle className="animate-spin" aria-hidden /> : preview.data ? <RotateCw aria-hidden /> : <Eye aria-hidden />}
          {preview.isPending ? W.reading : preview.data ? W.refresh : W.show}
        </Button>
      </div>
      <p className="text-xs text-muted-foreground">{W.promptHint}</p>
      {preview.error && <p className="text-xs text-bad">{preview.error.message}</p>}
      {preview.data && previewed !== asked && <p className="text-xs text-warn">{W.stale}</p>}
      {preview.data && <PromptView key={previewed ?? ""} preview={preview.data} />}
    </section>

    {progress}
    {start.error && (
      <div role="alert" className="space-y-1 text-xs text-bad">
        <p>{W.refused}</p>
        <pre className="font-mono whitespace-pre-wrap">{start.error.message}</pre>
      </div>
    )}
    <DialogFooter className="sm:items-center">
      {why && <p className="mr-auto text-xs text-muted-foreground">{why}</p>}
      <Button variant="outline" onClick={() => onOpenChange(false)}>
        {BENCH.sets.close}
      </Button>
      <Button className={GEN_ACTION} disabled={!request || why !== null || start.isPending} onClick={() => request && start.mutate(request)}>
        {start.isPending || running ? <LoaderCircle className="animate-spin" aria-hidden /> : <Sparkles aria-hidden />}
        {start.isPending ? W.starting : W.submit}
      </Button>
    </DialogFooter>
    </>
  );
}

export function GeneratorDialog({ open, ...body }: { open: boolean } & Parameters<typeof GeneratorBody>[0]) {
  const { name } = useTarget();
  return (
    <Dialog open={open} onOpenChange={body.onOpenChange}>
      <DialogContent closeLabel={BENCH.sets.close} className="max-h-[92dvh] overflow-y-auto sm:max-w-5xl">
        <DialogHeader>
          <DialogTitle>{W.title}</DialogTitle>
          <DialogDescription>{W.description(name)}</DialogDescription>
        </DialogHeader>
        <GeneratorBody {...body} />
      </DialogContent>
    </Dialog>
  );
}
