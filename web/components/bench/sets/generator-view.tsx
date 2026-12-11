"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, Eye, LoaderCircle, RotateCw, Sparkles } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { GEN_ACTION, GenModelChip } from "@/components/generated";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";
import { BENCH } from "../dictionary";
import { ActionHint } from "../action-hint";
import { SETS_KEY, setsApi, type Folder, type GenerateRequest, type GeneratorView, type JobView, type ParamSpec, type PreviewCall, type PromptPreview } from "./api";
import { FolderSelect } from "./folders";
import { Fold, FormGrid, Row, Section } from "./form-grid";

/*
 * The generator, in the sets panel (owner, round 6: « made pro and épuré, labels aligned »), four numbered parts in
 * the console's form grid. 1 What to generate: the system under test's inputs (`inputs`, René's rows), and the folder
 * the draft lands in. 2 Model and parameters: the model that writes (each one that cannot write now says why) and
 * its parameters as the generator declares them, each a range and its number. 3 Prompt preview, folded: the calls
 * exactly as they will be sent (`POST /preview`: rendered on today's data, no model called), one message per role.
 * 4 Draft: « Generate a draft » starts the job, its progress inline (`progress`, drawn by the target); once it is
 * ready, the panel opens the draft to edit and save. Nothing is written before « Save set ».
 */

const W = BENCH.sets.generator;
const ROLE_TONE: Record<string, string> = { system: "text-gen", user: "text-foreground", assistant: "text-muted-foreground" };

export const defaultParams = (specs: readonly ParamSpec[]) => Object.fromEntries(specs.map((p) => [p.name, p.default]));
const optionKey = (provider: string, model: string) => `${provider}\u0000${model}`;
const clamp = (p: ParamSpec, n: number) => Math.min(p.max, Math.max(p.min, p.integer ? Math.round(n) : n));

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

/** A model parameter: a range and its number, side by side. */
function ParamField({ spec, value, onChange }: { spec: ParamSpec; value: number; onChange: (n: number) => void }) {
  return (
    <div className="flex items-center gap-3">
      <input
        type="range"
        min={spec.min}
        max={spec.max}
        step={spec.step}
        value={value}
        aria-label={spec.label}
        onChange={(e) => onChange(clamp(spec, Number(e.target.value)))}
        className="min-w-0 flex-1 accent-foreground"
      />
      <Input
        type="number"
        min={spec.min}
        max={spec.max}
        step={spec.step}
        value={value}
        aria-label={`${spec.label}: value`}
        onChange={(e) => {
          const n = e.target.valueAsNumber;
          if (!Number.isNaN(n)) onChange(clamp(spec, n));
        }}
        className="h-7 w-24 text-xs tabular-nums"
      />
    </div>
  );
}

