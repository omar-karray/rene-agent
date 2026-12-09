"use client";

import type { Dictionary } from "@/lib/i18n/fr";
import { formatNumber, type Locale } from "@/lib/i18n/locale";
import { capacityBar, type BarSegment, type HorizonView, type PlanView } from "@/lib/plan";
import { cn } from "@/lib/utils";
import { SignalBadge } from "../_components/status";
import { Num } from "../_components/text";

/** Each segment's fill: the committed categories from solid to light, what is free hollow, the bug reserve hatched. */
const FILL: Record<BarSegment["kind"], string> = {
  must: "bg-foreground/75",
  should: "bg-foreground/45",
  could: "bg-foreground/20",
  free: "bg-background",
  reserve: "bg-bad-subtle bg-[repeating-linear-gradient(135deg,transparent_0_4px,color-mix(in_oklab,var(--color-bad)_25%,transparent)_4px_6px)]",
};

/**
 * The horizon (review §7.5 point 1): one computed sentence, then the stacked capacity bar (Must, Should, Could, what is
 * free, the bug reserve) with the next-sprint line marked on it, and its legend. A trial horizon (a what-if) shows its
 * own sentence; the bar stays the saved plan's, since the preview answers the horizon and the moves, not a capacity.
 */
export function HorizonCard({
  plan,
  trial,
  locale,
  t,
}: {
  plan: PlanView;
  /** The preview's horizon while the PO tries another number of sprints. */
  trial: HorizonView | null;
  locale: Locale;
  t: Dictionary;
}) {
  const c = t.plan.capacity;
  const n = (value: number) => formatNumber(value, locale);
  const shown = trial ?? plan.horizon;
  const { segments, cutShare } = capacityBar(plan);
  return (
    <section aria-labelledby="plan-horizon" className="flex flex-col gap-3 rounded-xl border bg-background p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <h2 id="plan-horizon" className="text-sm font-medium">
          <Num>
            {t.plan.horizonSentence(
              shown.sprints,
              n(shown.total_points),
              n(shown.reserve_points),
              n(shown.feature_points),
            )}
          </Num>
        </h2>
        <span className="text-xs text-muted-foreground">
          <Num>{c.committed(n(plan.capacity.committed), n(plan.horizon.feature_points))}</Num>
        </span>
      </div>
      {trial && (
        <p>
          <SignalBadge signal="info">{t.plan.horizonTrial}</SignalBadge>
        </p>
      )}
      <div className="relative pt-5">
        <div
          role="img"
          aria-label={`${c.label}. ${segments.map((s) => c.segment(c.segments[s.kind], n(s.points))).join(", ")}`}
          className="flex h-4 w-full overflow-hidden rounded-md border"
        >
          {segments.map((s) => (
            <span
              key={s.kind}
              title={c.segment(c.segments[s.kind], n(s.points))}
              className={cn("h-full border-r last:border-r-0", FILL[s.kind])}
              style={{ width: `${s.share * 100}%` }}
            />
          ))}
        </div>
        {cutShare > 0 && (
          <div className="pointer-events-none absolute inset-y-0" style={{ left: `${cutShare * 100}%` }}>
            <span className="absolute top-0 -translate-x-1/2 text-[10px] whitespace-nowrap text-info">
              <Num>{t.plan.nextSprint(n(shown.next_sprint_points))}</Num>
            </span>
            <span className="absolute top-4 bottom-0 w-0.5 -translate-x-1/2 bg-info" aria-hidden />
          </div>
        )}
      </div>
      <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
        {segments.map((s) => (
          <li key={s.kind} className="flex items-center gap-1.5">
            <span className={cn("size-2.5 rounded-sm border", FILL[s.kind])} aria-hidden />
            <Num>{c.segment(c.segments[s.kind], n(s.points))}</Num>
          </li>
        ))}
        <li className="flex items-center gap-1.5">
          <span className="h-2.5 w-0.5 bg-info" aria-hidden />
          {c.cut}
        </li>
      </ul>
    </section>
  );
}
