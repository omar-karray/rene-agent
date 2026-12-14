"use client";

import type { ReactNode } from "react";
import { CircleHelp, Play } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatNumber, formatPercent, type Locale } from "@/lib/i18n/locale";
import { HORIZON_MAX, HORIZON_MIN, type HorizonView } from "@/lib/plan";
import type { Lens, Strategy } from "@/lib/strategy";
import { LensExplainer } from "./lens-explainer";

const NO_LENS = "none"; // Radix Select needs a non-empty value
const DEFAULT_HORIZON = "default";
const HORIZONS = Array.from({ length: HORIZON_MAX - HORIZON_MIN + 1 }, (_, i) => HORIZON_MIN + i);

/**
 * The plan's toolbar (rev 2 « Tableau »): one line, the settings on the left (the lens, the horizon: any other
 * number of sprints is a trial, never saved; « ? » says what each one changes), the run on the right (its status and
 * « Relancer la priorisation », the page's one action of its own). Under 1 000 px of content it takes two lines: the
 * settings, then the run. Every number in « ? » is the API's horizon, formatted: the trial one while it runs.
 */
export function PlanToolbar({
  lenses,
  lens,
  onLens,
  horizon,
  trial,
  onTrial,
  strategy,
  status,
  onRun,
  running,
  locale,
  t,
}: {
  lenses: readonly Lens[];
  lens: string | null;
  onLens: (lens: string | null) => void;
  /** The horizon shown: the trial plan's while a trial runs, else the plan's. */
  horizon: HorizonView | null;
  /** The number of sprints tried, null: the setting's. */
  trial: number | null;
  onTrial: (sprints: number | null) => void;
  /** The canon, for the lens's weights and key results in « ? ». */
  strategy: Strategy | undefined;
  /** The run's status (`RunStatus`). */
  status: ReactNode;
  onRun: () => void;
  /** A run is going (or starting): the button waits. */
  running: boolean;
  locale: Locale;
  t: Dictionary;
}) {
  const selected = lenses.find((l) => l.id === lens) ?? null;
  return (
    <div className="@container/toolbar">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-3">
        <div className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-2">
          <label className="flex items-center gap-2 text-xs text-muted-foreground">
            {t.plan.lensShort}
            <Select value={lens ?? NO_LENS} onValueChange={(v) => onLens(v === NO_LENS ? null : v)}>
              <SelectTrigger aria-label={t.plan.lens} size="sm" className="w-48 text-foreground">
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
          </label>
          <label className="flex items-center gap-2 text-xs text-muted-foreground">
            {t.plan.horizon}
            <Select
              value={trial === null ? DEFAULT_HORIZON : String(trial)}
              onValueChange={(v) => onTrial(v === DEFAULT_HORIZON ? null : Number(v))}
              disabled={!horizon}
            >
              <SelectTrigger aria-label={t.plan.horizon} size="sm" className="w-40 text-foreground">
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
          </label>
          <HowToRead horizon={horizon} lens={selected} strategy={strategy} locale={locale} t={t} />
        </div>
        <div className="ml-auto flex min-w-0 items-center gap-3 @max-[62.5rem]/toolbar:w-full @max-[62.5rem]/toolbar:justify-between">
          {status}
          <Button size="sm" onClick={onRun} disabled={running} title={t.plan.runHint} className="disabled:opacity-50">
            <Play aria-hidden />
            {t.plan.run}
          </Button>
        </div>
      </div>
    </div>
  );
}

/** « ? »: what each setting changes, in one sentence each, and the chosen lens's weights and key results. */
function HowToRead({
  horizon,
  lens,
  strategy,
  locale,
  t,
}: {
  horizon: HorizonView | null;
  lens: Lens | null;
  strategy: Strategy | undefined;
  locale: Locale;
  t: Dictionary;
}) {
  const e = t.plan.explain;
  const n = (value: number) => formatNumber(value, locale);
  return (
    <Popover>
      <PopoverTrigger asChild>
        <button
          type="button"
          aria-label={t.plan.help}
          title={t.plan.help}
          className="inline-flex size-6 items-center justify-center rounded-full text-muted-foreground outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring/50"
        >
          <CircleHelp className="size-3.5" aria-hidden />
        </button>
      </PopoverTrigger>
      <PopoverContent className="flex w-[28rem] max-w-[calc(100vw-2rem)] flex-col gap-3 text-sm">
        <dl className="flex flex-col gap-2.5">
          <Explained label={t.plan.lens}>{lens === null ? e.lensNone : e.lens}</Explained>
          {horizon && (
            <>
              <Explained label={t.plan.horizon}>
                {e.horizon(horizon.sprints, n(horizon.sprint_points), n(horizon.total_points))}
              </Explained>
              <Explained label={e.lineLabel}>
                {e.line(
                  n(horizon.sprint_points),
                  formatPercent(horizon.reserve_share, locale),
                  n(horizon.next_sprint_points),
                )}
              </Explained>
            </>
          )}
          <Explained label={t.plan.views.features}>{t.plan.featuresHint}</Explained>
          <Explained label={t.plan.views.bugs}>{t.plan.bugsHint}</Explained>
        </dl>
        {lens && strategy && <LensExplainer lens={lens} strategy={strategy} locale={locale} t={t} />}
      </PopoverContent>
    </Popover>
  );
}

function Explained({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-0.5">
      <dt className="text-xs font-medium text-muted-foreground">{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}
