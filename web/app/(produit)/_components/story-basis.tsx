"use client";

import type { Dictionary } from "@/lib/i18n/fr";
import { formatKey } from "@/lib/keys";
import { placeOf } from "@/lib/plan";
import type { Locale } from "@/lib/i18n/locale";
import type { StoryView } from "@/lib/product";
import { SEGMENTS, type Segment } from "@/lib/product";
import { usePlan } from "../priorisation/use-plan";
import { AiBlock, AiText } from "./ai";
import { FeedbackRef } from "./feedback-sheet";
import { CategoryBadge, FactorChips } from "./plan-parts";
import { SIGNAL_TEXT } from "./status";
import { Num, SectionLabel } from "./text";

/*
 * Why the story exists (review §8.6): the theme problem it solves (René's words, violet, « problème 2 sur 3 du
 * thème »), the needs it rests on (René's statement in violet, the customer's verbatim quotes neutral and quoted, each
 * feedback key opening the evidence side panel), code's counts beside them, and where its request stands in the plan
 * (the same factor chips as Priorisation). A story drafted before TV.1 has no needs: its evidence is in the checks.
 */
export function StoryBasis({ view, locale, t }: { view: StoryView; locale: Locale; t: Dictionary }) {
  const b = t.stories.basis;
  const needs = view.needs ?? [];
  const counts = view.counts;
  const segments = counts ? SEGMENTS.filter((s) => counts.segments[s]) : [];
  return (
    <div className="flex flex-col gap-5">
      {view.problem && (
        <section aria-labelledby={`story-problem-${view.story_id}`} className="flex flex-col gap-1.5">
          <SectionLabel id={`story-problem-${view.story_id}`}>{b.problem}</SectionLabel>
          <AiBlock>
            <p className="text-sm">{view.problem.text}</p>
          </AiBlock>
          <Num className="text-xs text-muted-foreground">{b.problemOf(view.problem.index, view.problem.of)}</Num>
        </section>
      )}

      <section aria-labelledby={`story-needs-${view.story_id}`} className="flex flex-col gap-2">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <SectionLabel id={`story-needs-${view.story_id}`}>{b.needs}</SectionLabel>
          {counts && (
            <span className="text-xs text-muted-foreground">
              <Num>{b.counts(counts.feedback, counts.accounts)}</Num>
              {segments.length > 0 &&
                ` · ${segments.map((s) => `${t.common.segments[s as Segment]} ${counts.segments[s]}`).join(" · ")}`}
            </span>
          )}
        </div>
        {view.new_since_draft != null && view.new_since_draft > 0 && (
          <p className={`text-xs ${SIGNAL_TEXT.attention}`}>{b.newSince(view.new_since_draft)}</p>
        )}
        {needs.length === 0 ? (
          <p className="text-sm text-muted-foreground">{b.needsNone}</p>
        ) : (
          <>
            <p className="text-xs text-muted-foreground">{b.needsHint}</p>
            <ul className="flex flex-col divide-y rounded-lg border">
              {needs.map((need) => (
                <li key={need.need_id} className="flex flex-col gap-1.5 p-3">
                  <p className="flex flex-wrap items-center gap-2">
                    <FeedbackRef id={need.ref.feedback_id} />
                    {need.module && <span className="text-xs text-muted-foreground">{b.module(need.module)}</span>}
                  </p>
                  <p className="text-sm">
                    <AiText lang="fr">{need.statement}</AiText>
                  </p>
                  {need.quotes.length > 0 && (
                    <div className="flex flex-col gap-1">
                      <span className="sr-only">{b.quotes}</span>
                      {need.quotes.map((quote) => (
                        <blockquote key={quote} lang="fr" className="border-l-2 border-border pl-3 text-sm text-muted-foreground">
                          « {quote} »
                        </blockquote>
                      ))}
                    </div>
                  )}
                </li>
              ))}
            </ul>
          </>
        )}
      </section>

      <PlanPlace view={view} locale={locale} t={t} />
    </div>
  );
}

/** Where its request stood when drafted (`story.basis`), and where it stands in the plan today. */
function PlanPlace({ view, locale, t }: { view: StoryView; locale: Locale; t: Dictionary }) {
  const b = t.stories.basis;
  const plan = usePlan(null);
  const place = view.request_id == null ? null : placeOf(plan.data, view.request_id);
  const feature = place?.lane === "feature" ? place.item : null;
  if (view.rank == null && !feature) return null;
  return (
    <section className="flex flex-col gap-1.5 text-sm">
      {view.rank != null && view.ranking_run_id != null && (
        <p className="text-xs text-muted-foreground">
          <Num>{b.rank(view.rank, formatKey("run", view.ranking_run_id))}</Num>
        </p>
      )}
      {feature && plan.data && (
        <div className="flex flex-col gap-1.5">
          <p className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
            {b.planNow} ·{" "}
            <Num className="text-foreground">{t.plan.panel.place(feature.position, plan.data.features.length)}</Num>
            <CategoryBadge category={feature.moscow.category} t={t} />
          </p>
          <FactorChips item={feature} locale={locale} t={t} />
        </div>
      )}
    </section>
  );
}
