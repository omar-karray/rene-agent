"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { ObjectKey } from "@/components/object-key";
import { Skeleton } from "@/components/ui/skeleton";
import { bugsToHandle, DASHBOARD_LINKS, risingThemes, storiesToReview } from "@/lib/dashboard";
import type { BugNews } from "@/lib/home";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatKey } from "@/lib/keys";
import type { StoryListItem, Theme } from "@/lib/product";
import { titleByPo } from "@/lib/written-by";
import { useStories } from "@/lib/objects";
import { cn } from "@/lib/utils";
import { Sparkline } from "../analyse/sparkline";
import { AiText } from "../_components/ai";
import { useRefName, useThemes } from "../_components/catalog";
import { ErrorNote } from "../_components/error-note";
import { PanelLink, type SheetView } from "../_components/feedback-sheet";
import { SIGNAL_TEXT, SignalBadge } from "../_components/status";
import { Num } from "../_components/text";

/*
 * The dashboard's blocks, one object type each: « Bugs à traiter » (bug requests), « Thèmes en hausse » (themes),
 * « Stories à relire » (stories), and the shell they share with « Qui parle ». A block names its object, says how
 * many there are and how they are ordered, and links to the screen that holds them all; each line opens its object
 * in the side panel. Code picks and orders the lines (lib/dashboard.ts); René wrote the titles (violet).
 */

/** A block: its heading, its count, one line on its order, « Voir tout » to its screen, then its content. */
export function Block({
  id,
  title,
  count,
  hint,
  href,
  t,
  className,
  children,
}: {
  id: string;
  title: string;
  count?: number;
  hint: ReactNode;
  href: string;
  t: Dictionary;
  className?: string;
  children: ReactNode;
}) {
  return (
    <section
      aria-labelledby={id}
      className={cn("flex min-w-0 flex-col overflow-hidden rounded-xl border bg-background", className)}
    >
      <header className="flex items-start gap-3 border-b px-4 pt-3 pb-2.5">
        <div className="flex min-w-0 flex-1 flex-col gap-0.5">
          <h2 id={id} className="flex items-baseline gap-2 text-sm font-semibold">
            {title}
            {count !== undefined && <Num className="text-sm font-normal text-muted-foreground">{count}</Num>}
          </h2>
          <div className="text-xs text-muted-foreground">{hint}</div>
        </div>
        <Link
          href={href}
          className={cn(
            "group inline-flex shrink-0 items-center gap-1 rounded-md py-0.5 text-xs text-muted-foreground",
            "outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50",
          )}
        >
          {t.dashboard.seeAll}
          <ArrowRight className="size-3.5 transition-transform group-hover:translate-x-0.5" aria-hidden />
        </Link>
      </header>
      {children}
    </section>
  );
}

/** Lines of a block, separated by a hairline. */
function Lines({ children }: { children: ReactNode }) {
  return <ul className="flex flex-col divide-y">{children}</ul>;
}

/** One line: the whole of it opens its object in the side panel. */
function Line({ to, label, children }: { to: SheetView; label?: string; children: ReactNode }) {
  return (
    <li>
      <PanelLink
        to={to}
        aria-label={label}
        className={cn(
          "flex w-full items-center gap-3 px-4 py-2 text-sm transition-colors",
          "outline-none hover:bg-muted/40 focus-visible:bg-muted/60",
          "focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:ring-inset",
        )}
      >
        {children}
      </PanelLink>
    </li>
  );
}

/** A calm one-line note: a block with nothing in it. */
function Empty({ children }: { children: ReactNode }) {
  return <p className="px-4 py-6 text-sm text-muted-foreground">{children}</p>;
}

/** Placeholder lines while a block loads. */
function Loading({ lines, tall = false }: { lines: number; tall?: boolean }) {
  return (
    <div className="flex flex-col gap-3 px-4 py-3" aria-hidden>
      {Array.from({ length: lines }, (_, i) => (
        <Skeleton key={i} className={cn("w-full rounded-md", tall ? "h-9" : "h-6")} />
      ))}
    </div>
  );
}

