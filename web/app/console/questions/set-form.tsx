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
import { useCanAct } from "../_components/can-act";
import { GEN_ACTION, GenLabel, GenModelChip } from "../_components/generated";
import { clamp, Field } from "../generate/generate-form";
import type { Category, Job, Layer, Options, SetSettings } from "./api";
import { CategoryFilter, dealCounts, LayerSliders, needsFollowUps, servedLayers, SubjectPicker, ToolFilter, withinServed } from "./set-aim";

/*
 * The form (lane F, TC.26: the set aimed four ways that intersect, golden categories as chips, layers as sliders with
 * « Auto » and « None » presets, tools, subjects; then the follow-ups,
 * the PO's instruction and the seed) and the live progress of the set (the graph's five steps, the last but one its
 * title, polled from `GET /console/question-sets/job`). The sliders are counts: the form sends them with their total as
 * `size`, so the API deals them exactly. One set at a time: the API refuses a second with 409. It sits in the
 * workbench's generator card (`generator-card.tsx`).
 */

const TEXT: RunProgressText = {
  step: (node) => node,
  states: { waiting: "waiting", running: "running", done: "done", failed: "failed", skipped: "not needed" },
  calls: () => "",
  elapsed: (seconds) => `${seconds.toFixed(1)} s`,
  duration: (seconds) => `${seconds.toFixed(1)} s`,
  error: "Error:",
};

const INSTRUCTION_EXAMPLES = [
  "des questions courtes, tapées entre deux réunions",
  "comme en préparation d'un comité produit",
  "avec le vocabulaire d'une PO qui débute",
];

/** The job as the shared progress view reads a run: the questions written as the progress bar. */
function jobSummary(job: Job): RunSummary {
  const writing = job.steps.find((s) => s.node === "write_questions");
  const failed = job.error !== null && !job.running;
  return {
    graph: "questiongen",
    steps: job.steps.map((s) => {
      const state: StepState = failed && s.status === "running" ? "failed" : s.status;
      return { id: s.node, state, seconds: s.seconds, calls: 0, items: s.total > 1 ? { done: s.done, total: s.total } : null };
    }),
    progress: writing && writing.total > 0 ? { done: writing.done, total: writing.total } : null,
    calls: 0,
    failedCalls: 0,
    end: job.running
      ? null
      : job.error
        ? { type: "error", at: 0, detail: job.error }
        : job.set
          ? { type: "done", at: 0, report: {} }
          : null,
  };
}

export function SetForm({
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
  onStart: (settings: SetSettings) => void;
}) {
  const [s, setS] = useState<SetSettings>(options.defaults);
  const set = (patch: Partial<SetSettings>) => setS((old) => ({ ...old, ...patch }));
  const [counts, setCounts] = useState<Record<Layer, number>>(() => dealCounts(options.layers, options.defaults.size));
  const size = Object.values(counts).reduce((a, b) => a + b, 0);
  const total = size + s.follow_ups;
  const running = starting || job?.running === true || options.running;
  const canAct = useCanAct();
  const length = s.instruction?.length ?? 0;
  const served = servedLayers(options.categories, s.categories);
  const conversation = needsFollowUps(options.categories, s.categories);
  // Picking categories holds the layers none of them serves at 0; conversation raises follow-ups from 0 to 1, since
  // its questions are follow-ups (the API refuses it with none).
  const pickCategories = (categories: Category[] | null) => {
    setCounts((old) => withinServed(old, servedLayers(options.categories, categories)));
    const raise = needsFollowUps(options.categories, categories) && s.follow_ups === 0;
    set({ categories, ...(raise ? { follow_ups: 1 } : {}) });
  };
  const blocked = !canAct
    ? READ_ONLY_TITLE
    : size < options.min_size
    ? "Move at least one layer above 0."
    : conversation && s.follow_ups === 0
      ? "Conversation asks follow-ups: move the follow-ups slider above 0."
      : total > options.max_size
        ? `At most ${options.max_size} questions, follow-ups included.`
        : length > options.max_instruction
          ? `The instruction is longer than ${options.max_instruction} characters.`
          : running
            ? "A set is being written."
            : null;

  return (
    <section className="rounded-xl border bg-background" aria-label="New question set">
      <header className="flex flex-wrap items-center gap-x-4 gap-y-1 border-b px-4 py-3">
        <h2 className="text-sm font-semibold">New set</h2>
        <p className="text-xs text-muted-foreground">
          Code picks the objects from the live data and computes what a right answer states; the model only words each
          question.
        </p>
        <span className="ml-auto flex items-center gap-2 text-xs text-muted-foreground">
          writes with
          <GenModelChip provider={options.provider} model={options.model} />
        </span>
      </header>

      <form
        className="grid gap-x-6 gap-y-4 p-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]"
        onSubmit={(e) => {
          e.preventDefault();
          if (!blocked) onStart({ ...s, size, layers: withinServed(counts, served) });
        }}
      >
        <div className="space-y-4">
          <CategoryFilter categories={options.categories} value={s.categories ?? null} onChange={pickCategories} />
          <LayerSliders
            layers={options.layer_info}
            served={served}
            sameObjectFollowUps={served === null || conversation}
            counts={counts}
            followUps={s.follow_ups}
            maxFollowUps={options.max_follow_ups}
            maxTotal={options.max_size}
            onCounts={setCounts}
            onFollowUps={(follow_ups) => set({ follow_ups })}
          />
        </div>

        <div className="flex min-w-0 flex-col gap-4">
          <ToolFilter tools={options.tools} groups={options.groups} value={s.tools} onChange={(tools) => set({ tools })} />
          <SubjectPicker value={s.subjects} max={options.max_subjects} onChange={(subjects) => set({ subjects })} />
          <div className="grid grid-cols-[8rem_minmax(0,1fr)] gap-3">
            <Field label="Seed" hint="same data and seed, same objects">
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
            <Field
            label={`Instruction (optional) · ${length}/${options.max_instruction}`}
            hint="Steers the wording, in French: tone, situation, vocabulary. It never changes the objects, the layers or the expected facts. No address, URL or phone."
          >
            <Textarea
              lang="fr"
              rows={3}
              maxLength={options.max_instruction}
              value={s.instruction ?? ""}
              placeholder={`e.g. « ${INSTRUCTION_EXAMPLES[0]} »`}
              onChange={(e) => set({ instruction: e.target.value === "" ? null : e.target.value })}
              className="min-h-16 text-sm"
            />
            </Field>
          </div>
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
              Write {total} question{total === 1 ? "" : "s"}
            </Button>
            <p className="text-xs text-muted-foreground">
              {blocked ?? "Reads René's data (read-only); writes evals/assistant/sets/<set>.yaml."}
            </p>
          </div>
          {error && <p className="text-xs text-bad">{error}</p>}
        </div>
      </form>

      {job && job.set && (
        <div className="space-y-3 border-t bg-muted/20 px-4 py-3">
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="font-mono font-medium">{job.set}</span>
            {job.running && <GenLabel className="animate-pulse">running</GenLabel>}
            {!job.running && !job.error && <GenLabel>written</GenLabel>}
            {!job.running && job.error && (
              <Badge variant="destructive" className="text-[11px]">
                failed
              </Badge>
            )}
            {job.settings && (
              <span className="text-muted-foreground tabular-nums">
                {job.settings.size + (job.settings.follow_ups ?? 0)} questions · seed {job.settings.seed}
              </span>
            )}
          </div>
          <RunProgress summary={jobSummary(job)} elapsed={job.seconds ?? 0} text={TEXT} mono />
        </div>
      )}
    </section>
  );
}
