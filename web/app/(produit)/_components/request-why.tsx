"use client";

import { Info } from "lucide-react";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import type { Dictionary } from "@/lib/i18n/fr";
import type { RankingItem } from "@/lib/product";
import { AiBlock, AiChip } from "./ai";
import { FeedbackRefs } from "./feedback-sheet";
import { SectionLabel } from "./text";

/*
 * Two pieces of a request's « Pourquoi ? », shared by Priorisation's panel (priorisation/why-sheet.tsx) and the
 * request view of the sheet (request-detail.tsx): the model's explanation (violet, with its run) and the evidence
 * as « #id » chips that open each feedback in the same sheet.
 */

export function Rationale({ item, t }: { item: RankingItem; t: Dictionary }) {
  return (
    <section aria-labelledby="why-rationale" className="flex flex-col gap-2">
      <div className="flex items-center gap-1.5">
        <SectionLabel id="why-rationale">{t.ranking.rationale}</SectionLabel>
        {item.rationale && <AiChip by={item.generated_by} showRun />}
        {item.rationale && item.rationale_stale && (
          <Tooltip>
            <TooltipTrigger asChild>
              <button
                type="button"
                className="rounded-full text-muted-foreground outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
                aria-label={`${t.ranking.staleQuiet}. ${t.ranking.rationaleStale}`}
              >
                <Info className="size-3.5" aria-hidden />
              </button>
            </TooltipTrigger>
            <TooltipContent className="max-w-xs">{t.ranking.rationaleStale}</TooltipContent>
          </Tooltip>
        )}
      </div>
      {item.rationale ? (
        <AiBlock>
          <p className="text-sm leading-relaxed">{item.rationale}</p>
        </AiBlock>
      ) : (
        <p className="text-sm text-muted-foreground">{t.ranking.rationaleMissing}</p>
      )}
    </section>
  );
}

export function Evidence({ item, t }: { item: RankingItem; t: Dictionary }) {
  const e = t.ranking.evidence;
  const groups: [string, string[]][] = [
    [e.impact, item.impact.cited_feedback_ids],
    [e.rationale, item.rationale_cited_ids],
    [e.relayed, item.relayed_by_staff],
    [e.suspicious, item.suspicious_excluded],
  ];
  const shown = groups.filter(([, ids]) => ids.length > 0);
  return (
    <section aria-labelledby="why-evidence" className="flex flex-col gap-2">
      <SectionLabel id="why-evidence">{e.title}</SectionLabel>
      {shown.length === 0 ? (
        <p className="text-sm text-muted-foreground">{e.none}</p>
      ) : (
        <dl className="flex flex-col gap-2">
          {shown.map(([label, ids]) => (
            <div key={label} className="flex flex-col gap-1">
              <dt className="text-xs text-muted-foreground">{label}</dt>
              <dd>
                <FeedbackRefs ids={ids} />
              </dd>
            </div>
          ))}
        </dl>
      )}
    </section>
  );
}
