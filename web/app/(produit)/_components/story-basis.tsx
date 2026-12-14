"use client";

import { EvidenceItem } from "@/components/kit/panel/evidence-item";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatKey } from "@/lib/keys";
import type { NeedCited, StoryView } from "@/lib/product";
import { AiBlock, AiText } from "./ai";
import { FeedbackRef, FeedbackRefs } from "./feedback-sheet";
import { ReviewSection } from "./review-parts";
import { SIGNAL_TEXT } from "./status";
import { Num } from "./text";

/*
 * « Pourquoi » (design-2/stories/spec.md, board 3, 8): why the story exists. The theme problem it solves (René's words,
 * violet, « problème 2 sur 3 du thème »), then one evidence card per need it cites (René's statement, the customer's
 * verbatim quote, neutral, the channel, the feedback key that opens it, the account), with code's counts in the head.
 * « 1 nouveau retour depuis la rédaction » when code finds feedback its request gained after the draft. A story drafted
 * before the needs were cited shows its feedback keys instead.
 */
export function StoryBasis({ view, t }: { view: StoryView; t: Dictionary }) {
  const w = t.stories.why;
  const needs = view.needs ?? [];
  const counts = view.counts;
  const newIds = view.new_feedback_ids ?? [];
  return (
    <ReviewSection
      id={`story-why-${view.story_id}`}
      title={t.stories.sections.why}
      meta={counts && <Num>{t.stories.sections.whyCounts(counts.feedback, counts.accounts)}</Num>}
    >
      <div className="flex flex-col gap-3">
        {view.problem && (
          <div className="flex flex-col gap-1">
            <p className="text-xs text-muted-foreground">{w.problem(view.problem.index, view.problem.of)}</p>
            <AiBlock>
              <p className="text-sm">{view.problem.text}</p>
            </AiBlock>
          </div>
        )}
        {needs.length === 0 ? (
          <div className="flex flex-col gap-2">
            <p className="text-sm text-muted-foreground">{w.none}</p>
            <FeedbackRefs ids={view.story.evidence_ids} />
          </div>
        ) : (
          <ul className="flex flex-col gap-2">
            {needs.map((need) => (
              <li key={need.need_id}>
                <NeedCard need={need} t={t} />
              </li>
            ))}
          </ul>
        )}
        {view.new_since_draft != null && view.new_since_draft > 0 && (
          <p className={`flex flex-wrap items-center gap-2 text-xs ${SIGNAL_TEXT.attention}`}>
            {w.newSince(view.new_since_draft)}
            <FeedbackRefs ids={newIds} />
          </p>
        )}
      </div>
    </ReviewSection>
  );
}

/** One cited need as the panels' evidence card: its source line, René's statement, the customer's words. */
function NeedCard({ need, t }: { need: NeedCited; t: Dictionary }) {
  const quote = need.quotes[0];
  return (
    <EvidenceItem
      lang="fr"
      source={
        <>
          <FeedbackRef id={need.ref.feedback_id} />
          {need.channel && (
            <>
              <span>{t.common.channels[need.channel]}</span>
              <span aria-hidden>·</span>
            </>
          )}
          {need.account_name ? (
            <span>
              <span className="font-medium text-foreground">{need.account_name}</span>
              {need.segment && ` ${t.common.segments[need.segment]}`}
            </span>
          ) : (
            <span>{t.stories.why.noAccount}</span>
          )}
          {need.module && <span className="ml-auto">{t.stories.pane.module(need.module)}</span>}
        </>
      }
      statement={
        <AiText lang="fr" live={{ target: formatKey("feedback", need.ref.feedback_id), field: "statement" }}>
          {need.statement}
        </AiText>
      }
      quote={quote ? <span lang="fr">«&nbsp;{quote}&nbsp;»</span> : undefined}
    />
  );
}
