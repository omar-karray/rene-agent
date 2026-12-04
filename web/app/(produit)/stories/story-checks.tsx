"use client";

import type { ReactNode } from "react";
import type { Tone } from "@/lib/health";
import type { Dictionary } from "@/lib/i18n/fr";
import type { Estimate, GeneratedBy, InvestLevel, InvestVerdict, StoryView } from "@/lib/product";
import { AiBlock, AiChip } from "../_components/ai";
import { FeedbackRefs } from "../_components/feedback-sheet";
import { SignalBadge, StatusPill } from "../_components/status";
import { Num, SectionLabel } from "../_components/text";

/**
 * « Contrôles »: what the agent checked before the story reached the PO, read before approving (T7.3). INVEST as the
 * critic judged it, the relative estimate with the comparisons that explain it, and the evidence. Everything is as
 * the API stored it: levels, points, `passed`, `split_suggested` are code's (api/app/domain/invest.py,
 * estimation.py); this column only shows them. What the model wrote (the levels and their reasons, the points and
 * the comparisons that explain them) carries its violet chip and rule; code's verdicts stay neutral.
 */
export function StoryChecks({ view, edited, t }: { view: StoryView; edited: boolean; t: Dictionary }) {
  const c = t.stories.checks;
  return (
    <aside className="flex min-w-0 flex-col gap-4" aria-labelledby="story-checks">
      <div className="flex flex-col gap-0.5">
        <SectionLabel id="story-checks">{c.title}</SectionLabel>
        <p className="text-xs text-muted-foreground">{c.hint}</p>
      </div>
      <Block title={c.invest.title} by={view.invest && promptOf(view.generated_by, view.invest.prompt)}>
        {view.invest ? (
          <InvestCheck verdict={view.invest} edited={edited} t={t} />
        ) : (
          <Missing failure={view.invest_failure} failed={c.invest.failed} none={c.invest.none} t={t} />
        )}
      </Block>
      <Block title={c.estimate.title} by={view.estimate && promptOf(view.generated_by, view.estimate.prompt)}>
        {view.estimate ? (
          <EstimateCheck estimate={view.estimate} edited={edited} t={t} />
        ) : (
          <Missing failure={view.estimate_failure} failed={c.estimate.failed} none={c.estimate.none} t={t} />
        )}
      </Block>
      <Block title={c.evidence.title}>
        {view.story.evidence_ids.length === 0 ? (
          <p className="text-sm text-muted-foreground">{c.evidence.none}</p>
        ) : (
          <div className="flex flex-col gap-2">
            <p className="text-xs text-muted-foreground">{c.evidence.hint(view.story.evidence_ids.length)}</p>
            <FeedbackRefs ids={view.story.evidence_ids} />
          </div>
        )}
      </Block>
    </aside>
  );
}

/** The drafting run, narrowed to the one prompt that wrote this check (its stored ref). */
function promptOf(by: GeneratedBy | null | undefined, prompt: string): GeneratedBy {
  return by ? { ...by, prompts: [prompt] } : { provider: null, model: null, run_id: null, at: null, prompts: [prompt] };
}

/** `by`: the model wrote this check; undefined or null: nothing of the model's to show. */
function Block({ title, by, children }: { title: string; by?: GeneratedBy | null; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-3 rounded-xl border bg-background p-4">
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-sm font-semibold">{title}</h3>
        {by && <AiChip by={by} />}
      </div>
      {children}
    </section>
  );
}

