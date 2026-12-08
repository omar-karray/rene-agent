"use client";

import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { MessageSquareText } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";
import type { Dictionary } from "@/lib/i18n/fr";
import { CHANNELS, themeRequest, type BugTriage, type Theme } from "@/lib/product";
import { cn } from "@/lib/utils";
import { AiBlock, AiChip, AiText } from "../_components/ai";
import { useCreatedItem, useRequests } from "../_components/catalog";
import { SeverityBadge, useTriage } from "../_components/bug-triage";
import { ErrorNote } from "../_components/error-note";
import { PanelLink, useFeedbackSheet } from "../_components/feedback-sheet";
import { PanelChip } from "../_components/object-chip";
import { SIGNAL_TEXT, SignalBadge } from "../_components/status";
import { Num, SectionLabel } from "../_components/text";
import type { Fresh } from "./inject-signal";
import { Sparkline } from "./sparkline";

const SENTIMENT_SIDES = ["negative", "neutral", "positive", "unknown"] as const;

/**
 * Analyse › Thèmes (T7.1; the Thèmes page until TU.7): the themes only, one compact card each, largest first (the
 * API's order): counts, the 8-week sparkline, sentiment and badges. A theme's title opens it in the side panel (its
 * quotes, its request, its feedback, flagged ones included; ↗ there opens its page), each of its requests is a chip
 * that opens the request's panel. The global counts and « what needs me » moved to the Tableau de bord (TU.7). Below the cards, a
 * link to the « Hors thème » tab: the requests born outside any theme.
 */
export function ThemesBody({ t, fresh, onOutside }: { t: Dictionary; fresh: Fresh; onOutside: () => void }) {
  const themes = useQuery({ queryKey: ["themes"], queryFn: api.themes });
  const triage = useTriage();

  if (themes.isPending) {
    return (
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3" aria-busy="true">
        {[0, 1, 2, 3, 4, 5].map((i) => (
          <Skeleton key={i} className="h-52 rounded-xl" />
        ))}
      </div>
    );
  }
  if (themes.isError) return <ErrorNote error={themes.error} />;
  if (themes.data.length === 0) {
    return (
      <p className="rounded-xl border border-dashed bg-background p-5 text-sm text-muted-foreground">
        {t.themes.empty}
      </p>
    );
  }
  const firstNew = themes.data.find((theme) => fresh.created.has(theme.id))?.id;
  return (
    <section aria-labelledby="analyse-themes" className="flex flex-col gap-2">
      <SectionLabel id="analyse-themes">{t.themes.count(themes.data.length)}</SectionLabel>
      <ul className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
        {themes.data.map((theme) => (
          <ThemeCard
            key={theme.id}
            theme={theme}
            bug={triageOf(theme, triage)}
            isNew={fresh.created.has(theme.id)}
            scrollTo={theme.id === firstNew}
            joined={fresh.joined[String(theme.id)] ?? 0}
            t={t}
          />
        ))}
      </ul>
      <OutsideThemes t={t} onOutside={onOutside} />
    </section>
  );
}

/** The triage of a theme's bug request, when it has one. */
export function triageOf(theme: Theme, triage: ReadonlyMap<number, BugTriage> | undefined): BugTriage | undefined {
  const bug = themeRequest(theme, "bug");
  return bug ? triage?.get(bug.id) : undefined;
}

/** « 9 demandes hors thème → »: requests with no theme (`GET /requests`, `theme_id` null), on the next tab. */
function OutsideThemes({ t, onOutside }: { t: Dictionary; onOutside: () => void }) {
  const requests = useRequests();
  const outside = requests.data?.filter((f) => f.theme_id === null).length ?? 0;
  if (outside === 0) return null;
  return (
    <p className="pt-2 text-sm">
      <button
        type="button"
        onClick={onOutside}
        title={t.themes.outsideHint}
        className="rounded text-muted-foreground underline-offset-4 outline-none hover:text-foreground hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
      >
        {t.themes.outside(outside)}
      </button>
    </p>
  );
}

