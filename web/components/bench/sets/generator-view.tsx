"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { GenModelChip } from "@/components/generated";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Field, INPUT, SELECT, type FieldControl } from "@/components/kit/console/fields";
import { ActionHint } from "../action-hint";
import { ModalFrame, type ModalSecondary } from "@/components/kit/console/modal";
import { cn } from "@/lib/utils";
import { BENCH } from "../dictionary";
import { SETS_KEY, setsApi, type Folder, type GenerateRequest, type GeneratorView, type JobView, type ParamSpec, type PreviewCall, type PromptPreview } from "./api";
import { FolderSelect } from "./folders";
import { Fold, FormGrid, RANGE, Row, Section } from "./form-grid";

/*
 * The generator, in the sets dialog (round 7: the console's modal standard, labels above, one primary), three numbered
 * steps. 1 What to generate: the system under test's inputs (`inputs`, René's rows), and the folder the draft lands
 * in. 2 Model and parameters: the model that writes (each one that cannot write now says why) and its parameters as
 * the generator declares them, each a range and its number. 3 The prompt, folded: the calls exactly as they will be
 * sent (`POST /preview`: rendered on today's data, no model called), one message per role. The footer's « Generate a
 * draft » starts the job; its progress shows on top (drawn by the target), and once it is ready the dialog opens the
 * draft to edit and save. Nothing is written before « Save set ».
 */

const W = BENCH.sets.generator;
const V = BENCH.sets.views;
const ROLE_TONE: Record<string, string> = { system: "text-gen", user: "text-foreground", assistant: "text-muted-foreground" };
const SEP = "\u0000";

export const defaultParams = (specs: readonly ParamSpec[]) => Object.fromEntries(specs.map((p) => [p.name, p.default]));
const optionKey = (provider: string, model: string) => `${provider}${SEP}${model}`;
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
        <select aria-label={W.call} value={String(at)} onChange={(e) => setAt(Number(e.target.value))} className={cn(SELECT, "ml-auto h-7 max-w-96 text-xs md:text-xs")}>
          {calls.map((c, i) => (
            <option key={i} value={String(i)}>
              {label(c)}
            </option>
          ))}
        </select>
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
        className={cn(RANGE, "flex-1")}
      />
      <input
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
        className={cn(INPUT, "h-7 w-24 text-xs tabular-nums md:text-xs")}
      />
    </div>
  );
}

function WriterSelect({ control, view, value, onChange }: { control: FieldControl; view: GeneratorView; value: string; onChange: (key: string) => void }) {
  return (
    <select {...control} value={value} onChange={(e) => onChange(e.target.value)} className={cn(SELECT, "w-full font-mono text-xs md:text-xs")}>
      {view.models.map((m) => (
        <option key={optionKey(m.provider, m.model)} value={optionKey(m.provider, m.model)} disabled={Boolean(m.refused)}>
          {W.modelOption(m.provider, m.model)}
          {m.default ? ` · ${W.defaultModel}` : ""}
          {m.refused ? ` · ${W.refusedModel(m.refused)}` : ""}
        </option>
      ))}
    </select>
  );
}

/** The dialog's generator view; its choices start afresh each time it opens. */
export function GeneratorPanel({
  inputs,
  settings,
  blocked,
  running,
  job,
  progress,
  folders,
  secondary,
  onClose,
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
  secondary?: ModalSecondary;
  onClose: () => void;
  /** The draft this view asked for is ready: the dialog opens it. */
  onDraft: (draftId: string) => void;
}) {
  const queryClient = useQueryClient();
  const view = useQuery({ queryKey: [...SETS_KEY, "generator"], queryFn: setsApi.generator });
  const [picked, setPicked] = useState<string | null>(null);
  const [params, setParams] = useState<Record<string, number> | null>(null);
  const [folder, setFolder] = useState<string | null>(null);
  const [started, setStarted] = useState<string | null>(null);
  const writerKey = picked ?? (view.data ? optionKey(view.data.provider, view.data.model) : "");
  const [provider, model] = writerKey.split(SEP);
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
  const mine = started !== null && job?.set === started;
  // The draft this view asked for is ready: opened once.
  const ready = mine && !job.running && !job.error && job.draft === true;
  const writing = mine && job.running;
  const opened = useRef<string | null>(null);
  useEffect(() => {
    if (!ready || started === null || opened.current === started) return;
    opened.current = started;
    onDraft(started);
  }, [ready, started, onDraft]);
  const why = blocked ?? (running && !writing ? W.running : request ? null : BENCH.common.loading);

  return (
    <ModalFrame
      title={V.generate}
      lead={V.generateLead}
      onClose={onClose}
      secondary={secondary}
      error={start.error}
      primary={{
        label: W.submit,
        pendingLabel: writing ? W.writing : W.starting,
        pending: start.isPending || writing,
        blocked: why,
        onSubmit: () => request && start.mutate(request),
      }}
    >
      <div className="space-y-6">
        {mine && (
          <section aria-label={W.progress} className="space-y-2">
            {progress}
            {ready && started !== null && (
              <Button type="button" size="sm" variant="outline" onClick={() => onDraft(started)}>
                {W.openDraft}
              </Button>
            )}
          </section>
        )}
        <Section
          n={1}
          title={W.what}
          aside={
            <ActionHint hint={W.folderHint}>
              <label className="flex items-center gap-2 text-muted-foreground">
                {W.folder}
                <FolderSelect folders={folders} value={folder} onChange={setFolder} label={W.folder} className="h-7 w-48 text-xs md:text-xs" />
              </label>
            </ActionHint>
          }
        >
          {inputs}
        </Section>

        <Section n={2} title={W.writer} aside={view.data && <GenModelChip provider={provider} model={model} />}>
          {view.error && <p className="text-xs text-bad">{view.error.message}</p>}
          {view.data ? (
            <FormGrid>
              <Field label={W.model}>{(control) => <WriterSelect control={control} view={view.data} value={writerKey} onChange={setPicked} />}</Field>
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
          <Fold summary={W.show}>
            <div className="space-y-2">
              <div className="flex items-start gap-3">
                <p className="text-xs text-muted-foreground">{W.promptHint}</p>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  className="shrink-0"
                  disabled={!request || preview.isPending}
                  onClick={() => {
                    if (!request) return;
                    setPreviewed(asked);
                    preview.mutate(request);
                  }}
                >
                  {preview.isPending ? W.reading : preview.data ? W.refresh : W.render}
                </Button>
              </div>
              {preview.error && <p className="text-xs text-bad">{preview.error.message}</p>}
              {preview.data && previewed !== asked && <p className="text-xs text-warn">{W.stale}</p>}
              {preview.data && <PromptView key={previewed ?? ""} preview={preview.data} />}
            </div>
          </Fold>
        </Section>
      </div>
    </ModalFrame>
  );
}
