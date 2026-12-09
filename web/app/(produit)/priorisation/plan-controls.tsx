"use client";

import type { ReactNode } from "react";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatNumber, formatPercent, type Locale } from "@/lib/i18n/locale";
import { HORIZON_MAX, HORIZON_MIN, type HorizonView } from "@/lib/plan";
import type { Lens } from "@/lib/strategy";
import { Num } from "../_components/text";

const NO_LENS = "none"; // Radix Select needs a non-empty value
const DEFAULT_HORIZON = "default";
const HORIZONS = Array.from({ length: HORIZON_MAX - HORIZON_MIN + 1 }, (_, i) => HORIZON_MIN + i);

/**
 * The plan's three settings, each saying in one line what it is and what it changes (TU.12): the lens (segment
 * weights in Reach, nothing else), the horizon (how many sprints the plan covers: what does not fit reads « Pas cet
 * horizon »), and the next-sprint line (what fits one sprint from the top of the plan, after the bug reserve). Every
 * number is the API's horizon, formatted: the trial one while the PO tries another number of sprints.
 */
export function PlanControls({
  lenses,
  lens,
  onLens,
  horizon,
  trial,
  onTrial,
  locale,
  t,
}: {
  lenses: readonly Lens[];
  lens: string | null;
  onLens: (lens: string | null) => void;
  /** The horizon shown: the preview's while a trial runs, else the plan's. */
  horizon: HorizonView | null;
  /** The number of sprints tried, null: the setting's. */
  trial: number | null;
  onTrial: (sprints: number | null) => void;
  locale: Locale;
  t: Dictionary;
}) {
  const e = t.plan.explain;
  const n = (value: number) => formatNumber(value, locale);
  return (
    <section aria-label={e.label} className="grid gap-x-6 gap-y-4 rounded-xl border bg-background p-4 md:grid-cols-3">
      <Setting label={t.plan.lens} explain={lens === null ? e.lensNone : e.lens}>
        <Select value={lens ?? NO_LENS} onValueChange={(v) => onLens(v === NO_LENS ? null : v)}>
          <SelectTrigger aria-label={t.plan.lens} className="w-full max-w-64">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value={NO_LENS}>{t.plan.lensNone}</SelectItem>
            {lenses.map((l) => (
              <SelectItem key={l.id} value={l.id} lang="fr">
                {l.name}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </Setting>
      <Setting
        label={t.plan.horizon}
        explain={horizon && e.horizon(horizon.sprints, n(horizon.sprint_points), n(horizon.total_points))}
      >
        <Select
          value={trial === null ? DEFAULT_HORIZON : String(trial)}
          onValueChange={(v) => onTrial(v === DEFAULT_HORIZON ? null : Number(v))}
          disabled={!horizon}
        >
          <SelectTrigger aria-label={t.plan.horizon} className="w-full max-w-48">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value={DEFAULT_HORIZON}>
              {horizon
                ? `${t.plan.horizonOption(horizon.default_sprints)} ${t.plan.horizonDefault}`
                : t.plan.horizonDefault}
            </SelectItem>
            {HORIZONS.filter((h) => h !== horizon?.default_sprints).map((h) => (
              <SelectItem key={h} value={String(h)}>
                {t.plan.horizonOption(h)}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </Setting>
      <Setting
        label={e.lineLabel}
        explain={
          horizon &&
          e.line(n(horizon.sprint_points), formatPercent(horizon.reserve_share, locale), n(horizon.next_sprint_points))
        }
      >
        <p className="flex h-8 items-center text-sm font-medium">
          {horizon && <Num>{t.plan.categoryPoints(n(horizon.next_sprint_points))}</Num>}
        </p>
      </Setting>
    </section>
  );
}

/** One setting: its name, its control or value, then the line that says what it changes. */
function Setting({ label, explain, children }: { label: string; explain: ReactNode; children: ReactNode }) {
  return (
    <div className="flex min-w-0 flex-col gap-1.5 text-sm">
      <span className="text-muted-foreground">{label}</span>
      {children}
      <p className="text-xs text-muted-foreground">{explain}</p>
    </div>
  );
}