/** A step that left nothing: its failure (the PO's words, the server's detail under it), or a story from before it. */
function Missing({
  failure,
  failed,
  none,
  t,
}: {
  failure: string | null;
  failed: string;
  none: string;
  t: Dictionary;
}) {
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

/** `edited`: the PO changed the words on screen (not sent yet); the verdict, like a stale one, is about the draft. */
function InvestCheck({ verdict, edited, t }: { verdict: InvestVerdict; edited: boolean; t: Dictionary }) {
  const i = t.stories.checks.invest;
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-col gap-1">
        <p className="flex flex-wrap items-center gap-2 text-sm font-medium">
          <SignalBadge signal={verdict.passed ? "ok" : "attention"}>
            {verdict.passed ? t.stories.list.invest.passed : t.stories.list.invest.review}
          </SignalBadge>
          <span>{verdict.passed ? i.passed(verdict.revisions) : i.notPassed(verdict.revisions)}</span>
        </p>
        <p className="text-xs text-muted-foreground">{i.rule}</p>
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
      <AiBlock>
      <ol className="flex flex-col divide-y">
        {verdict.criteria.map((c) => (
          <li key={c.key} className="flex gap-3 py-2 first:pt-0 last:pb-0">
            <span aria-hidden className="w-4 shrink-0">
              <Num className="text-base font-semibold">{i.letters[c.key]}</Num>
            </span>
            <div className="flex min-w-0 flex-1 flex-col gap-1">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-sm font-medium">{i.names[c.key]}</span>
                <StatusPill tone={LEVEL_TONE[c.level]} label={i.levels[c.level]} />
              </div>
              <p className="text-sm text-muted-foreground" lang="fr">
                {c.reason}
              </p>
              {c.fix && (
                <p className="text-sm">
                  <span className="font-medium">{i.fix}</span> <span lang="fr">{c.fix}</span>
                </p>
              )}
            </div>
          </li>
        ))}
      </ol>
      </AiBlock>
    </div>
  );
}

function EstimateCheck({ estimate, edited, t }: { estimate: Estimate; edited: boolean; t: Dictionary }) {
  const e = t.stories.checks.estimate;
  return (
    <div className="flex flex-col gap-3">
      <div className="flex items-baseline gap-2">
        <Num className="text-4xl leading-none font-semibold">{estimate.points}</Num>
        <span className="text-sm">
          {e.unit(estimate.points)} <span className="text-muted-foreground">{e.relative}</span>
        </span>
      </div>
      {(estimate.stale || edited) && <Caveat>{e.stale}</Caveat>}
      <AiBlock className="flex flex-col gap-3">
      <p className="text-sm">{estimate.rationale}</p>

      {estimate.comparisons.length > 0 && (
        <div className="flex flex-col gap-1.5">
          <h4 className="text-xs font-medium text-muted-foreground">{e.comparisons}</h4>
          <div className="overflow-x-auto rounded-lg border">
            <table className="w-full text-sm">
              <thead className="border-b bg-muted/40 text-left text-xs text-muted-foreground">
                <tr>
                  <th scope="col" className="px-2 py-1.5 font-medium">
                    {e.columns.relation}
                  </th>
                  <th scope="col" className="px-2 py-1.5 font-medium">
                    {e.columns.reference}
                  </th>
                  <th scope="col" className="px-2 py-1.5 text-right font-medium">
                    {e.columns.points}
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {/* In the order the API gives: the model's, over references ordered by similarity. */}
                {estimate.comparisons.map((c) => (
                  <tr key={c.reference_id} className="align-top">
                    <td className="px-2 py-1.5 whitespace-nowrap">{e.relations[c.relation]}</td>
                    <td className="px-2 py-1.5">
                      <p>
                        <Num className="text-xs text-muted-foreground">{c.reference_id}</Num>{" "}
                        <span lang="fr">{c.title}</span>
                      </p>
                      <p className="text-xs text-muted-foreground" lang="fr">
                        {c.why}
                      </p>
                    </td>
                    <td className="px-2 py-1.5 text-right">
                      <Num>{c.points}</Num>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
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
    </div>
  );
}

/** A caveat on a check (it describes the text before the PO's edits, a revision failed): attention, in words. */
function Caveat({ children }: { children: ReactNode }) {
  return <p className="rounded-md bg-warn-subtle px-2 py-1 text-xs text-warn">{children}</p>;
}