function ThemeCard({
  theme,
  bug,
  isNew,
  scrollTo,
  joined,
  t,
}: {
  theme: Theme;
  bug: BugTriage | undefined;
  /** Created by the analysis that just ended (an injected signal's theme): outlined and labelled. */
  isNew: boolean;
  /** The first new card: brought into view once, when the analysis ends. */
  scrollTo: boolean;
  /** Feedback that joined this existing theme in that analysis. */
  joined: number;
  t: Dictionary;
}) {
  const sheet = useFeedbackSheet();
  const ref = useRef<HTMLLIElement>(null);
  useEffect(() => {
    if (scrollTo) ref.current?.scrollIntoView({ behavior: "smooth", block: "center" });
  }, [scrollTo]);
  const requests = theme.requests;
  const titleId = `theme-${theme.id}`;
  return (
    <li
      ref={ref}
      aria-labelledby={titleId}
      className={cn(
        // The whole card opens the theme's panel: the title's button stretches over it (`after:inset-0`), and the
        // card's other controls sit above that layer (`relative z-10`), so each keeps its own action.
        "relative flex flex-col gap-3 rounded-xl border bg-background p-5 transition-colors hover:border-foreground/20",
        isNew && "border-info-dot ring-2 ring-info-line",
      )}
    >
      <div className="flex items-start justify-between gap-3">
        {/* Written by the model (name_themes), French in both locales: its thin violet rule. */}
        <AiBlock className="flex min-w-0 flex-col gap-1">
          <h3 id={titleId} className="leading-snug font-semibold">
            <PanelLink
              to={{ kind: "theme", id: theme.id }}
              aria-label={t.objects.panel.openTheme(theme.label)}
              className="rounded underline-offset-4 outline-none after:absolute after:inset-0 after:rounded-xl after:content-[''] hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
            >
              {/* René's name carries his mark; the PO's own label (ADR-063) none. */}
              <AiText lang="fr" po={theme.generated_label != null}>
                {theme.label}
              </AiText>
            </PanelLink>
          </h3>
          <p className="line-clamp-2 text-sm text-muted-foreground">{theme.user_problems[0] ?? theme.user_problem}</p>
          {theme.user_problems.length > 1 && (
            <p className="text-xs text-muted-foreground">{t.themes.moreProblems(theme.user_problems.length - 1)}</p>
          )}
        </AiBlock>
        <Sparkline weeks={theme.trend.weeks} spike={theme.trend.spike} label={t.themes.weeks(theme.trend.weeks)} />
      </div>

      <div className="flex flex-wrap items-center gap-1.5 [&_a]:relative [&_a]:z-10 [&_button]:relative [&_button]:z-10">
        <AiChip by={theme.generated_by} />
        {isNew && <Badge className="bg-sky-600 text-white">{t.simulate.newTheme}</Badge>}
        {joined > 0 && <Badge variant="secondary">{t.simulate.joined(joined)}</Badge>}
        <ThemeBadges theme={theme} bug={bug} t={t} />
      </div>
      <ThemeCounts theme={theme} t={t} volume={false} />

      {/* Where the theme comes from (its feedback, opened in the panel), then what René made of it (its request). */}
      <div className="mt-auto flex flex-col gap-3 border-t pt-3">
        <p className="flex items-center justify-between gap-3 text-sm">
          <span className="text-muted-foreground">{t.themes.builtFrom(theme.size, theme.accounts)}</span>
          <Button
            variant="outline"
            size="sm"
            onClick={() => sheet?.open({ kind: "theme", id: theme.id, focus: "feedback" })}
            aria-haspopup="dialog"
            data-panel-trigger=""
            className="relative z-10 shrink-0"
          >
            <MessageSquareText aria-hidden />
            {t.themes.seeAll(theme.size)}
          </Button>
        </p>
        <div className="flex flex-col gap-1 text-sm">
          <p className="text-xs font-medium tracking-wide text-muted-foreground uppercase">
            {t.themes.requestFrom(Math.max(requests.length, 1))}
          </p>
          {requests.length > 0 ? (
            // Each request as the chat's chip (its key, René's mark, its title; its card, with its kind, on hover):
            // above the card's stretched link, so a chip opens its request, not the theme.
            <ul className="flex min-w-0 flex-wrap gap-1">
              {requests.map((request) => (
                <li key={request.id} className="relative z-10 flex max-w-full min-w-0">
                  <PanelChip type="request" id={request.id} fallback={request.title} className="max-w-full" />
                </li>
              ))}
            </ul>
          ) : (
            <span className="text-muted-foreground">{t.themes.noRequest}</span>
          )}
        </div>
      </div>
    </li>
  );
}

