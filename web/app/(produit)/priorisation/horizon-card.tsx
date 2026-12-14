"use client";

import type { Dictionary } from "@/lib/i18n/fr";
import { formatNumber, type Locale } from "@/lib/i18n/locale";
import { capacityBar, type BarSegment, type PlanView } from "@/lib/plan";
import type { CommittedForm } from "@/lib/plan-columns";
import { cn } from "@/lib/utils";
import { Num } from "../_components/text";

/** Each segment's fill: the committed categories from solid to light, what is free hollow, the bug reserve hatched. */
const FILL: Record<BarSegment["kind"], string> = {
  must: "bg-foreground/75",
  should: "bg-foreground/45",
  could: "bg-foreground/20",
  free: "bg-background ring-1 ring-border ring-inset",
  reserve:
    "bg-bad-subtle bg-[repeating-linear-gradient(135deg,transparent_0_4px,color-mix(in_oklab,var(--color-bad)_35%,transparent)_4px_6px)]",
};

/**
 * The capacity head, the plan frame's first line (rev 2 « Tableau », the library's Capacity meter): the horizon in one
 * computed sentence with what is committed on the right (shorter on a narrow table, gone under 760 px), the meter
 * (Must, Should, Could, what is free, the bug reserve hatched, 1 px between segments) with the next-sprint marker and
 * its label above, then the legend. A trial horizon (a what-if) redraws it from the trial plan, outlined dashed in the
 * simulation's blue. Every number is the API's.
 */
export function CapacityHead({
  plan,
  trial,
  committed,
  locale,
  t,
}: {
  plan: PlanView;
  /** The plan under the trial horizon while the PO tries another number of sprints. */
  trial: PlanView | null;
  committed: CommittedForm;
  locale: Locale;
  t: Dictionary;
}) {
  const c = t.plan.capacity;
  const n = (value: number) => formatNumber(value, locale);
  const shown = trial ?? plan;
  const { horizon } = shown;
  const { segments, cutShare } = capacityBar(shown);
  const sentence = (trial ? t.plan.horizonTrialSentence : t.plan.horizonSentence)(
    horizon.sprints,
    n(horizon.total_points),
    n(horizon.reserve_points),
    n(horizon.feature_points),
  );
  return (
    <section aria-label={c.label} className="flex flex-col gap-1.5 px-4 pt-3 pb-2.5">
      <div className="flex items-baseline justify-between gap-4 font-mono text-[11px]">
        <h2 className={cn("min-w-0 truncate font-medium", trial && "text-info")}>
          {sentence}
        </h2>
        {committed && (
          <span className="shrink-0 text-muted-foreground tabular-nums">
            {committed === "long"
              ? c.committed(n(shown.capacity.committed), n(horizon.feature_points))
              : t.plan.committedShort(n(shown.capacity.committed), n(horizon.feature_points))}
          </span>
        )}
      </div>
      <div className="relative pt-4">
        <div
          role="img"
          aria-label={`${c.label}. ${segments.map((s) => c.segment(c.segments[s.kind], n(s.points))).join(", ")}`}
          className={cn("flex h-2 w-full gap-px", trial && "rounded-sm outline-1 outline-offset-2 outline-info outline-dashed")}
        >
          {segments.map((s) => (
            <span
              key={s.kind}
              title={c.segment(c.segments[s.kind], n(s.points))}
              className={cn("h-full first:rounded-l-sm last:rounded-r-sm", FILL[s.kind])}
              style={{ width: `${s.share * 100}%` }}
            />
          ))}
        </div>
        {cutShare > 0 && (
          <div className="pointer-events-none absolute inset-y-0" style={{ left: `${cutShare * 100}%` }}>
            <span className="absolute top-0 -translate-x-1/2 font-mono text-[11px] leading-none whitespace-nowrap text-info">
              <Num>{t.plan.nextSprint(n(horizon.next_sprint_points))}</Num>
            </span>
            <span className="absolute top-3 bottom-0 w-0.5 -translate-x-1/2 bg-info" aria-hidden />
          </div>
        )}
      </div>
      <ul className="flex flex-wrap gap-x-4 gap-y-1 font-mono text-[11px] text-muted-foreground">
        {segments.map((s) => (
          <li key={s.kind} className="flex items-center gap-1.5">
            <span className={cn("size-2 rounded-[2px]", FILL[s.kind])} aria-hidden />
            <Num>{`${c.segments[s.kind]} ${n(s.points)}`}</Num>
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
