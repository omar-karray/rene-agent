"use client";

import { useEffect, useId, useRef, type ReactNode } from "react";
import { EvidenceItem } from "@/components/kit/panel/evidence-item";
import { Quote as QuoteBlock } from "@/components/kit/panel/quote";
import { Tag } from "@/components/kit/panel/tag";
import { useLocale } from "@/components/locale";
import { Button } from "@/components/ui/button";
import type { Dictionary } from "@/lib/i18n/fr";
import { DICTIONARIES } from "@/lib/i18n/locale";
import { formatKey } from "@/lib/keys";
import { themeMetaBadges } from "@/lib/object-panels";
import { useRequestDetail, useThemeDetail } from "@/lib/objects";
import { CHANNELS, type BugTriage, type Quote, type Theme } from "@/lib/product";
import { cn } from "@/lib/utils";
import { Sparkline } from "../analyse/sparkline";
import { ChannelIcon } from "../flux/channel-icon";
import { AiBlock } from "./ai";
import { RequestEditMenu } from "./analysis-edit";
import { useTriage } from "./bug-triage";
import { useRequests } from "./catalog";
import { ErrorNote } from "./error-note";
import { EvidenceLink } from "./evidence-panel";
import { RequestRoute } from "./feedback-route";
import { FeedbackList, FeedbackRef, useOpenPanel } from "./feedback-sheet";
import { LiveText, phaseClass, useLiveList, useLiveRow } from "./live/live-text";
import { PanelChip } from "./object-chip";
import { FlaggedCallout, ObjectDetails, ObjectPanelSkeleton, ReneWrote } from "./object-panel-parts";
import { RequestBacklogState, RequestKindBadge } from "./request-detail";
import { SignalBadge } from "./status";
import { Num, SectionLabel } from "./text";

/** A theme's tone sides, as its card counts them. */
const SENTIMENT_SIDES = ["negative", "neutral", "positive", "unknown"] as const;

/*
 * A theme in the side panel (TU.6), in the feedback panel's direction (design-2/object-panels/spec.md): what the
 * customers say, grouped by code and named by René. Top to bottom, under the header (its name, René's): one meta line
 * of its figures (all counted by the API: its weeks, feedback, accounts, channels, tone; its rise), the flag as a calm
 * callout naming the feedback that spoke to the AI, René's summary and user problems under his state line, the
 * requests it led to as cards (each with its rank or bug lane and its backlog, by code), its quotes, every feedback
 * of the theme, and « Détails », folded (the change history). The pieces its page (/analyse/themes/[id]) shares live
 * here too: its requests, its user problems, its flagged feedback.
 */

export function ThemePanel({ id, focus }: { id: number; focus: "feedback" | null }) {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const query = useThemeDetail(id);
  const theme = query.data;
  const list = useRef<HTMLDivElement>(null);
  const ready = query.isSuccess;
  useEffect(() => {
    if (ready && focus === "feedback") list.current?.scrollIntoView({ block: "start" });
  }, [ready, focus]);

  if (query.isPending) return <ObjectPanelSkeleton cards={3} />;
  if (query.isError || !theme) {
    return <ErrorNote error={query.error ?? new Error("no theme")} byStatus={{ 404: t.objects.theme.notFound }} />;
  }
  return (
    <div className="flex flex-col gap-6">
      <ThemeMeta theme={theme} t={t} />
      <FlaggedCallout of="theme" ids={theme.flagged.map((q) => q.feedback_id)} t={t} />
      {/* Named and summarised by the model (name_themes), French in both locales; the name is the panel's title. */}
      <ReneWrote by={theme.generated_by} t={t}>
        <p className="text-sm leading-relaxed">
          <LiveText live={{ target: formatKey("theme", theme.id), field: "summary" }} text={theme.summary} />
        </p>
        {theme.user_problems.length > 0 && (
          <div className="flex flex-col gap-1 pt-1">
            <p className="text-xs font-medium text-muted-foreground" lang={undefined}>
              {t.objects.theme.problem(theme.user_problems.length)}
            </p>
            {theme.user_problems.length === 1 ? (
              <p className="text-sm leading-relaxed">{theme.user_problems[0]}</p>
            ) : (
              <ul className="flex list-disc flex-col gap-1 pl-5 text-sm leading-relaxed marker:text-muted-foreground">
                {theme.user_problems.map((problem, i) => (
                  <li key={i}>{problem}</li>
                ))}
              </ul>
            )}
          </div>
        )}
      </ReneWrote>
      <ThemeRequestCards theme={theme} t={t} />
      {theme.quotes.length > 0 && <ThemeQuotes quotes={theme.quotes} t={t} />}
      <div ref={list} className="scroll-mt-4">
        <FeedbackList filter={{ theme: theme.id }} locale={locale} t={t} id="panel-theme-feedback" />
      </div>
      <ObjectDetails type="theme" id={theme.id} t={t} />
    </div>
  );
}