/**
 * A theme's badges, the same on its card, its panel and its page: rising, its bug request's severity, its feature
 * request's state (in the backlog, or not yet), its flagged feedback. A theme with both requests (TU.8) shows both.
 */
export function ThemeBadges({ theme, bug, t }: { theme: Theme; bug: BugTriage | undefined; t: Dictionary }) {
  const request = themeRequest(theme, "feature") ?? null;
  const created = useCreatedItem(request);
  return (
    <>
      {theme.trend.spike && <SignalBadge signal="attention">{t.themes.rising}</SignalBadge>}
      {themeRequest(theme, "bug") &&
        (bug ? <SeverityBadge bug={bug} t={t} /> : <SignalBadge signal="S3">{t.themes.bug}</SignalBadge>)}
      {request?.matched_ref ? (
        <Badge variant="secondary">{t.themes.matched(request.matched_ref)}</Badge>
      ) : created ? (
        <Badge variant="secondary" title={t.objects.request.createdHint(created.story)}>
          {created.ref ? t.themes.created(created.ref) : t.themes.createdNoRef(created.story)}
        </Badge>
      ) : request ? (
        <Badge variant="outline">{t.themes.newNeed}</Badge>
      ) : null}
      {theme.flagged.length > 0 && (
        <SignalBadge signal="attention" title={t.themes.flaggedWhy}>
          {t.themes.flaggedCount(theme.flagged.length)}
        </SignalBadge>
      )}
    </>
  );
}

/** A theme's counts as its card shows them (the API's): the rise, size, accounts, channels, sentiment. */
/**
 * A theme's numbers, computed by code: the rise when there is one, then one labelled row each for the volume, the
 * channels and the sentiment. `volume` false: the card says it in its footer (« Créé à partir de … »).
 */
export function ThemeCounts({ theme, t, volume = true }: { theme: Theme; t: Dictionary; volume?: boolean }) {
  const rows = t.themes.countsRows;
  const sides = SENTIMENT_SIDES.filter((side) => theme.sentiment[side] > 0);
  return (
    <>
      {theme.trend.spike && (
        <p className={`text-xs ${SIGNAL_TEXT.attention}`}>
          {t.themes.risingDetail(theme.trend.recent, theme.trend.previous)}
        </p>
      )}
      <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-xs">
        {volume && (
          <>
            <dt className="text-muted-foreground">{rows.volume}</dt>
            <dd>{t.themes.volume(theme.size, theme.accounts)}</dd>
          </>
        )}
        <dt className="text-muted-foreground">{rows.channels}</dt>
        <dd>
          {CHANNELS.filter((c) => theme.channels[c]).map((c, i) => (
            <span key={c}>
              {i > 0 && <span className="text-muted-foreground"> · </span>}
              {t.common.channels[c]} <Num>{theme.channels[c]}</Num>
            </span>
          ))}
        </dd>
        {sides.length > 0 && (
          <>
            <dt className="text-muted-foreground">{rows.sentiment}</dt>
            <dd>
              {sides.map((side, i) => (
                <span key={side}>
                  {i > 0 && <span className="text-muted-foreground"> · </span>}
                  <Num>{theme.sentiment[side]}</Num>{" "}
                  {theme.sentiment[side] > 1 ? t.themes.sentiment.sidesMany[side] : t.themes.sentiment.sides[side]}
                </span>
              ))}
            </dd>
          </>
        )}
      </dl>
    </>
  );
}