/** The panel's generator view; its choices start afresh each time it opens. */
export function GeneratorPanel({
  inputs,
  settings,
  blocked,
  running,
  job,
  progress,
  folders,
  onDraft,
}: {
  /** The system under test's inputs, as rows of a `FormGrid` (its form, without a submit). */
  inputs: ReactNode;
  /** What its inputs say now, as the generator takes them; null while they cannot. */
  settings: Record<string, unknown> | null;
  /** Why its inputs cannot send now, or null. */
  blocked: string | null;
  /** A set is being written (one at a time). */
  running: boolean;
  /** The generator's job as the page polls it. */
  job: Pick<JobView, "running" | "set" | "error" | "draft"> | null;
  /** The job's progress, drawn by the system under test (shown once this view started a job). */
  progress: ReactNode;
  folders: Folder[];
  /** The draft this view asked for is ready: the panel opens it. */
  onDraft: (draftId: string) => void;
}) {
  const queryClient = useQueryClient();
  const view = useQuery({ queryKey: [...SETS_KEY, "generator"], queryFn: setsApi.generator });
  const [picked, setPicked] = useState<string | null>(null);
  const [params, setParams] = useState<Record<string, number> | null>(null);
  const [folder, setFolder] = useState<string | null>(null);
  const [started, setStarted] = useState<string | null>(null);
  const writerKey = picked ?? (view.data ? optionKey(view.data.provider, view.data.model) : "");
  const [provider, model] = writerKey.split("\u0000");
  const values = params ?? (view.data ? defaultParams(view.data.params) : {});
  const request: GenerateRequest | null = settings && view.data ? { settings, writer: { provider, model, params: values }, folder } : null;
  const asked = request ? JSON.stringify({ settings: request.settings }) : "";

  const preview = useMutation({ mutationFn: (body: GenerateRequest) => setsApi.preview(body) });
  const [previewed, setPreviewed] = useState<string | null>(null);
  const start = useMutation({
    mutationFn: (body: GenerateRequest) => setsApi.generate(body),
    onSuccess: ({ set }) => {
      setStarted(set);
      void queryClient.invalidateQueries({ queryKey: [...SETS_KEY, "job"] });
    },
  });
  // The draft this view asked for is ready: opened once.
  const ready = started !== null && job?.set === started && !job.running && !job.error && job.draft === true;
  const opened = useRef<string | null>(null);
  useEffect(() => {
    if (!ready || started === null || opened.current === started) return;
    opened.current = started;
    onDraft(started);
  }, [ready, started, onDraft]);
  const why = blocked ?? (running ? W.running : null);

  return (
    <div className="space-y-6">
      <Section n={1} title={W.what}>
        {inputs}
        <FormGrid>
          <Row label={W.folder} hint={W.folderHint}>
            <FolderSelect folders={folders} value={folder} label={W.folder} onChange={setFolder} />
          </Row>
        </FormGrid>
      </Section>

      <Section n={2} title={W.writer} aside={view.data && <GenModelChip provider={provider} model={model} />}>
        {view.error && <p className="text-xs text-bad">{view.error.message}</p>}
        {view.data ? (
          <FormGrid>
            <Row label={W.model}>
              <WriterSelect view={view.data} value={writerKey} onChange={setPicked} />
            </Row>
            {view.data.params.map((p) => (
              <Row key={p.name} label={p.label} hint={p.help}>
                <ParamField spec={p} value={values[p.name] ?? p.default} onChange={(n) => setParams({ ...values, [p.name]: n })} />
              </Row>
            ))}
          </FormGrid>
        ) : (
          !view.error && <Skeleton className="h-20" />
        )}
      </Section>

      <Section n={3} title={W.prompt}>
        <Fold summary={W.prompt}>
          <div className="space-y-2">
            <div className="flex items-start gap-3">
              <p className="text-xs text-muted-foreground">{W.promptHint}</p>
              <Button
                size="xs"
                variant="outline"
                className="shrink-0"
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
            {preview.error && <p className="text-xs text-bad">{preview.error.message}</p>}
            {preview.data && previewed !== asked && <p className="text-xs text-warn">{W.stale}</p>}
            {preview.data && <PromptView key={previewed ?? ""} preview={preview.data} />}
          </div>
        </Fold>
      </Section>

      <Section n={4} title={W.draft}>
        <div className="flex flex-wrap items-center gap-3">
          <Button className={GEN_ACTION} disabled={!request || why !== null || start.isPending} onClick={() => request && start.mutate(request)}>
            {start.isPending || (started !== null && job?.running) ? <LoaderCircle className="animate-spin" aria-hidden /> : <Sparkles aria-hidden />}
            {start.isPending ? W.starting : W.submit}
          </Button>
          {why && <p className="text-xs text-muted-foreground">{why}</p>}
          {ready && started !== null && (
            <ActionHint hint={W.ready}>
              <Button size="sm" variant="outline" onClick={() => onDraft(started)}>
                {W.openDraft} <ArrowRight aria-hidden />
              </Button>
            </ActionHint>
          )}
        </div>
        {start.error && (
          <div role="alert" className="space-y-1 text-xs text-bad">
            <p>{W.refused}</p>
            <pre className="font-mono whitespace-pre-wrap">{start.error.message}</pre>
          </div>
        )}
        {started !== null && job?.set === started && progress}
      </Section>
    </div>
  );
}

function WriterSelect({ view, value, onChange }: { view: GeneratorView; value: string; onChange: (key: string) => void }) {
  return (
    <Select value={value} onValueChange={onChange}>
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
  );
}