/**
 * The theme's figures as one meta line, no box (the API's counts): its last 8 weeks, its feedback and accounts, its
 * channels, the tone of its feedback; then « En hausse » with its two numbers when it rises. Its bug's severity and its
 * feature's backlog state are on its request cards, its flagged count in the callout: not said twice.
 */
function ThemeMeta({ theme, t }: { theme: Theme; t: Dictionary }) {
  const sides = SENTIMENT_SIDES.filter((side) => theme.sentiment[side] > 0);
  return (
    <div className="flex flex-col gap-1.5">
      <p className="flex flex-wrap items-center gap-x-1.5 gap-y-1 text-xs text-muted-foreground">
        <Sparkline weeks={theme.trend.weeks} spike={theme.trend.spike} label={t.themes.weeks(theme.trend.weeks)} />
        <span className="font-medium text-foreground tabular-nums">{t.themes.volume(theme.size, theme.accounts)}</span>
        <span aria-hidden>·</span>
        {CHANNELS.filter((c) => theme.channels[c]).map((c) => (
          <span key={c} title={t.common.channels[c]} className="inline-flex items-center gap-1">
            <ChannelIcon channel={c} />
            <span className="sr-only">{t.common.channels[c]}</span>
            <Num>{theme.channels[c]}</Num>
          </span>
        ))}
        {sides.length > 0 && (
          <>
            <span aria-hidden>·</span>
            <span title={t.themes.toneHint} className="inline-flex flex-wrap gap-x-1.5">
              {sides.map((side) => (
                <span key={side}>
                  <Num>{theme.sentiment[side]}</Num>{" "}
                  {theme.sentiment[side] > 1 ? t.themes.sentiment.sidesMany[side] : t.themes.sentiment.sides[side]}
                </span>
              ))}
            </span>
          </>
        )}
      </p>
      {themeMetaBadges(theme).includes("rising") && (
        <p className="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
          <Tag tone="attention">{t.themes.rising}</Tag>
          <span className="tabular-nums">{t.themes.risingDetail(theme.trend.recent, theme.trend.previous)}</span>
        </p>
      )}
    </div>
  );
}

/**
 * The requests the theme led to, as cards (R-B, the feedback panel's need cards): the request's chip (its key and
 * René's title, opening it in the panel), its kind or a bug's severity, « n retours à l'appui » (its evidence in the
 * panel) and its edits (⋯); under it, by code, its rank and RICE or its place in the « Bugs » lane, then the backlog.
 */
function ThemeRequestCards({ theme, t }: { theme: Theme; t: Dictionary }) {
  const triage = useTriage();
  // A live change's cards: a request merged away fades out at its place, a new one fades in; a changed one lights up.
  const cards = useLiveList(theme.requests, requestKey);
  if (cards.length === 0) return <p className="text-sm text-muted-foreground">{t.themes.noRequest}</p>;
  return (
    <ul aria-label={t.objects.theme.request(theme.requests.length)} className="flex flex-col gap-2">
      {cards.map(({ key, item: request, phase }) => (
        <LiveRow key={key} target={key} className={phaseClass(phase)}>
          <ThemeRequestCard request={request} themeId={theme.id} bug={triage?.get(request.id)} t={t} />
        </LiveRow>
      ))}
    </ul>
  );
}

