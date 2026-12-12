"use client";

import type { ReactNode } from "react";
import { Fold } from "@/components/kit/panel/fold";
import type { Tone } from "@/lib/health";
import type { Dictionary } from "@/lib/i18n/fr";
import type { Estimate, InvestCriterion, InvestLevel, InvestVerdict, StoryView } from "@/lib/product";
import { checkStrip } from "@/lib/stories";
import { cn } from "@/lib/utils";
import { AiBlock } from "./ai";
import { ReviewSection } from "./review-parts";
import { SignalBadge, StatusPill } from "./status";
import { Num } from "./text";

/**
 * « Contrôles » (design-2/stories/spec.md, board 3, 7): what the agent checked before the story reached the PO, in one
 * strip. The six INVEST letters with code's verdict beside them; only the fragile and KO criteria open, with René's
 * « Piste »; the OK ones folded. Then the estimate, a big neutral number with René's reason, the split suggestion when
 * code says so, and the comparisons folded. Levels, points, `passed` and `split_suggested` are code's
 * (api/app/stories/review/invest.py, estimation/scale.py); René's words carry his violet rule.
 */
export function StoryChecks({ view, edited, t }: { view: StoryView; edited: boolean; t: Dictionary }) {
  const c = t.stories.checks;
  return (
    <ReviewSection id={`story-checks-${view.story_id}`} title={t.stories.sections.checks}>
      <div className="flex flex-col gap-4">
        {view.invest ? (
          <InvestStrip verdict={view.invest} edited={edited} t={t} />
        ) : (
          <Missing failure={view.invest_failure} failed={c.invest.failed} none={c.invest.none} t={t} />
        )}
        {view.estimate ? (
          <EstimateBlock estimate={view.estimate} edited={edited} t={t} />
        ) : (
          <Missing failure={view.estimate_failure} failed={c.estimate.failed} none={c.estimate.none} t={t} />
        )}
      </div>
    </ReviewSection>
  );
}

/** A step that left nothing: its failure (the PO's words, the server's detail under it), or a story from before it. */
function Missing({ failure, failed, none, t }: { failure: string | null; failed: string; none: string; t: Dictionary }) {
  if (!failure) return <p className="text-sm text-muted-foreground">{none}</p>;
  return (
    <div className="rounded-md border border-warn-line bg-warn-subtle px-3 py-2 text-sm text-warn">
      <p>{failed}</p>
      <p className="mt-0.5 text-xs opacity-75" lang="en">
        {t.common.technicalDetail} {failure}
      </p>
    </div>
  );
}

const LEVEL_TONE: Record<InvestLevel, Tone> = { ok: "ok", fragile: "warn", ko: "bad" };
const LETTER_LOOK: Record<InvestLevel, string> = {
  ok: "border-border text-foreground",
  fragile: "border-warn-line bg-warn-subtle text-warn",
  ko: "border-bad-dot/40 bg-bad-subtle text-bad",
};

/** `edited`: the PO changed the words on screen (not sent yet); the verdict, like a stale one, is about the draft. */
function InvestStrip({ verdict, edited, t }: { verdict: InvestVerdict; edited: boolean; t: Dictionary }) {
  const i = t.stories.checks.invest;
  const { open, ok } = checkStrip(verdict.criteria);
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
        <ol className="flex gap-1" aria-label={i.title}>
          {verdict.criteria.map((c) => (
            <li
              key={c.key}
              title={`${i.names[c.key]} · ${i.levels[c.level]}`}
              className={cn(
                "flex size-7 items-center justify-center rounded-md border font-mono text-sm font-semibold",
                LETTER_LOOK[c.level],
              )}
            >
              <span aria-hidden>{i.letters[c.key]}</span>
              <span className="sr-only">{`${i.names[c.key]} : ${i.levels[c.level]}`}</span>
            </li>
          ))}
        </ol>
        <SignalBadge signal={verdict.passed ? "ok" : "attention"} title={t.stories.row.facts.investTitle[verdict.passed ? "passed" : "review"]}>
          {t.stories.row.facts.invest[verdict.passed ? "passed" : "review"]}
        </SignalBadge>
        <span className="text-xs text-muted-foreground">
          {verdict.passed ? i.passed(verdict.revisions) : i.notPassed(verdict.revisions)}
        </span>
      </div>
      {(verdict.stale || edited) && <Caveat>{i.stale}</Caveat>}
      {verdict.revise_failure && (
        <Caveat>
          {i.reviseFailed}{" "}
          <span className="opacity-75" lang="en">
            {t.common.technicalDetail} {verdict.revise_failure}
          </span>
        </Caveat>
      )}
      {open.length > 0 && (
        <AiBlock>
          <ul className="flex flex-col gap-3">
            {open.map((c) => (
              <Criterion key={c.key} criterion={c} t={t} />
            ))}
          </ul>
        </AiBlock>
      )}
      {ok.length > 0 && (
        <Fold label={t.stories.strip.okFolded(ok.length)} summary={ok.map((c) => i.letters[c.key]).join(" ")}>
          <AiBlock>
            <ul className="flex flex-col gap-3">
              {ok.map((c) => (
                <Criterion key={c.key} criterion={c} t={t} />
              ))}
            </ul>
          </AiBlock>
        </Fold>
      )}
    </div>
  );
}

