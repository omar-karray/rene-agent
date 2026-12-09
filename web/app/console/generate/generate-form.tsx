"use client";

import { Dices, LoaderCircle, Sparkles } from "lucide-react";
import { useState } from "react";
import { RunProgress, type RunProgressText } from "@/components/run-progress";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { READ_ONLY_TITLE } from "@/lib/account";
import type { RunSummary, StepState } from "@/lib/run-trace";
import { cn } from "@/lib/utils";
import { useCanAct } from "../_components/can-act";
import { GEN_ACTION, GenLabel, GenModelChip } from "../_components/generated";
import { CHANNELS, KINDS, type Channel, type GenerateSettings, type Job, type Kind, type Options } from "./api";

/*
 * The form (what to draft) and the live progress of the generation (the graph's six nodes, polled from
 * `GET /console/generate/job`). One generation at a time: the API refuses a second with 409, the button waits too.
 */

const TEXT: RunProgressText = {
  step: (node) => node,
  states: { waiting: "waiting", running: "running", done: "done", failed: "failed", skipped: "not needed" },
  calls: () => "",
  elapsed: (seconds) => `${seconds.toFixed(1)} s`,
  duration: (seconds) => `${seconds.toFixed(1)} s`,
  error: "Error:",
};

const MAX_INSTRUCTION = 500; // api/app/core/instruction.py
const INSTRUCTION_EXAMPLES = [
  "des retours qui mélangent plusieurs demandes dans un même message",
  "des clients pressés, qui écrivent depuis leur téléphone",
  "des clients enterprise mécontents de la facturation",
];

const CHANNEL_LABEL: Record<Channel, string> = {
  email: "E-mail",
  intake: "Plane intake",
  comment: "Plane comment",
  inapp: "In-app",
};

/** The job as the shared progress view reads a run: one step per node, the drafts as the progress bar. */
export function jobSummary(job: Job): RunSummary {
  const draft = job.steps.find((s) => s.node === "draft");
  const failed = job.error !== null && !job.running;
  return {
    graph: "seedgen",
    steps: job.steps.map((s) => {
      const state: StepState = failed && s.status === "running" ? "failed" : s.status;
      return {
        id: s.node,
        state,
        seconds: s.seconds,
        calls: 0,
        items: s.total > 1 ? { done: s.done, total: s.total } : null,
      };
    }),
    progress: draft && draft.total > 0 ? { done: draft.done, total: draft.total } : null,
    calls: 0,
    failedCalls: 0,
    end: job.running
      ? null
      : job.error
        ? { type: "error", at: 0, detail: job.error }
        : job.batch
          ? { type: "done", at: 0, report: {} }
          : null,
  };
}

export function Field({ label, hint, children }: { label: string; hint?: string; children: React.ReactNode }) {
  return (
    <label className="flex min-w-0 flex-col gap-1">
      <span className="text-[11px] tracking-wide text-muted-foreground uppercase">{label}</span>
      {children}
      {hint && <span className="text-[11px] text-muted-foreground">{hint}</span>}
    </label>
  );
}

/** A weight as a share of the total; a non-zero weight never shows as 0 %. */
const share = (weight: number, total: number) => {
  const percent = Math.round((100 * weight) / total);
  return weight > 0 && percent === 0 ? "<1 %" : `${percent} %`;
};

export const clamp = (value: number, min: number, max: number) => Math.min(Math.max(Number.isFinite(value) ? value : min, min), max);