const requestKey = (request: { id: number }) => formatKey("request", request.id);

/** A list item that lights up when its object changes live (`useLiveRow`). */
function LiveRow({ target, className, children }: { target: string; className?: string; children: ReactNode }) {
  const changed = useLiveRow(target);
  return <li className={cn("rounded-lg", changed, className)}>{children}</li>;
}

function ThemeRequestCard({
  request,
  themeId,
  bug,
  t,
}: {
  request: Theme["requests"][number];
  themeId: number;
  bug: BugTriage | undefined;
  t: Dictionary;
}) {
  const locale = useLocale();
  const detail = useRequestDetail(request.id);
  return (
    <EvidenceItem
      statement={
        <span className="flex min-w-0 items-center gap-2">
          <PanelChip type="request" id={request.id} fallback={request.title} className="max-w-full min-w-0 shrink" />
          {/* Merge, move to another theme, « Pas une demande » (ADR-065), without leaving the theme. */}
          <RequestEditMenu
            request={{ id: request.id, title: request.title, theme_id: themeId }}
            t={t}
            icon
            className="ml-auto size-6 text-muted-foreground"
          />
        </span>
      }
      where={
        <>
          {/* A bug's severity opens its route line (« Bug · S1 · n° 1 de la voie « Bugs » »): not said twice. */}
          {request.kind === "bug" ? (
            !bug && <Tag tone="neutral">{t.catalogue.bug}</Tag>
          ) : (
            <Tag tone="neutral">{t.catalogue.feature}</Tag>
          )}
          {detail.data && (
            <EvidenceLink
              requestId={request.id}
              count={detail.data.evidence_count}
              title={request.title}
              className="ml-auto text-xs font-normal text-muted-foreground"
            />
          )}
        </>
      }
    >
      <RequestRoute id={request.id} backlog={undefined} locale={locale} t={t} />
    </EvidenceItem>
  );
}

/**
 * « Les plus représentatifs »: the theme's three quotes closest to its centre, in the kit's quote style (the customers'
 * words, neutral, in « »), each with its feedback's key (it opens in the panel), channel and segment.
 */
function ThemeQuotes({ quotes, t }: { quotes: readonly Quote[]; t: Dictionary }) {
  const id = useId();
  return (
    <section aria-labelledby={id} className="flex flex-col gap-2">
      <div className="flex flex-col gap-0.5 text-xs text-muted-foreground">
        <p id={id} className="font-medium">
          {t.themes.quotes}
        </p>
        <p>{t.themes.quotesHint(quotes.length)}</p>
      </div>
      <ul className="flex flex-col gap-3">
        {quotes.map((q) => (
          <li key={q.feedback_id}>
            <QuoteBlock
              lang="fr"
              cite={
                <>
                  <FeedbackRef id={q.feedback_id} />
                  {t.common.channels[q.channel]}
                  {q.segment && ` · ${t.common.segments[q.segment]}`}
                </>
              }
            >
              «&nbsp;{q.text}&nbsp;»
            </QuoteBlock>
          </li>
        ))}
      </ul>
    </section>
  );
}

/**
 * The requests the theme led to (TU.8: its feature asks, and its bug reports from enough accounts, feature first), one
 * row each (TU.9): the request's chip (it opens in the panel; its card on hover), its kind (a bug by its severity),
 * where it stands in the backlog, and « n retours à l'appui », its evidence in the panel. The counts and the backlog
 * state are the catalogue's (`GET /requests`).
 */
