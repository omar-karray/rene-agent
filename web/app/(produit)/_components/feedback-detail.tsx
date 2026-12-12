"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { Building2, Flag } from "lucide-react";
import { Callout } from "@/components/kit/panel/callout";
import type { Cite } from "@/components/kit/panel/quote-ranges";
import { Skeleton } from "@/components/ui/skeleton";
import { feedbackState, quoteField, type LiveState } from "@/lib/feedback-panel";
import type { FeedbackStatus } from "@/lib/flux";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatDateMinute, type Locale } from "@/lib/i18n/locale";
import type { FeedbackDetail } from "@/lib/product";
import { ChannelIcon } from "../flux/channel-icon";
import { FeedbackDetails } from "./feedback-details";
import { FeedbackMessage } from "./feedback-message";
import { FeedbackReading, NEED_CARD, type PanelState } from "./feedback-reading";
import type { NeedFocus } from "./feedback-sheet";
import type { FluxBacklog } from "./feedback-route";
import { useReducedMotion } from "./chat/use-reveal";
import { Num } from "./text";
import { useAnalyseFeedback, useReadingReveal } from "./use-feedback-live";

/*
 * One feedback, the same view wherever it opens: the side panel, on every page (on Flux too, over the backlog column).
 * B « Preuves liées » (owner's pick, 2026-12-12; design-2/feedback-panel/spec.md), top to bottom: one meta line (channel,
 * date, account), the flag as a calm callout when the text holds instructions aimed at the AI, the customer's message
 * (the hero: no box, folded past 9 lines, the words René cites marked), René's reading (his state, the facts, one card
 * per need with where it went), and « Détails », folded (the account, the source).
 *
 * A need and its words are linked both ways: hovering or focusing a need's card deepens its words' band in the message;
 * a click on the card's quote brings the words into view. Opened from a need chip on Flux's row (`needFocus`), the
 * panel brings that need's card into view, as the quote click does for the words.
 */

/** What the page knows of the feedback's analysis state (Flux's row), lent to the panel. */
export type PageStatus = { status: FeedbackStatus; claimedBy: string | null };

export function FeedbackBody({
  feedback: f,
  live,
  page,
  backlog,
  needFocus = null,
  locale,
  t,
}: {
  feedback: FeedbackDetail;
  live: LiveState;
  /** Flux's row: its status (partial, out) and who else analyses it; absent elsewhere. */
  page: PageStatus | undefined;
  backlog: FluxBacklog | undefined;
  /** The need to bring into view (a need chip clicked on Flux): a new object each click, so the same need twice works. */
  needFocus?: NeedFocus | null;
  locale: Locale;
  t: Dictionary;
}) {
  const ft = t.feedback;
  const needs = useMemo(() => f.reading?.needs ?? [], [f.reading]);
  const flagged = f.suspicious_instruction;
  const revealed = useMemo(
    () => needs.map((n) => ({ statement: n.statement, quote: flagged || n.flagged ? null : (n.quotes[0] ?? null) })),
    [needs, flagged],
  );
  const reveal = useReadingReveal(live.phase === "idle" ? live.landed : null, revealed);
  // A flagged feedback shows no quote and nothing is marked, as before (rule 11: its words are shown, never cited).
  const cites = useMemo<Cite[]>(
    () => (flagged ? [] : needs.flatMap((n, i) => (n.flagged ? [] : n.quotes.map((quote) => ({ item: i, quote }))))),
    [needs, flagged],
  );
  const [linked, setLinked] = useState<number | null>(null);
  const [focus, setFocus] = useState<{ need: number; n: number } | null>(null);
  const onAnalyse = useAnalyseFeedback(f.id);
  const body = useRef<HTMLDivElement>(null);
  const reduced = useReducedMotion();
  useEffect(() => {
    if (!needFocus) return;
    const card = body.current?.querySelector(`[${NEED_CARD}="${needFocus.need}"]`);
    card?.scrollIntoView({ block: "center", behavior: reduced ? "auto" : "smooth" });
  }, [needFocus, reduced]);

  const state: PanelState =
    live.phase === "live" || live.phase === "landing"
      ? "live"
      : live.phase === "failed"
        ? "failed"
        : feedbackState({ analysed: f.analysed, needs, status: page?.status, claimedBy: page?.claimedBy });
  return (
    <div ref={body} className="flex flex-col gap-6">
      <MetaLine feedback={f} locale={locale} t={t} />
      {flagged && (
        <Callout icon={Flag} title={t.themes.flagged} more={t.themes.flaggedWhy} moreLabel={ft.flag.why} lessLabel={ft.readLess}>
          {ft.flag.body}
        </Callout>
      )}
      <div className="flex flex-col gap-1.5">
        <FeedbackMessage
          text={f.text}
          language={f.language}
          cites={cites}
          linked={linked}
          hidden={(need) => reveal !== null && !reveal.reached.has(quoteField(need))}
          focus={focus}
          t={t}
        />
        {f.truncated && <p className="text-xs text-muted-foreground">{ft.truncated}</p>}
      </div>
      <FeedbackReading
        feedback={f}
        state={state}
        claimedBy={page?.claimedBy ?? null}
        reveal={reveal}
        linked={linked}
        onLink={setLinked}
        onQuote={(need) => setFocus((was) => ({ need, n: (was?.n ?? 0) + 1 }))}
        onAnalyse={onAnalyse}
        backlog={backlog}
        locale={locale}
        t={t}
      />
      <FeedbackDetails feedback={f} locale={locale} t={t} />
    </div>
  );
}

/** Channel · date · account (segment), no title: who wrote and when, as Flux's row says it. */
function MetaLine({ feedback: f, locale, t }: { feedback: FeedbackDetail; locale: Locale; t: Dictionary }) {
  const feed = t.flux.feed;
  return (
    <p className="flex flex-wrap items-center gap-x-1.5 gap-y-1 text-xs text-muted-foreground">
      <ChannelIcon channel={f.channel} />
      <span>{t.common.channels[f.channel]}</span>
      <span aria-hidden>·</span>
      <time dateTime={f.received_at}>
        <Num>{formatDateMinute(f.received_at, locale)}</Num>
      </time>
      <span aria-hidden>·</span>
      {f.account ? (
        <span className="inline-flex items-center gap-1">
          <Building2 aria-hidden className="size-3.5 shrink-0" />
          <span className="font-medium text-foreground">{f.account.name}</span>
          {t.common.segments[f.account.segment]}
        </span>
      ) : (
        <span>{feed.noAccount}</span>
      )}
      {f.internal_author && <span title={t.feedback.relayed}>· {feed.relayed}</span>}
    </p>
  );
}

/** The panel's own shape while the feedback loads (the header is real at once: its key is in the address). */
export function FeedbackSkeleton() {
  return (
    <div aria-hidden className="flex flex-col gap-6">
      <div className="flex gap-2">
        <Skeleton className="h-3 w-16" />
        <Skeleton className="h-3 w-24" />
        <Skeleton className="h-3 w-28" />
      </div>
      <div className="flex flex-col gap-3">
        <Skeleton className="h-3.5 w-1/2" />
        {["w-full", "w-11/12", "w-full", "w-10/12", "w-full", "w-2/3"].map((w, i) => (
          <Skeleton key={i} className={`h-3 ${w}`} />
        ))}
      </div>
      <div className="flex flex-col gap-2">
        <Skeleton className="h-3.5 w-32" />
        <Skeleton className="h-20 w-full rounded-lg" />
        <Skeleton className="h-20 w-full rounded-lg" />
      </div>
    </div>
  );
}
