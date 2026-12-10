"use client";

import { Dices, LoaderCircle, Sparkles } from "lucide-react";
import { useState } from "react";
import { GEN_ACTION, GenLabel, GenModelChip } from "@/components/generated";
import { RunProgress, type RunProgressText } from "@/components/run-progress";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { useCanAct } from "@/app/console/_components/can-act";
import { READ_ONLY_TITLE } from "@/lib/account";
import type { Category, Job, Layer, Options, SetSettings } from "./api";
import { countOf, dealCounts, jobSummary, needsFollowUps, servedLayers, withinServed } from "./aim";
import { CategoryFilter, Field, LayerSliders, SubjectPicker, ToolFilter } from "./aim-controls";
import { RENE_SETS } from "./words";

const W = RENE_SETS.generator;
const SEED_MAX = 2 ** 31 - 1;

const PROGRESS: RunProgressText = {
  step: (node) => node,
  states: W.job.states,
  calls: () => "",
  elapsed: W.job.seconds,
  duration: W.job.seconds,
  error: W.job.error,
};

/** Why the form cannot send now, or null: it can. */
export function blockedReason(
  options: Options,
  { canAct, size, followUps, conversation, instruction, running }: {
    canAct: boolean;
    size: number;
    followUps: number;
    conversation: boolean;
    instruction: number;
    running: boolean;
  },
): string | null {
  if (!canAct) return READ_ONLY_TITLE;
  if (size < options.min_size) return W.blocked.empty;
  if (conversation && followUps === 0) return W.blocked.followUps;
  if (size + followUps > options.max_size) return W.blocked.tooMany(options.max_size);
  if (instruction > options.max_instruction) return W.blocked.tooLong(options.max_instruction);
  if (running) return W.blocked.running;
  return null;
}

/** The generator's last run: its set, its state, its five steps live. */
function JobProgress({ job }: { job: Job }) {
  return (
    <div className="space-y-3 border-t bg-muted/20 px-4 py-3">
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <span className="font-mono font-medium">{job.set}</span>
        {job.running && <GenLabel className="animate-pulse">{W.job.running}</GenLabel>}
        {!job.running && !job.error && <GenLabel>{W.job.written}</GenLabel>}
        {!job.running && job.error && (
          <Badge variant="destructive" className="text-[11px]">
            {W.job.failed}
          </Badge>
        )}
        {job.settings && (
          <span className="text-muted-foreground tabular-nums">
            {W.job.settings(job.settings.size + (job.settings.follow_ups ?? 0), job.settings.seed)}
          </span>
        )}
      </div>
      <RunProgress summary={jobSummary(job)} elapsed={job.seconds ?? 0} text={PROGRESS} mono />
    </div>
  );
}

/*
 * René's generator form (lane F, TC.26: the set aimed four ways that intersect, golden categories as chips, layers as
 * sliders with « Auto » and « None » presets, tools, subjects; then the follow-ups, the PO's instruction and the seed)
 * and the live progress of the set (the graph's five steps, the last but one its title, polled from
 * `GET /console/question-sets/job` by the page). The sliders are counts: the form sends them with their total as
 * `size`, so the API deals them exactly. One set at a time: the API refuses a second with 409. It sits in the bench's
 * generator card (`components/bench/sets/generator-card.tsx`).
 */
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
  const canAct = useCanAct();
  const [s, setS] = useState<SetSettings>(options.defaults);
  const set = (patch: Partial<SetSettings>) => setS((old) => ({ ...old, ...patch }));
  const [counts, setCounts] = useState<Record<Layer, number>>(() => dealCounts(options.layers, options.defaults.size));
  const size = countOf(counts);
  const total = size + s.follow_ups;
  const running = starting || job?.running === true || options.running;
  const served = servedLayers(options.categories, s.categories);
  const conversation = needsFollowUps(options.categories, s.categories);
  // Picking categories holds the layers none of them serves at 0; conversation raises the follow-ups from 0 to 1.
  const pickCategories = (categories: Category[] | null) => {
    setCounts((old) => withinServed(old, servedLayers(options.categories, categories)));
    const raise = needsFollowUps(options.categories, categories) && s.follow_ups === 0;
    set({ categories, ...(raise ? { follow_ups: 1 } : {}) });
  };
  const length = s.instruction?.length ?? 0;
  const blocked = blockedReason(options, { canAct, size, followUps: s.follow_ups, conversation, instruction: length, running });

  return (
    <section className="rounded-xl border bg-background" aria-label={W.title}>
      <header className="flex flex-wrap items-center gap-x-4 gap-y-1 border-b px-4 py-3">
        <h2 className="text-sm font-semibold">{W.heading}</h2>
        <p className="text-xs text-muted-foreground">{W.intro}</p>
        <span className="ml-auto flex items-center gap-2 text-xs text-muted-foreground">
          {W.writesWith}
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
            <Field label={W.seed} hint={W.seedHint}>
              <span className="flex gap-1">
                <Input
                  type="number"
                  min={0}
                  value={s.seed}
                  onChange={(e) => set({ seed: Math.min(Math.max(Math.trunc(e.target.valueAsNumber) || 0, 0), SEED_MAX) })}
                  className="h-8 tabular-nums"
                />
                <Button
                  type="button"
                  variant="outline"
                  size="icon"
                  className="size-8 shrink-0"
                  title={W.randomSeed}
                  aria-label={W.randomSeed}
                  onClick={() => set({ seed: Math.floor(Math.random() * 100_000) })}
                >
                  <Dices aria-hidden />
                </Button>
              </span>
            </Field>
            <Field label={W.instruction(length, options.max_instruction)} hint={W.instructionHint}>
              <Textarea
                lang="fr"
                rows={3}
                maxLength={options.max_instruction}
                value={s.instruction ?? ""}
                placeholder={W.instructionPlaceholder(W.examples[0])}
                onChange={(e) => set({ instruction: e.target.value === "" ? null : e.target.value })}
                className="min-h-16 text-sm"
              />
            </Field>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {W.examples.map((example) => (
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
              {W.submit(total)}
            </Button>
            <p className="text-xs text-muted-foreground">{blocked ?? W.writes}</p>
          </div>
          {error && <p className="text-xs text-bad">{error}</p>}
        </div>
      </form>

      {job?.set && <JobProgress job={job} />}
    </section>
  );
}