export function ThemeRequest({
  theme,
  t,
  framed = true,
}: {
  theme: Theme;
  t: Dictionary;
  /** On the theme's page, a card; in the panel, a plain section. */
  framed?: boolean;
}) {
  const catalogue = useRequests(theme.requests.length > 0);
  const triage = useTriage();
  const rows = new Map(catalogue.data?.map((r) => [r.id, r]));
  return (
    <section
      aria-labelledby={`theme-request-${theme.id}`}
      className={framed ? "flex flex-col gap-3 rounded-xl border bg-background p-5" : "flex flex-col gap-2"}
    >
      <SectionLabel id={`theme-request-${theme.id}`}>{t.objects.theme.request(theme.requests.length)}</SectionLabel>
      {theme.requests.length > 0 ? (
        <ul className="flex flex-col divide-y">
          {theme.requests.map((request) => {
            const row = rows.get(request.id);
            return (
              <li key={request.id} className="flex flex-wrap items-center gap-x-2 gap-y-1.5 py-2 first:pt-0 last:pb-0">
                <PanelChip type="request" id={request.id} fallback={request.title} className="max-w-full" />
                <RequestKindBadge kind={request.kind} bug={triage?.get(request.id)} t={t} />
                {row && (
                  <>
                    <span className="text-xs">
                      <RequestBacklogState request={row} t={t} />
                    </span>
                    <EvidenceLink
                      requestId={request.id}
                      count={row.evidence_count}
                      title={request.title}
                      className="ml-auto text-xs"
                    />
                  </>
                )}
                {/* Merge, move to another theme, « Pas une demande » (ADR-065), without leaving the theme. */}
                <RequestEditMenu
                  request={{ id: request.id, title: request.title, theme_id: theme.id }}
                  t={t}
                  className={cn("h-6", !row && "ml-auto")}
                />
              </li>
            );
          })}
        </ul>
      ) : (
        <p className="text-sm text-muted-foreground">{t.themes.noRequest}</p>
      )}
    </section>
  );
}

/**
 * « Retour signalé »: members whose words were addressed to an AI (signal #7). Counted in the theme's size, never in a
 * score, never quoted here: « Voir le message » opens the whole message in the panel, as data.
 */
/**
 * A theme's user problems (1 to 4, analysis v2), as the model wrote them: one problem is a sentence, several are a
 * list in the model's order. French in both locales, violet: the model's words.
 */
export function UserProblems({ problems, className }: { problems: readonly string[]; className?: string }) {
  return (
    <AiBlock>
      {problems.length === 1 ? (
        <p className={cn("leading-relaxed", className)}>{problems[0]}</p>
      ) : (
        <ul
          className={cn("flex list-disc flex-col gap-1.5 pl-5 leading-relaxed marker:text-muted-foreground", className)}
        >
          {problems.map((problem, i) => (
            <li key={i}>{problem}</li>
          ))}
        </ul>
      )}
    </AiBlock>
  );
}

export function Flagged({ flagged, t }: { flagged: readonly Quote[]; t: Dictionary }) {
  const openPanel = useOpenPanel();
  const id = useId(); // the theme's page and its panel can be on screen together
  return (
    <section aria-labelledby={id} className="flex flex-col gap-2">
      <SectionLabel id={id}>{t.objects.theme.flagged}</SectionLabel>
      <p className="max-w-4xl text-sm text-muted-foreground">{t.themes.flaggedWhy}</p>
      <ul className="flex flex-col divide-y rounded-xl border border-warn-line bg-background">
        {flagged.map((q) => (
          <li key={q.feedback_id} className="flex flex-wrap items-center gap-x-3 gap-y-2 px-4 py-3 text-sm">
            <SignalBadge signal="attention">{t.themes.flagged}</SignalBadge>
            <FeedbackRef id={q.feedback_id} />
            <span className="text-xs text-muted-foreground">
              {t.common.channels[q.channel]}
              {q.segment && ` · ${t.common.segments[q.segment]}`}
            </span>
            <Button
              variant="outline"
              size="sm"
              className="ml-auto"
              aria-haspopup="dialog"
              data-panel-trigger=""
              onClick={() => openPanel?.({ kind: "feedback", id: q.feedback_id })}
            >
              {t.objects.theme.flaggedShow}
            </Button>
          </li>
        ))}
      </ul>
    </section>
  );
}
