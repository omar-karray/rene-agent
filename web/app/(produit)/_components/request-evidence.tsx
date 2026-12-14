"use client";

import { useRef, useState } from "react";
import { EvidenceItem } from "@/components/kit/panel/evidence-item";
import { Tag } from "@/components/kit/panel/tag";
import { Skeleton } from "@/components/ui/skeleton";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatDate, type Locale } from "@/lib/i18n/locale";
import { evidenceCards, type EvidenceCard } from "@/lib/object-panels";
import { useRequestEvidence } from "@/lib/objects";
import type { RequestNeed } from "@/lib/product";
import { cn } from "@/lib/utils";
import { statementBase, statementByPo } from "@/lib/written-by";
import { AiText } from "./ai";
import { formatKey } from "@/lib/keys";
import { PlaceNeed } from "./analysis-edit";
import { useNeedReword } from "./edit/need-reword";
import { ErrorNote } from "./error-note";
import { Pager } from "./evidence-panel";
import { FeedbackRef } from "./feedback-sheet";
import { Num } from "./text";

/*
 * A request's evidence in its side panel, as evidence cards (`Panel/Evidence item`, design-2/object-panels/spec.md):
 * one card per feedback that justifies it (rule 5), newest first, ten a page. Each says which feedback first (its key,
 * opening it in the panel, then its channel, date and account), then what René read in it for this request (his
 * words, each with « Reformuler » on hover (R5) and « Placer dans… »), then the customer's words kept as the quote
 * (neutral, in « »). A flagged feedback shows neither its words nor its needs' (rule 11): it is read whole in its own
 * panel. The request's
 * « Ses besoins » and « Preuves » were two lists of the same feedback; here they are one.
 */

const PAGE_SIZE = 10;

export function RequestEvidenceCards({
  requestId,
  needs,
  locale,
  t,
}: {
  requestId: number;
  needs: readonly RequestNeed[];
  locale: Locale;
  t: Dictionary;
}) {
  const e = t.objects.evidence;
  const [offset, setOffset] = useState(0);
  const page = useRequestEvidence(requestId, offset, PAGE_SIZE);
  const section = useRef<HTMLElement>(null);
  const total = page.data?.total ?? 0;
  const move = (next: number) => {
    setOffset(next);
    section.current?.scrollIntoView({ block: "start" });
  };
  return (
    <section ref={section} aria-label={e.title} className="flex scroll-mt-4 flex-col gap-2">
      {page.data && total > 0 && (
        <p className="flex items-baseline justify-between gap-3 text-xs text-muted-foreground">
          <span className="font-medium" title={e.hint}>
            {e.link(total)}
          </span>
          {total > PAGE_SIZE && (
            <Num aria-live="polite">{e.range(offset + 1, offset + page.data.items.length, total)}</Num>
          )}
        </p>
      )}
      {page.isPending ? (
        <div aria-hidden className="flex flex-col gap-2">
          <Skeleton className="h-3 w-32" />
          <Skeleton className="h-24 w-full rounded-lg" />
          <Skeleton className="h-24 w-full rounded-lg" />
        </div>
      ) : page.isError ? (
        <ErrorNote error={page.error} />
      ) : total === 0 ? (
        <p className="text-sm text-muted-foreground">{e.empty}</p>
      ) : (
        <>
          <ol
            className={cn("flex flex-col gap-2", page.isPlaceholderData && "opacity-60")}
            aria-busy={page.isPlaceholderData}
          >
            {evidenceCards(page.data?.items ?? [], needs).map((card) => (
              <li key={card.item.feedback_id}>
                <EvidenceCardView card={card} requestId={requestId} locale={locale} t={t} />
              </li>
            ))}
          </ol>
          <Pager
            offset={offset}
            shown={page.data?.items.length ?? 0}
            total={total}
            busy={page.isFetching}
            onMove={move}
            pageSize={PAGE_SIZE}
            t={t}
          />
        </>
      )}
    </section>
  );
}

function EvidenceCardView({
  card: { item, needs },
  requestId,
  locale,
  t,
}: {
  card: EvidenceCard;
  requestId: number;
  locale: Locale;
  t: Dictionary;
}) {
  const e = t.objects.evidence;
  const flagged = item.suspicious_instruction;
  return (
    <EvidenceItem
      lang="fr"
      source={
        <>
          <FeedbackRef id={item.feedback_id} />
          <span>{t.common.channels[item.channel]}</span>
          <span aria-hidden>·</span>
          <Num>{formatDate(item.received_at, locale)}</Num>
          <span aria-hidden>·</span>
          {item.account ? (
            <span>
              <span className="font-medium text-foreground">{item.account.name}</span> {t.common.segments[item.account.segment]}
            </span>
          ) : (
            <span>{e.noAccount}</span>
          )}
          {item.internal_author && <span>· {e.relayed}</span>}
          {flagged && (
            <Tag tone="attention" title={t.themes.flaggedWhy} className="ml-auto">
              {t.themes.flagged}
            </Tag>
          )}
        </>
      }
      statementBlock={
        needs.length > 0 && (
          <ul className="flex flex-col gap-1.5 text-sm leading-5 font-medium">
            {needs.map((need) => (
              <NeedLine key={need.id} need={need} hidden={need.flagged || flagged} requestId={requestId} t={t} />
            ))}
          </ul>
        )
      }
      quote={!flagged && item.quote ? <span lang="fr">«&nbsp;{item.quote}&nbsp;»</span> : undefined}
      quoteNote={flagged ? e.flaggedHint : undefined}
    />
  );
}

/**
 * One need the request holds, in the words shown (René's, or the PO's with their mark): « Reformuler » on hover and
 * focus edits it in place (R5), « Placer dans… » moves it. A flagged feedback's need shows neither words nor pencil.
 */
function NeedLine({ need, hidden, requestId, t }: { need: RequestNeed; hidden: boolean; requestId: number; t: Dictionary }) {
  const name = t.changes.po.need.name(need.position + 1, formatKey("feedback", need.feedback_id));
  const reword = useNeedReword({ need, name, t });
  if (reword.editor) return <li>{reword.editor}</li>;
  return (
    <li className="group/need flex items-start justify-between gap-2">
      {hidden ? (
        <span className="pt-0.5 text-xs font-normal text-muted-foreground">{t.changes.needs.flagged}</span>
      ) : (
        <span className="flex min-w-0 items-start gap-1">
          <AiText lang="fr" po={statementByPo(need)} poTitle={t.ai.rewordedByYou} base={statementBase(need)} className="min-w-0 pt-0.5">
            {need.statement}
          </AiText>
          <span className="opacity-0 transition-opacity group-hover/need:opacity-100 group-has-[:focus-visible]/need:opacity-100 [@media(hover:none)]:opacity-100">
            {reword.button}
          </span>
        </span>
      )}
      <PlaceNeed need={need} from={requestId} t={t} />
    </li>
  );
}
