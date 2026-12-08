"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight } from "lucide-react";
import { ObjectKey } from "@/components/object-key";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";
import { DASHBOARD_LINKS, toDo, type ToDo } from "@/lib/dashboard";
import type { News } from "@/lib/home";
import type { Dictionary } from "@/lib/i18n/fr";
import { useStories } from "@/lib/objects";
import { cn } from "@/lib/utils";
import { AiText } from "../_components/ai";
import { PanelLink, type SheetView } from "../_components/feedback-sheet";
import { SignalBadge } from "../_components/status";
import { Num, SectionLabel } from "../_components/text";

/** The side panel a line opens: a bug its request, a rising theme its theme, a story its story. */
function viewOf(item: ToDo): SheetView {
  switch (item.kind) {
    case "bug":
      return { kind: "request", id: item.id };
    case "rising":
      return { kind: "theme", id: item.id };
    case "story":
      return { kind: "story", id: item.id };
  }
}

/**
 * « À traiter »: one line per item, in the order lib/dashboard.ts fixes (S1 bugs, rising themes, stories waiting for
 * the PO, then S2 bugs up to six lines), each opening its side panel; then the links to see everything.
 */
export function ToDoList({ news, t }: { news: News | undefined; t: Dictionary }) {
  const d = t.dashboard.toDo;
  const stories = useStories();
  const summary = useQuery({ queryKey: ["insights-summary"], queryFn: api.insightsSummary });
  const list = news && stories.data ? toDo(news.bugs, news.spikes, stories.data) : null;
  return (
    <section aria-labelledby="to-do" className="flex flex-col gap-2">
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <SectionLabel id="to-do">{d.label}</SectionLabel>
        <p className="text-xs text-muted-foreground">{d.hint}</p>
      </div>
      {list === null ? (
        <Skeleton className="h-56 w-full rounded-xl" />
      ) : list.items.length === 0 ? (
        <p className="rounded-xl border border-dashed bg-background p-4 text-sm text-muted-foreground">{d.empty}</p>
      ) : (
        <ul className="flex flex-col divide-y rounded-xl border bg-background">
          {list.items.map((item) => (
            <li key={`${item.kind}:${item.id}`}>
              <PanelLink
                to={viewOf(item)}
                className={cn(
                  "group flex w-full items-center gap-3 px-4 py-2.5 text-sm transition-colors",
                  "outline-none first:rounded-t-xl hover:bg-muted/40 focus-visible:bg-muted/60 focus-visible:ring-3 focus-visible:ring-ring/50",
                )}
              >
                <span className="flex w-24 shrink-0">
                  <Badge item={item} t={t} />
                </span>
                <span className="min-w-0 flex-1 truncate font-medium">
                  <Title item={item} t={t} />
                </span>
                <span className="hidden shrink-0 text-xs text-muted-foreground sm:inline">
                  <Facts item={item} t={t} />
                </span>
                <ArrowRight
                  className="size-4 shrink-0 text-muted-foreground transition-transform group-hover:translate-x-0.5"
                  aria-hidden
                />
              </PanelLink>
            </li>
          ))}
        </ul>
      )}
      <p className="flex flex-wrap gap-x-1.5 text-sm text-muted-foreground">
        {list && list.hidden > 0 && <span>{d.hidden(list.hidden)} ·</span>}
        {summary.data && (
          <>
            <Link href={DASHBOARD_LINKS.bugs} className="underline-offset-4 hover:text-foreground hover:underline">
              {d.allBugs(summary.data.bugs)}
            </Link>
            <span aria-hidden>·</span>
            <Link href={DASHBOARD_LINKS.themes} className="underline-offset-4 hover:text-foreground hover:underline">
              {d.allThemes(summary.data.themes)}
            </Link>
          </>
        )}
        {stories.data && stories.data.length > 0 && (
          <>
            <span aria-hidden>·</span>
            <Link href={DASHBOARD_LINKS.stories} className="underline-offset-4 hover:text-foreground hover:underline">
              {d.allStories(stories.data.length)}
            </Link>
          </>
        )}
      </p>
    </section>
  );
}

function Badge({ item, t }: { item: ToDo; t: Dictionary }) {
  switch (item.kind) {
    case "bug":
      return (
        <SignalBadge signal={item.severity} title={t.triage.levels[item.severity]}>
          {t.triage.badge(item.severity)}
        </SignalBadge>
      );
    case "rising":
      return <SignalBadge signal="attention">{t.themes.rising}</SignalBadge>;
    case "story":
      return <SignalBadge signal="neutral">{t.dashboard.toDo.review}</SignalBadge>;
  }
}

/** The object's name: the model wrote every one of them (its spark); a story's id is code's. */
function Title({ item, t }: { item: ToDo; t: Dictionary }) {
  switch (item.kind) {
    case "bug":
      return <AiText lang="fr">{item.title}</AiText>;
    case "rising":
      return <AiText lang="fr">{item.label}</AiText>;
    case "story":
      return (
        <>
          <span className="mr-1.5 font-normal text-muted-foreground">
            {t.dashboard.toDo.story} <ObjectKey type="story" id={item.id} />
          </span>
          <AiText lang="fr">{item.title}</AiText>
        </>
      );
  }
}

function Facts({ item, t }: { item: ToDo; t: Dictionary }) {
  const d = t.dashboard.toDo;
  switch (item.kind) {
    case "bug":
      return (
        <>
          <Num className="text-foreground">{item.accounts}</Num> {t.themes.accountsNoun(item.accounts)}
        </>
      );
    case "rising":
      return (
        <span title={d.risingHint}>
          <Num className="text-warn">{item.recent}</Num> {d.versus} <Num>{item.previous}</Num>
        </span>
      );
    case "story":
      return item.points === null ? null : (
        <>
          <Num className="text-foreground">{item.points}</Num> {d.points(item.points)}
        </>
      );
  }
}
