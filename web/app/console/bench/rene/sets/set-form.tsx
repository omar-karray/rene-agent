"use client";

import { Dices } from "lucide-react";
import { useEffect, useState } from "react";
import { GenLabel } from "@/components/generated";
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
import { ActionHint } from "@/components/bench/action-hint";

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

/** The generator's last run: its set, its state, its five steps live (the generator modal's progress). */
export function JobProgress({ job }: { job: Job }) {
  return (
    <div className="space-y-3 rounded-lg border bg-muted/20 px-4 py-3">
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

/** What René's inputs say now: the settings the generator takes, and why they cannot send (null: they can). */
export type SetFormState = { settings: SetSettings; blocked: string | null };

/*
 * René's generator inputs (lane F, TC.26: the set aimed four ways that intersect, golden categories as chips, layers
 * as sliders with « Auto » and « None » presets, tools, subjects; then the follow-ups, the PO's instruction and the
 * seed), inside the bench's generator modal (`components/bench/sets/generator-dialog.tsx`, round 4), which adds the
 * model, its parameters, the folder, the prompt preview and « Generate ». The sliders are counts: the settings carry
 * them with their total as `size`, so the API deals them exactly. Each change is told to the modal (`onChange`).
 */
export function SetForm({
  options,
  running,
  onChange,
}: {
  options: Options;
  /** A set is being written now (one at a time). */
  running: boolean;
  onChange: (state: SetFormState) => void;
}) {
  const canAct = useCanAct();
  const [s, setS] = useState<SetSettings>(options.defaults);
  const set = (patch: Partial<SetSettings>) => setS((old) => ({ ...old, ...patch }));
  const [counts, setCounts] = useState<Record<Layer, number>>(() => dealCounts(options.layers, options.defaults.size));
  const size = countOf(counts);
  const total = size + s.follow_ups;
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
  const settings: SetSettings = { ...s, size, layers: withinServed(counts, served) };
  const told = JSON.stringify({ settings, blocked });
  // The modal holds what the inputs say: told on each change (a prop's callback, not this form's state).
  useEffect(() => {
    onChange(JSON.parse(told) as SetFormState);
  }, [told]); // eslint-disable-line react-hooks/exhaustive-deps -- `onChange` is the modal's setter, `told` all it reads

  return (
    <section className="rounded-lg border bg-background" aria-label={W.title}>
      <header className="flex flex-wrap items-center gap-x-4 gap-y-1 border-b px-4 py-2">
        <h3 className="text-sm font-medium">{W.heading}</h3>
        <p className="text-xs text-muted-foreground">{W.intro}</p>
        <span className="ml-auto text-xs text-muted-foreground tabular-nums">{W.total(total)}</span>
      </header>

      <div className="grid gap-x-6 gap-y-4 p-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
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
                <ActionHint hint={W.randomSeed}>
                  <Button
                    type="button"
                    variant="outline"
                    size="icon"
                    className="size-8 shrink-0"
                    aria-label={W.randomSeed}
                    onClick={() => set({ seed: Math.floor(Math.random() * 100_000) })}
                  >
                    <Dices aria-hidden />
                  </Button>
                </ActionHint>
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
          <p className="mt-auto text-xs text-muted-foreground">{W.writes}</p>
        </div>
      </div>
    </section>
  );
}