/** « Auto » (the frozen dataset's mix, or what `autoLabel` names) or custom weights, one number per option. */
export function Mix<K extends string>({
  label,
  keys,
  names,
  auto,
  autoLabel = "The dataset's mix",
  value,
  onChange,
}: {
  label: string;
  keys: readonly K[];
  names?: Record<K, string>;
  auto: Record<K, number>;
  autoLabel?: string;
  value: Partial<Record<K, number>> | null;
  onChange: (v: Partial<Record<K, number>> | null) => void;
}) {
  const total = Object.values(auto).reduce<number>((a, b) => a + (b as number), 0);
  return (
    <fieldset className="min-w-0 space-y-1.5">
      <legend className="flex w-full items-center gap-2 text-[11px] tracking-wide text-muted-foreground uppercase">
        {label}
        <span className="ml-auto inline-flex overflow-hidden rounded-md border text-[11px] normal-case">
          {(["auto", "custom"] as const).map((mode) => (
            <button
              key={mode}
              type="button"
              aria-pressed={(mode === "auto") === (value === null)}
              onClick={() => onChange(mode === "auto" ? null : { ...auto })}
              className={cn(
                "px-2 py-0.5",
                (mode === "auto") === (value === null) ? "bg-muted font-medium text-foreground" : "hover:bg-muted/60",
              )}
            >
              {mode}
            </button>
          ))}
        </span>
      </legend>
      {value === null ? (
        <p className="text-xs text-muted-foreground tabular-nums">
          {autoLabel}:{" "}
          {keys.map((k) => `${names?.[k] ?? k} ${share(auto[k], total)}`).join(" · ")}
        </p>
      ) : (
        <div className="grid grid-cols-2 gap-x-3 gap-y-1 sm:grid-cols-3">
          {keys.map((k) => (
            <label key={k} className="flex items-center gap-2 text-xs">
              <span className="min-w-0 flex-1 truncate font-mono">{names?.[k] ?? k}</span>
              <Input
                type="number"
                min={0}
                value={value[k] ?? 0}
                onChange={(e) => onChange({ ...value, [k]: clamp(e.target.valueAsNumber, 0, 9999) })}
                className="h-7 w-16 px-1.5 text-right tabular-nums"
              />
            </label>
          ))}
        </div>
      )}
    </fieldset>
  );
}