/** The lines a block left out, with a link to see them. */
function More({ n, href, children }: { n: number; href: string; children: ReactNode }) {
  if (n === 0) return null;
  return (
    <Link
      href={href}
      className="border-t px-4 py-2 text-xs text-muted-foreground outline-none hover:text-foreground hover:underline"
    >
      {children}
    </Link>
  );
}

// ── Bugs à traiter ──────────────────────────────────────────────────────────────────────────────────

/** The S1 and S2 bug requests (`GET /home/since`), S1 first, the widest first within a severity. */
export function BugsBlock({ bugs, t }: { bugs: readonly BugNews[] | undefined; t: Dictionary }) {
  const d = t.dashboard.bugs;
  const list = bugs ? bugsToHandle(bugs) : null;
  return (
    <Block
      id="dashboard-bugs"
      title={d.label}
      count={list ? list.S1 + list.S2 : undefined}
      hint={list ? d.hint(list.S1, list.S2) : <Skeleton className="h-4 w-56" />}
      href={DASHBOARD_LINKS.bugs}
      t={t}
    >
      {list === null ? (
        <Loading lines={6} tall />
      ) : list.items.length === 0 ? (
        <Empty>{d.empty}</Empty>
      ) : (
        <>
          <Lines>
            {list.items.map((bug) => (
              <BugLine key={bug.request_id} bug={bug} t={t} />
            ))}
          </Lines>
          <More n={list.hidden} href={DASHBOARD_LINKS.bugs}>
            {d.hidden(list.hidden)}
          </More>
        </>
      )}
    </Block>
  );
}

/** Severity, then René's title over its key and what changed since the last visit; the accounts it touches. */
function BugLine({ bug, t }: { bug: BugNews; t: Dictionary }) {
  const d = t.dashboard.bugs;
  const by = useRefName({ type: "request", id: bug.request_id }); // who wrote its title, from the catalogue
  return (
    <Line to={{ kind: "request", id: bug.request_id }}>
      <span className="flex w-10 shrink-0">
        <SignalBadge signal={bug.severity} title={t.triage.levels[bug.severity]}>
          {bug.severity}
        </SignalBadge>
      </span>
      <span className="flex min-w-0 flex-1 flex-col gap-0.5">
        <span className="truncate font-medium">
          <AiText lang="fr" po={by.byPo ?? false} live={{ target: formatKey("request", bug.request_id) }}>
            {bug.title}
          </AiText>
        </span>
        <span className="flex min-w-0 items-center gap-2 text-xs text-muted-foreground">
          <ObjectKey type="request" id={bug.request_id} className="shrink-0 whitespace-nowrap" />
          {bug.new && (
            <SignalBadge signal="info" title={d.isNewHint} className="h-4 px-1.5 text-[11px]">
              {d.isNew}
            </SignalBadge>
          )}
          {bug.new_reports > 0 && <span className="truncate">{d.newReports(bug.new_reports)}</span>}
        </span>
      </span>
      <span className="w-20 shrink-0 text-right text-xs text-muted-foreground" title={d.accountsHint}>
        <Num className="text-sm font-medium text-foreground">{bug.accounts}</Num> {t.themes.accountsNoun(bug.accounts)}
      </span>
    </Line>
  );
}

// ── Thèmes en hausse ────────────────────────────────────────────────────────────────────────────────

/** The themes the API flags as rising (`GET /themes`), the largest rise first, with their last 8 weeks. */
export function RisingBlock({ t }: { t: Dictionary }) {
  const d = t.dashboard.rising;
  const themes = useThemes();
  const list = themes.data ? risingThemes(themes.data) : null;
  return (
    <Block
      id="dashboard-rising"
      title={d.label}
      count={list ? list.items.length + list.hidden : undefined}
      hint={d.hint}
      href={DASHBOARD_LINKS.themes}
      t={t}
    >
      {themes.isError ? (
        <div className="p-4">
          <ErrorNote error={themes.error} />
        </div>
      ) : list === null ? (
        <Loading lines={4} />
      ) : list.items.length === 0 ? (
        <Empty>{d.empty}</Empty>
      ) : (
        <>
          <Lines>
            {list.items.map((theme) => (
              <ThemeLine key={theme.id} theme={theme} t={t} />
            ))}
          </Lines>
          <More n={list.hidden} href={DASHBOARD_LINKS.themes}>
            {d.hidden(list.hidden)}
          </More>
        </>
      )}
    </Block>
  );
}