function Criterion({ criterion: c, t }: { criterion: InvestCriterion; t: Dictionary }) {
  const i = t.stories.checks.invest;
  return (
    <li className="flex flex-col gap-1">
      <p className="flex flex-wrap items-center gap-2 text-sm font-medium">
        <Num className="w-4">{i.letters[c.key]}</Num>
        {i.names[c.key]}
        <StatusPill tone={LEVEL_TONE[c.level]} label={i.levels[c.level]} />
      </p>
      <p className="pl-6 text-sm text-muted-foreground" lang="fr">
        {c.reason}
      </p>
      {c.fix && (
        <p className="pl-6 text-sm">
          <span className="font-medium">{i.fix}</span> <span lang="fr">{c.fix}</span>
        </p>
      )}
    </li>
  );
}

function EstimateBlock({ estimate, edited, t }: { estimate: Estimate; edited: boolean; t: Dictionary }) {
  const e = t.stories.checks.estimate;
  const s = t.stories.strip;
  return (
    <div className="flex flex-col gap-3 border-t pt-4">
      <div className="flex items-start gap-4">
        <div className="flex shrink-0 flex-col items-center">
          <Num className="text-4xl leading-none font-semibold">{estimate.points}</Num>
          <span className="mt-1 text-xs text-muted-foreground">{e.unit(estimate.points)}</span>
        </div>
        <div className="flex min-w-0 flex-col gap-1">
          <p className="text-xs text-muted-foreground">{e.relative}</p>
          <AiBlock>
            <p className="text-sm">{estimate.rationale}</p>
          </AiBlock>
        </div>
      </div>
      {(estimate.stale || edited) && <Caveat>{e.stale}</Caveat>}
      {estimate.split_suggested && (
        <div className="flex flex-col gap-1.5 rounded-md border border-warn-line bg-warn-subtle px-3 py-2 text-sm text-warn">
          <p className="font-medium">{e.split(estimate.split_threshold)}</p>
          {estimate.split.length === 0 ? (
            <p>{e.splitEmpty}</p>
          ) : (
            <ol className="list-decimal pl-5" lang="fr">
              {estimate.split.map((title, index) => (
                <li key={index}>{title}</li>
              ))}
            </ol>
          )}
        </div>
      )}
      {(estimate.comparisons.length > 0 || estimate.drivers.length > 0) && (
        <Fold label={e.comparisons} summary={s.comparisonsCount(estimate.comparisons.length)}>
          <AiBlock className="flex flex-col gap-3">
            {estimate.comparisons.length > 0 && (
              <ul className="flex flex-col divide-y rounded-lg border text-sm">
                {/* In the order the API gives: the model's, over references ordered by similarity. */}
                {estimate.comparisons.map((c) => (
                  <li key={c.reference_id} className="flex items-start gap-3 px-3 py-2">
                    <span className="w-28 shrink-0 text-xs text-muted-foreground">{e.relations[c.relation]}</span>
                    <span className="flex min-w-0 flex-1 flex-col">
                      <span>
                        <Num className="text-xs text-muted-foreground">{c.reference_id}</Num> <span lang="fr">{c.title}</span>
                      </span>
                      <span className="text-xs text-muted-foreground" lang="fr">
                        {c.why}
                      </span>
                    </span>
                    <Num className="shrink-0">{c.points}</Num>
                  </li>
                ))}
              </ul>
            )}
            {estimate.drivers.length > 0 && (
              <div className="flex flex-col gap-1.5">
                <h4 className="text-xs font-medium text-muted-foreground">{e.drivers}</h4>
                <ul className="flex flex-col gap-1.5">
                  {estimate.drivers.map((d, index) => (
                    <li key={index} className="flex gap-2 text-sm">
                      <SignalBadge signal="neutral">{e.areas[d.area]}</SignalBadge>
                      <span lang="fr">{d.why}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </AiBlock>
        </Fold>
      )}
    </div>
  );
}

/** A caveat on a check (it describes the text before the PO's edits, a revision failed): attention, in words. */
function Caveat({ children }: { children: ReactNode }) {
  return <p className="rounded-md bg-warn-subtle px-2 py-1 text-xs text-warn">{children}</p>;
}
