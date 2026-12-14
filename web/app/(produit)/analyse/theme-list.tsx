"use client";

import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { ArrowRight, MessageSquareText } from "lucide-react";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";
import type { Dictionary } from "@/lib/i18n/fr";
import { CHANNELS, themeRequest, type BugTriage, type Theme } from "@/lib/product";
import { draftKey, formatKey } from "@/lib/keys";
import { workingLabel, type ObjectWork, type WorkRow } from "@/lib/live-work";
import { titleByPo } from "@/lib/written-by";
import type { RowPhase } from "@/lib/live-changes";
import { cn } from "@/lib/utils";
import { AiBlock, AiChip, AiText } from "../_components/ai";
import { BacklogSentence } from "../_components/backlog-key";
import { useCreatedItem, useRequests } from "../_components/catalog";
import { SeverityBadge, useTriage } from "../_components/bug-triage";
import { ErrorNote } from "../_components/error-note";
import { PanelLink, useFeedbackSheet } from "../_components/feedback-sheet";
import { PanelChip } from "../_components/object-chip";
import { phaseClass, useLiveList, useLiveRow } from "../_components/live/live-text";
import { useReneDrafts, useReneOn, useReneSaved, useRefetchOnWork } from "../_components/live/live-work";
import { ReneWorking, TypedText, useFlipLanding, WorkLine } from "../_components/live/rene-work";
import { SIGNAL_TEXT, SignalBadge } from "../_components/status";
import { Num, SectionLabel } from "../_components/text";
import type { Fresh } from "./analysis-run";
import { ChannelIcon } from "../flux/channel-icon";
import { Sparkline } from "./sparkline";