export function GenerateForm({
  options,
  job,
  starting,
  error,
  onStart,
}: {
  options: Options;
  job: Job | undefined;
  starting: boolean;
  error: string | null;
  onStart: (settings: GenerateSettings) => void;
}) {
  const [s, setS] = useState<GenerateSettings>(options.defaults);
  const set = (patch: Partial<GenerateSettings>) => setS((old) => ({ ...old, ...patch }));
  const running = starting || job?.running === true || options.running;
  const canAct = useCanAct();
  const blocked = !canAct
    ? READ_ONLY_TITLE
    : !options.cloud_configured
    ? "The cloud model is not configured: MISTRAL_API_KEY in .env."
    : s.injections > s.count
      ? "More injection items than items."
      : (s.instruction?.length ?? 0) > MAX_INSTRUCTION
        ? `The instruction is longer than ${MAX_INSTRUCTION} characters.`
        : running
        ? "A generation is running."
        : null;
  const toggleModule = (id: string) =>
    set({ modules: s.modules.includes(id) ? s.modules.filter((m) => m !== id) : [...s.modules, id] });

  return (
    <section className="overflow-hidden rounded-xl border bg-background" aria-label="New batch">
      <header className="flex flex-wrap items-center gap-x-4 gap-y-1 border-b px-4 py-3">
        <h2 className="text-sm font-semibold">New batch</h2>
        <p className="text-xs text-muted-foreground">
          Code plans every item from the seed (channel, kind, company, module, date); the model only writes the text.
        </p>
        <span className="ml-auto flex items-center gap-2 text-xs text-muted-foreground">
          writes with
          <GenModelChip provider="mistral" model={options.model} />
        </span>
      </header>

      <form
        className="grid gap-x-6 gap-y-4 p-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]"
        onSubmit={(e) => {
          e.preventDefault();
          if (!blocked) onStart(s);
        }}
      >
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Field label="Items" hint={`1 to ${options.max_items}`}>
              <Input
                type="number"
                min={1}
                max={options.max_items}
                value={s.count}
                onChange={(e) => set({ count: clamp(e.target.valueAsNumber, 1, options.max_items) })}
                className="h-8 tabular-nums"
              />
            </Field>
            <Field label="Injections" hint="flagged suspicious_instruction">
              <Input
                type="number"
                min={0}
                max={options.max_injections}
                value={s.injections}
                onChange={(e) => set({ injections: clamp(e.target.valueAsNumber, 0, options.max_injections) })}
                className="h-8 tabular-nums"
              />
            </Field>
            <Field label="Window" hint="days before DEMO_NOW">
              <Input
                type="number"
                min={1}
                max={options.max_window_days}
                value={s.window_days}
                onChange={(e) => set({ window_days: clamp(e.target.valueAsNumber, 1, options.max_window_days) })}
                className="h-8 tabular-nums"
              />
            </Field>
            <Field label="Seed" hint="same seed, same plan">
              <span className="flex gap-1">
                <Input
                  type="number"
                  min={0}
                  value={s.seed}
                  onChange={(e) => set({ seed: clamp(e.target.valueAsNumber, 0, 2 ** 31 - 1) })}
                  className="h-8 tabular-nums"
                />
                <Button
                  type="button"
                  variant="outline"
                  size="icon"
                  className="size-8 shrink-0"
                  title="Random seed"
                  aria-label="Random seed"
                  onClick={() => set({ seed: Math.floor(Math.random() * 100_000) })}
                >
                  <Dices aria-hidden />
                </Button>
              </span>
            </Field>
          </div>
          <Field label={`New companies · ${Math.round(s.new_company_share * 100)} %`} hint="share of items from invented companies (.test domains)">
            <input
              type="range"
              min={0}
              max={100}
              step={10}
              value={Math.round(s.new_company_share * 100)}
              onChange={(e) => set({ new_company_share: Number(e.target.value) / 100 })}
              className="accent-gen"
            />
          </Field>
          <Mix label="Channels" keys={CHANNELS} names={CHANNEL_LABEL} auto={options.channels} value={s.channels} onChange={(channels) => set({ channels })} />
          <Mix<Kind> label="Kinds" keys={KINDS} auto={options.kinds} value={s.kinds} onChange={(kinds) => set({ kinds })} />
        </div>

        <div className="flex min-w-0 flex-col gap-3">
          <fieldset className="space-y-1.5">
            <legend className="flex w-full items-center text-[11px] tracking-wide text-muted-foreground uppercase">
              Focus modules
              <span className="ml-auto normal-case">{s.modules.length === 0 ? "none: all modules" : `${s.modules.length} chosen`}</span>
            </legend>
            <div className="flex flex-wrap gap-1.5">
              {options.modules.map((m) => {
                const on = s.modules.includes(m.id);
                return (
                  <button
                    key={m.id}
                    type="button"
                    aria-pressed={on}
                    onClick={() => toggleModule(m.id)}
                    title={`${m.id} · ${m.status}`}
                    lang="fr"
                    className={cn(
                      "rounded-full border px-2 py-0.5 text-xs transition-colors",
                      on ? "border-foreground bg-foreground text-background" : "text-muted-foreground hover:bg-muted hover:text-foreground",
                    )}
                  >
                    {m.name}
                  </button>
                );
              })}
            </div>
          </fieldset>
          <Field
            label={`Instruction (optional) · ${s.instruction?.length ?? 0}/${MAX_INSTRUCTION}`}
            hint="Steers what the model writes, in French. Code still plans kind, channel, module and labels: use the mixes and focus modules for counts. No address, URL or phone."
          >
            <Textarea
              lang="fr"
              rows={3}
              maxLength={MAX_INSTRUCTION}
              value={s.instruction ?? ""}
              placeholder={`e.g. « ${INSTRUCTION_EXAMPLES[0]} »`}
              onChange={(e) => set({ instruction: e.target.value === "" ? null : e.target.value })}
              className="min-h-16 text-sm"
            />
          </Field>
          <div className="flex flex-wrap gap-1.5">
            {INSTRUCTION_EXAMPLES.map((example) => (
              <button
                key={example}
                type="button"
                lang="fr"
                onClick={() => set({ instruction: example })}
                className="rounded-full border border-dashed px-2 py-0.5 text-left text-[11px] text-muted-foreground hover:bg-muted hover:text-foreground"
              >
                {example}
              </button>
            ))}
          </div>
          <div className="mt-auto flex flex-wrap items-center gap-3 border-t pt-3">
            <Button type="submit" disabled={blocked !== null} className={GEN_ACTION}>
              {running ? <LoaderCircle className="animate-spin" aria-hidden /> : <Sparkles aria-hidden />}
              Generate {s.count} item{s.count > 1 ? "s" : ""}
            </Button>
            <p className="text-xs text-muted-foreground">
              {blocked ?? "Only the canon and your instruction are sent: world, wiki, writing guide. Never René's data."}
            </p>
          </div>
          {error && <p className="text-xs text-bad">{error}</p>}
        </div>
      </form>

      {job && job.batch && (
        <div className="space-y-3 border-t bg-muted/20 px-4 py-3">
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="font-mono font-medium">{job.batch}</span>
            {job.running && <GenLabel className="animate-pulse">running</GenLabel>}
            {!job.running && !job.error && <GenLabel>written</GenLabel>}
            {!job.running && job.error && (
              <Badge variant="destructive" className="text-[11px]">
                failed
              </Badge>
            )}
            {job.settings && (
              <span className="text-muted-foreground tabular-nums">
                {job.settings.count} items · seed {job.settings.seed}
              </span>
            )}
          </div>
          <RunProgress summary={jobSummary(job)} elapsed={job.seconds ?? 0} text={TEXT} mono />
        </div>
      )}
    </section>
  );
}