/** René's name for the theme, its 8 weeks of feedback, and the rise « 34 contre 18 ». */
function ThemeLine({ theme, t }: { theme: Theme; t: Dictionary }) {
  const d = t.dashboard.rising;
  return (
    <Line to={{ kind: "theme", id: theme.id }} label={t.objects.panel.openTheme(theme.label)}>
      <span className="min-w-0 flex-1 truncate font-medium">
        <AiText lang="fr" po={titleByPo(theme)} live={{ target: formatKey("theme", theme.id) }}>
          {theme.label}
        </AiText>
      </span>
      <Sparkline weeks={theme.trend.weeks} spike={theme.trend.spike} label={t.themes.weeks(theme.trend.weeks)} />
      <span className="w-24 shrink-0 text-right text-xs text-muted-foreground" title={d.riseHint}>
        <Num className={cn("text-sm font-medium", SIGNAL_TEXT.attention)}>{theme.trend.recent}</Num> {d.versus}{" "}
        <Num>{theme.trend.previous}</Num>
      </span>
    </Line>
  );
}

// ── Stories à relire ────────────────────────────────────────────────────────────────────────────────

/** The stories waiting for the PO's review (`GET /stories`), in the API's order. */
export function StoriesBlock({ t }: { t: Dictionary }) {
  const d = t.dashboard.stories;
  const stories = useStories();
  const list = stories.data ? storiesToReview(stories.data) : null;
  return (
    <Block
      id="dashboard-stories"
      title={d.label}
      count={list ? list.items.length + list.hidden : undefined}
      hint={d.hint}
      href={DASHBOARD_LINKS.stories}
      t={t}
    >
      {stories.isError ? (
        <div className="p-4">
          <ErrorNote error={stories.error} />
        </div>
      ) : list === null ? (
        <Loading lines={3} tall />
      ) : list.items.length === 0 ? (
        <Empty>{d.empty}</Empty>
      ) : (
        <>
          <Lines>
            {list.items.map((story) => (
              <StoryLine key={story.story_id} story={story} t={t} />
            ))}
          </Lines>
          <More n={list.hidden} href={DASHBOARD_LINKS.stories}>
            {d.hidden(list.hidden)}
          </More>
        </>
      )}
    </Block>
  );
}

/**
 * The story's title (the assistant's mark, or the PO's while their edit stands) over its key and its INVEST verdict;
 * its estimate in points.
 */
function StoryLine({ story, t }: { story: StoryListItem; t: Dictionary }) {
  const d = t.dashboard.stories;
  const l = t.stories.row.facts;
  const verdict = story.invest_passed === null ? "none" : story.invest_passed ? "passed" : "review";
  return (
    <Line to={{ kind: "story", id: story.story_id }}>
      <span className="flex min-w-0 flex-1 flex-col gap-0.5">
        <span className="truncate font-medium">
          <AiText lang="fr" po={titleByPo(story)} live={{ target: formatKey("story", story.story_id) }}>
            {story.title}
          </AiText>
        </span>
        <span className="flex min-w-0 items-center gap-2 text-xs text-muted-foreground">
          <ObjectKey type="story" id={story.story_id} className="shrink-0 whitespace-nowrap" />
          {verdict !== "none" && (
            <span title={l.investTitle[verdict]} className={cn(verdict === "review" && SIGNAL_TEXT.attention)}>
              {l.invest[verdict]}
            </span>
          )}
        </span>
      </span>
      {story.points !== null && (
        <span className="w-20 shrink-0 text-right text-xs text-muted-foreground">
          <Num className="text-sm font-medium text-foreground">{story.points}</Num> {d.points(story.points)}
        </span>
      )}
    </Line>
  );
}