const SENTIMENT_SIDES = ["negative", "neutral", "positive", "unknown"] as const;
const NO_THEMES: readonly Theme[] = [];
const themeKey = (theme: Theme) => formatKey("theme", theme.id);
const requestKey = (request: { id: number }) => formatKey("request", request.id);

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
  // A live change's cards: a merged or deleted theme fades out at its place, a new one fades in.
  const cards = useLiveList(themes.data ?? NO_THEMES, themeKey);
  // The themes René forms now (R7 board 4): first in the grid; once saved, until the list read again holds them.
  const drafts = useThemeDrafts(themes.data);
  const grid = useRef<HTMLUListElement>(null);
  useFlipLanding(grid, [...drafts.map((d) => d.key), ...cards.map((c) => c.key)].join(" "), landingOf(drafts));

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
      <ul ref={grid} className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
        {drafts.map((draft) => (
          <DraftThemeCard key={draft.key} draft={draft} t={t} />
        ))}
        {cards.map(({ key, item: theme, phase }) => (
          <ThemeCard
            key={key}
            phase={phase}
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
  phase,
  theme,
  bug,
  isNew,
  scrollTo,
  joined,
  t,
}: {
  /** A live change brings it (fades in) or takes it (fades out, at its place). */
  phase: RowPhase;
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
  const requests = useLiveList(theme.requests, requestKey);
  const key = formatKey("theme", theme.id);
  const changed = useLiveRow(key);
  const titleId = `theme-${theme.id}`;
  return (
    <li
      ref={ref}
      aria-labelledby={titleId}
      data-live-key={key}
      className={cn(
        // The whole card opens the theme's panel: the title's button stretches over it (`after:inset-0`), and the
        // card's other controls sit above that layer (`relative z-10`), so each keeps its own action.
        "relative flex flex-col gap-4 rounded-xl border bg-background p-5 transition-colors hover:border-foreground/20",
        isNew && "border-info-dot ring-2 ring-info-line",
        changed,
        phaseClass(phase),
      )}
    >
      <div className="flex items-start justify-between gap-4">
        {/* What René wrote (name_themes), French in both locales: its thin violet rule, his provenance chip under
            it, above the card's stretched link. */}
        <AiBlock className="flex min-w-0 flex-col gap-1">
          <h3 id={titleId} className="leading-snug font-semibold">
            <PanelLink
              to={{ kind: "theme", id: theme.id }}
              aria-label={t.objects.panel.openTheme(theme.label)}
              className="rounded underline-offset-4 outline-none after:absolute after:inset-0 after:rounded-xl after:content-[''] hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
            >
              {/* René's name carries his mark; the PO's own label (ADR-063) the PO's. A change plays as it lands. */}
              <AiText lang="fr" po={titleByPo(theme)} live={{ target: key }}>
                {theme.label}
              </AiText>
            </PanelLink>
          </h3>
          <p className="line-clamp-2 text-sm text-muted-foreground">{theme.user_problems[0] ?? theme.user_problem}</p>
          {theme.user_problems.length > 1 && (
            <p className="text-xs text-muted-foreground">{t.themes.moreProblems(theme.user_problems.length - 1)}</p>
          )}
          <AiChip by={theme.generated_by} className="relative z-10 mt-1.5 w-fit" />
        </AiBlock>
        <Sparkline weeks={theme.trend.weeks} spike={theme.trend.spike} label={t.themes.weeks(theme.trend.weeks)} />
      </div>

      {/* Where the theme stands, by code: its signals on their own row (none: no row), then its numbers. */}
      <div className="flex flex-col gap-2.5">
        <div className="flex flex-wrap items-center gap-1.5 empty:hidden">
          {isNew && <SignalBadge signal="info">{t.analysisRun.newTheme}</SignalBadge>}
          {joined > 0 && <SignalBadge signal="neutral">{t.analysisRun.joined(joined)}</SignalBadge>}
          <ThemeBadges theme={theme} bug={bug} t={t} />
        </div>
        <ThemeCounts theme={theme} t={t} volume={false} tone={false} />
      </div>

      {/* Where it comes from (its feedback, opened in the panel: the sentence is the action), then what René made of
          it (its requests). */}
      <div className="flex flex-col gap-4 pt-1">
        <button
          type="button"
          onClick={() => sheet?.open({ kind: "theme", id: theme.id, focus: "feedback" })}
          aria-haspopup="dialog"
          data-panel-trigger=""
          title={t.themes.seeAll(theme.size)}
          className={cn(
            "group/from relative z-10 inline-flex w-fit items-center gap-1.5 rounded text-left text-sm",
            "text-muted-foreground underline-offset-4 outline-none hover:text-foreground hover:underline",
            "focus-visible:ring-3 focus-visible:ring-ring/50",
          )}
        >
          <MessageSquareText className="size-3.5 shrink-0" aria-hidden />
          {t.themes.builtFrom(theme.size, theme.accounts)}
          <ArrowRight className="size-3.5 shrink-0 transition-transform group-hover/from:translate-x-0.5" aria-hidden />
        </button>
        <div className="flex flex-col gap-2">
          <p className="flex min-w-0 items-center gap-2 text-xs font-medium text-muted-foreground">
            {t.objects.theme.request(theme.requests.length)}
            {/* René ranging requests here (`assign_to_themes`), then how many joined, on the line they join */}
            <ThemeRequestsWork themeId={theme.id} />
          </p>
          {requests.length > 0 ? (
            // Each request as the chat's chip (its key, René's mark, its title; its card, with its kind, on hover),
            // one per line: above the card's stretched link, so a chip opens its request, not the theme.
            <ul className="flex min-w-0 flex-col items-start gap-1.5">
              {requests.map(({ key: k, item: request, phase: p }) => (
                <li key={k} className={cn("relative z-10 flex max-w-full min-w-0", phaseClass(p))}>
                  <PanelChip type="request" id={request.id} fallback={request.title} className="max-w-full" />
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-muted-foreground">{t.themes.noRequest}</p>
          )}
        </div>
      </div>
    </li>
  );
}

/**
 * A theme's badges, the same on its card, its panel and its page, all one chip family (status.tsx): rising, its bug
 * request's severity, its feature request's state (in the backlog, or not yet), its flagged feedback. A theme with
 * both requests (TU.8) shows both.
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
        <SignalBadge signal="neutral">
          <BacklogSentence text={t.themes.matched(request.matched_ref)} refText={request.matched_ref} />
        </SignalBadge>
      ) : created ? (
        <SignalBadge signal="neutral" title={t.objects.request.createdHint(created.story)}>
          {created.ref ? (
            <BacklogSentence text={t.themes.created(created.ref)} refText={created.ref} />
          ) : (
            t.themes.createdNoRef(created.story)
          )}
        </SignalBadge>
      ) : request ? (
        <SignalBadge signal="quiet">{t.themes.newNeed}</SignalBadge>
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
/** A figure in a theme's numbers: the value stands out, its label (a word, an icon) stays muted. */
const VALUE = "font-medium text-foreground";

export function ThemeCounts({
  theme,
  t,
  volume = true,
  tone = true,
}: {
  theme: Theme;
  t: Dictionary;
  volume?: boolean;
  /** The tone of the feedback (René's reading of each item, sorted and counted by code): the panel and the page. */
  tone?: boolean;
}) {
  const rows = t.themes.countsRows;
  const sides = tone ? SENTIMENT_SIDES.filter((side) => theme.sentiment[side] > 0) : [];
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
        {/* Each channel by its Flux icon (its name on hover and for a screen reader), the count beside it. */}
        <dd className="flex flex-wrap items-center gap-x-3 gap-y-1">
          {CHANNELS.filter((c) => theme.channels[c]).map((c) => (
            <span key={c} title={t.common.channels[c]} className="inline-flex items-center gap-1">
              <ChannelIcon channel={c} className="text-muted-foreground" />
              <span className="sr-only">{t.common.channels[c]}</span>
              <Num className={VALUE}>{theme.channels[c]}</Num>
            </span>
          ))}
        </dd>
        {sides.length > 0 && (
          <>
            <dt
              title={t.themes.toneHint}
              className="cursor-help text-muted-foreground underline decoration-dotted underline-offset-4"
            >
              {rows.sentiment}
            </dt>
            <dd className="flex flex-wrap items-center gap-x-3 gap-y-1">
              {sides.map((side) => (
                <span key={side}>
                  <Num className={VALUE}>{theme.sentiment[side]}</Num>{" "}
                  <span className="text-muted-foreground">
                    {theme.sentiment[side] > 1 ? t.themes.sentiment.sidesMany[side] : t.themes.sentiment.sides[side]}
                  </span>
                </span>
              ))}
            </dd>
          </>
        )}
      </dl>
    </>
  );
}

// ── René forming a theme (R7 board 4) ───────────────────────────────────────────────────────────────

/** A theme being formed, or just saved and not yet in the list. */
type ThemeDraft = { key: string; id: number | null; work: ObjectWork };

const SAVES_A_THEME = (row: WorkRow) => row.kind === "theme" && row.phase === "end" && row.step === "save_themes";
const THEME_KEYS = [["themes"], ["theme"], ["requests"]] as const;

function useThemeDrafts(themes: readonly Theme[] | undefined): ThemeDraft[] {
  const drafts = useReneDrafts("theme");
  const saved = useReneSaved("theme");
  useRefetchOnWork(SAVES_A_THEME, THEME_KEYS);
  const held = new Set(themes?.map((th) => th.id));
  return [
    ...drafts.map((d) => ({ key: `draft:${d.run_id}:${d.draft}`, id: null, work: d })),
    ...saved.filter((s) => !held.has(s.id)).map((s) => ({ key: formatKey("theme", s.id), id: s.id, work: s.work })),
  ];
}

const landingCache = new WeakMap<readonly ThemeDraft[], readonly string[]>();
function landingOf(drafts: readonly ThemeDraft[]): readonly string[] {
  const held = landingCache.get(drafts);
  if (held) return held;
  const keys = drafts.filter((d) => d.id !== null).map((d) => d.key);
  landingCache.set(drafts, keys);
  return keys;
}

const requestIdsOf = (work: ObjectWork): number[] =>
  Array.isArray(work.facts.request_ids) ? work.facts.request_ids.filter((v): v is number => typeof v === "number") : [];

/**
 * A theme René forms: first in the grid, a dashed edge, the step (« regroupe les demandes », « nomme le thème ») and
 * its time in his violet, the title typed in once named (the shimmer before), « Ses demandes · 3 réunies » with each
 * request as a chip ringed in his violet; at the save today's « Nouveau thème » card takes its place.
 */
function DraftThemeCard({ draft, t }: { draft: ThemeDraft; t: Dictionary }) {
  const { work } = draft;
  const title = typeof work.facts.title === "string" && work.facts.title !== "" ? work.facts.title : null;
  const ids = requestIdsOf(work);
  return (
    <li
      data-live-key={draft.key}
      data-rene-draft=""
      aria-busy={draft.id === null}
      className="relative flex animate-in flex-col gap-4 self-start rounded-xl border border-dashed border-ai/40 bg-background p-5 duration-300 fade-in-0"
    >
      <AiBlock className="flex min-w-0 flex-col gap-2">
        <span className="flex min-w-0 items-center gap-2 text-xs">
          {draft.id !== null && <span className="font-mono text-muted-foreground">{formatKey("theme", draft.id)}</span>}
          {draft.id === null && title === null && <span className="font-mono text-muted-foreground">{draftKey("theme")}</span>}
          {work.phase === "start" && <ReneWorking label={workingLabel(work, t.live)} since={work.since} />}
        </span>
        {title !== null ? (
          <h3 lang="fr" className="leading-snug font-semibold">
            <AiText lang="fr">
              <TypedText text={title} />
            </AiText>
          </h3>
        ) : (
          <Skeleton aria-hidden className="h-4 w-3/5" />
        )}
        <div aria-hidden className="flex flex-col gap-1.5">
          <Skeleton className="h-3 w-full" />
          <Skeleton className="h-3 w-2/5" />
        </div>
      </AiBlock>
      {ids.length > 0 && (
        <div className="flex flex-col gap-2">
          <p className="text-xs font-medium text-muted-foreground">
            {t.objects.theme.request(ids.length)} · <span className="font-normal">{t.live.gathered(ids.length)}</span>
          </p>
          <ul className="flex min-w-0 flex-col items-start gap-1.5">
            {ids.map((id) => (
              <li key={id} className="relative z-10 flex max-w-full min-w-0">
                {/* gathered by René: his ring until the theme is saved */}
                <PanelChip type="request" id={id} className="max-w-full ring-1 ring-ai/40" />
              </li>
            ))}
          </ul>
        </div>
      )}
    </li>
  );
}

/** The steps that work on a saved theme's requests (`assign_to_themes`, then its save). */
const RANGING: ReadonlySet<string> = new Set(["assign_to_themes", "save_themes"]);

/** On « Ses demandes »: « range 2 demandes ici » while René ranges them, « +2 demandes » for the 30 s after. */
function ThemeRequestsWork({ themeId }: { themeId: number }) {
  const work = useReneOn("theme", themeId);
  if (work === null || !RANGING.has(work.step)) return null;
  return <WorkLine work={work} className="ml-auto font-normal" />;
}
