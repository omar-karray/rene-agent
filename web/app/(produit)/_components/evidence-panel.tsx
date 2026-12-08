"use client";

import { useEffect, useId, useRef, useState } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { useLocale, useT } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatDate, type Locale } from "@/lib/i18n/locale";
import { EVIDENCE_PAGE_SIZE, useRequestEvidence } from "@/lib/objects";
import type { EvidenceItem } from "@/lib/product";
import { cn } from "@/lib/utils";
import { ErrorNote } from "./error-note";
import { FeedbackRef, PanelLink } from "./feedback-sheet";
import { SignalBadge } from "./status";
import { Num, SectionLabel } from "./text";

/*
 * A request's evidence, one way everywhere (TU.3): every feedback that justifies it (rule 5), newest first, a page at
 * a time with the total (« 1–20 sur 53 »), from `GET /requests/{id}/evidence`. Each row: the quote stored when the
 * feedback became evidence (the customer's words: plain text, never violet), the channel, the date, the account
 * (company and segment, never a person), and its key, which opens the feedback in the panel. A flagged row shows
 * « Retour signalé » and no quote: its words were addressed to an AI, the PO reads them whole in the panel.
 * On the request's page it is a section; elsewhere (TU.9) a count of evidence (`EvidenceLink`) or « Voir les n
 * preuves » opens the same list in the side panel (« Preuves de REQ-1 », `?evidence=1`), ← back.
 */

/** The anchor of the panel on the request's page. */
export const EVIDENCE_ANCHOR = "preuves";
/** How many pieces of evidence the side panel shows before « Voir les n preuves ». */
const EVIDENCE_PREVIEW = 5;

/** The classes of a text link that opens the evidence in the panel. */
const OPEN_LINK =
  "inline-flex w-fit items-center gap-1 rounded text-sm font-medium underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50";

export function EvidencePanel({
  requestId,
  inPanel = false,
}: {
  requestId: number;
  /** In the side panel: no page anchor, a tighter frame. On the request's page: the `#preuves` section. */
  inPanel?: boolean;
}) {
  const t = useT();
  const locale = useLocale();
  const e = t.objects.evidence;
  const titleId = useId();
  const [offset, setOffset] = useState(0);
  const page = useRequestEvidence(requestId, offset);
  const section = useRef<HTMLElement>(null);
  // Arriving by its anchor (`#preuves`, the panel's ↗): the page renders after its data, so the browser's own jump
  // to the anchor found nothing yet.
  const ready = page.isSuccess;
  useEffect(() => {
    if (!inPanel && ready && window.location.hash === `#${EVIDENCE_ANCHOR}`) {
      section.current?.scrollIntoView({ block: "start" });
    }
  }, [ready, inPanel]);

  const data = page.data;
  const total = data?.total ?? 0;
  const move = (next: number) => {
    setOffset(next);
    section.current?.scrollIntoView({ block: "start" });
  };
  return (
    <section
      ref={section}
      id={inPanel ? undefined : EVIDENCE_ANCHOR}
      aria-labelledby={titleId}
      className="flex scroll-mt-20 flex-col gap-3"
    >
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <div className="flex flex-col gap-1">
          <SectionLabel id={titleId}>{e.title}</SectionLabel>
          <p className="text-sm text-muted-foreground">{e.hint}</p>
        </div>
        {data && total > 0 && (
          <Num className="text-sm text-muted-foreground" aria-live="polite">
            {e.range(offset + 1, offset + data.items.length, total)}
          </Num>
        )}
      </div>
      {page.isPending ? (
        <Skeleton className="h-96 w-full rounded-xl" />
      ) : page.isError ? (
        <ErrorNote error={page.error} />
      ) : total === 0 ? (
        <p className="rounded-xl border border-dashed bg-background p-5 text-sm text-muted-foreground">{e.empty}</p>
      ) : (
        <>
          <ol
            className={cn(
              "flex flex-col divide-y border bg-background",
              inPanel ? "rounded-lg" : "rounded-xl",
              page.isPlaceholderData && "opacity-60",
            )}
            aria-busy={page.isPlaceholderData}
          >
            {data?.items.map((item) => (
              <EvidenceRow key={item.feedback_id} item={item} locale={locale} t={t} />
            ))}
          </ol>
          <Pager
            offset={offset}
            shown={data?.items.length ?? 0}
            total={total}
            busy={page.isFetching}
            onMove={move}
            t={t}
          />
        </>
      )}
    </section>
  );
}

/**
 * « 1–20 sur 53 », Précédents, Suivants: one page of a list at a time (a request's evidence, a theme's feedback).
 * Nothing when the whole list fits on one page. The range is code's count, never the model's.
 */
export function Pager({
  offset,
  shown,
  total,
  busy = false,
  onMove,
  pageSize = EVIDENCE_PAGE_SIZE,
  t,
}: {
  offset: number;
  /** How many rows the current page holds. */
  shown: number;
  total: number;
  busy?: boolean;
  onMove: (offset: number) => void;
  pageSize?: number;
  t: Dictionary;
}) {
  const e = t.objects.evidence;
  if (total <= pageSize) return null;
  const to = offset + shown;
  return (
    <div className="flex items-center justify-end gap-2">
      <Num className="mr-auto text-xs text-muted-foreground">{e.range(total === 0 ? 0 : offset + 1, to, total)}</Num>
      <Button
        variant="outline"
        size="sm"
        onClick={() => onMove(Math.max(0, offset - pageSize))}
        disabled={offset === 0 || busy}
      >
        <ChevronLeft aria-hidden />
        {e.previous}
      </Button>
      <Button variant="outline" size="sm" onClick={() => onMove(offset + pageSize)} disabled={to >= total || busy}>
        {e.next}
        <ChevronRight aria-hidden />
      </Button>
    </div>
  );
}

function EvidenceRow({ item, locale, t }: { item: EvidenceItem; locale: Locale; t: Dictionary }) {
  const e = t.objects.evidence;
  return (
    <li className="flex flex-col gap-1.5 px-4 py-3">
      {item.suspicious_instruction ? (
        <p className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
          <SignalBadge signal="attention" title={t.themes.flaggedWhy}>
            {t.themes.flagged}
          </SignalBadge>
          {e.flaggedHint}
        </p>
      ) : (
        // The customer's words, as stored with the evidence: data, never the model's ink.
        <q lang="fr" className="text-sm leading-relaxed">
          {item.quote}
        </q>
      )}
      <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted-foreground">
        <FeedbackRef id={item.feedback_id} />
        <span>{t.common.channels[item.channel]}</span>
        <span aria-hidden>·</span>
        <Num>{formatDate(item.received_at, locale)}</Num>
        <span aria-hidden>·</span>
        {item.account ? (
          <span className="text-foreground">
            {item.account.name}
            <span className="text-muted-foreground"> · {t.common.segments[item.account.segment]}</span>
          </span>
        ) : (
          <span>{e.noAccount}</span>
        )}
        {item.internal_author && <span>· {e.relayed}</span>}
      </p>
    </li>
  );
}

/** In the side panel: the request's newest pieces of evidence, then « Voir les 53 preuves », one step deeper. */
export function EvidencePreview({ requestId, title }: { requestId: number; title: string }) {
  const t = useT();
  const locale = useLocale();
  const e = t.objects.evidence;
  const page = useRequestEvidence(requestId, 0, EVIDENCE_PREVIEW);
  const total = page.data?.total ?? 0;
  return (
    <section aria-labelledby="panel-evidence" className="flex flex-col gap-2">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <SectionLabel id="panel-evidence">{e.title}</SectionLabel>
        {total > 0 && (
          <Num className="text-xs text-muted-foreground">{e.newest(Math.min(EVIDENCE_PREVIEW, total), total)}</Num>
        )}
      </div>
      {page.isPending ? (
        <Skeleton className="h-48 w-full rounded-lg" />
      ) : page.isError ? (
        <ErrorNote error={page.error} />
      ) : total === 0 ? (
        <p className="text-sm text-muted-foreground">{e.empty}</p>
      ) : (
        <>
          <ol className="flex flex-col divide-y rounded-lg border">
            {page.data.items.map((item) => (
              <EvidenceRow key={item.feedback_id} item={item} locale={locale} t={t} />
            ))}
          </ol>
          <PanelLink
            to={{ kind: "evidence", id: requestId }}
            aria-label={e.linkLabel(total, title)}
            className={OPEN_LINK}
          >
            {e.seeAll(total)}
            <ChevronRight className="size-3.5" aria-hidden />
          </PanelLink>
        </>
      )}
    </section>
  );
}

/** « 53 retours à l'appui → »: a request's evidence count; it opens the whole list in the side panel. */
export function EvidenceLink({
  requestId,
  count,
  title,
  className,
}: {
  requestId: number;
  count: number;
  title: string;
  className?: string;
}) {
  const t = useT();
  const e = t.objects.evidence;
  return (
    <PanelLink
      to={{ kind: "evidence", id: requestId }}
      aria-label={e.linkLabel(count, title)}
      className={cn(OPEN_LINK, className)}
    >
      {e.link(count)}
      <ChevronRight className="size-3.5" aria-hidden />
    </PanelLink>
  );
}
