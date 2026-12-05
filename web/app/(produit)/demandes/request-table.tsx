"use client";

import Link from "next/link";
import { useMemo } from "react";
import { Badge } from "@/components/ui/badge";
import type { Dictionary } from "@/lib/i18n/fr";
import { useStories } from "@/lib/objects";
import type { BugTriage, CustomerRequest, StoryListItem } from "@/lib/product";
import { AiText } from "../_components/ai";
import { SeverityBadge, useTriage } from "../_components/bug-triage";
import { useCreatedItem, useThemes } from "../_components/catalog";
import { NO_SCOPE } from "../_components/feedback-detail";
import { PanelLink } from "../_components/feedback-sheet";
import { SignalBadge } from "../_components/status";
import { Num } from "../_components/text";
import { IsolatedTag } from "../priorisation/framework-tabs";
import { TITLE_LINK } from "../priorisation/ranking-table";
import { useRanking } from "../priorisation/use-ranking";

/** What a row joins to its request, each from the endpoint that owns it. */
type Joins = {
  themes: ReadonlyMap<number, string>;
  triage: ReadonlyMap<number, BugTriage> | undefined;
  ranks: ReadonlyMap<number, number>;
  stories: ReadonlyMap<number, StoryListItem[]>;
};

/**
 * The joins every row needs, read once for the table: the theme names (`GET /themes`), the bugs' severities (`GET
 * /triage`), the plain ranking's ranks (`GET /prioritize`, no lens, the sprint's capacity) and the stories
 * (`GET /stories`). Each shares its cache entry with the page that owns it.
 */
export function useJoins(): Joins {
  const themes = useThemes();
  const triage = useTriage();
  const ranking = useRanking(NO_SCOPE);
  const stories = useStories();
  return useMemo(() => {
    const byRequest = new Map<number, StoryListItem[]>();
    for (const story of stories.data ?? []) {
      byRequest.set(story.request_id, [...(byRequest.get(story.request_id) ?? []), story]);
    }
    return {
      themes: new Map((themes.data ?? []).map((th) => [th.id, th.label])),
      triage,
      ranks: new Map((ranking.data?.items ?? []).map((i) => [i.request_id, i.rank])),
      stories: byRequest,
    };
  }, [themes.data, triage, ranking.data, stories.data]);
}

/**
 * The requests as one compact table, in the order given: its kind (a bug's severity from the triage), its title
 * (René's, opening the request's side panel), its theme (opening the theme's panel) or « signal isolé », the accounts
 * and evidence behind it, where it stands in the backlog, its stories, and its rank in the plain ranking (a link to
 * Priorisation). Demandes lists every request in it; Analyse › Hors thème the ones no theme carries.
 */
export function RequestTable({ requests, joins, t }: { requests: readonly CustomerRequest[]; joins: Joins; t: Dictionary }) {
  const c = t.catalogue.columns;
  return (
    <section className="overflow-x-auto rounded-xl border bg-background">
      <table className="w-full text-sm">
        <thead className="border-b bg-muted/40 text-left text-xs text-muted-foreground">
          <tr>
            <th scope="col" className="px-3 py-2 font-medium">
              {c.kind}
            </th>
            <th scope="col" className="px-3 py-2 font-medium">
              {c.request}
            </th>
            <th scope="col" className="px-3 py-2 text-right font-medium">
              {c.accounts}
            </th>
            <th scope="col" className="px-3 py-2 text-right font-medium">
              {c.evidence}
            </th>
            <th scope="col" className="px-3 py-2 font-medium">
              {c.backlog}
            </th>
            <th scope="col" className="px-3 py-2 font-medium">
              {c.stories}
            </th>
            <th scope="col" className="px-3 py-2 text-right font-medium">
              {c.rank}
            </th>
          </tr>
        </thead>
        <tbody className="divide-y">
          {requests.map((request) => (
            <RequestRow key={request.id} request={request} joins={joins} t={t} />
          ))}
        </tbody>
      </table>
    </section>
  );
}

function RequestRow({ request, joins, t }: { request: CustomerRequest; joins: Joins; t: Dictionary }) {
  const c = t.catalogue;
  const bug = joins.triage?.get(request.id);
  const themeLabel = request.theme_id === null ? undefined : joins.themes.get(request.theme_id);
  const rank = joins.ranks.get(request.id);
  const stories = joins.stories.get(request.id) ?? [];
  return (
    <tr className="align-middle">
      <td className="px-3 py-2.5 whitespace-nowrap">
        {request.kind === "bug" ? (
          bug ? (
            <SeverityBadge bug={bug} t={t} />
          ) : (
            <SignalBadge signal="S3">{c.bug}</SignalBadge>
          )
        ) : (
          <Badge variant="outline" className="font-normal text-muted-foreground">
            {c.feature}
          </Badge>
        )}
      </td>
      <td className="min-w-64 px-3 py-2.5">
        <p>
          <PanelLink
            to={{ kind: "request", id: request.id }}
            aria-label={t.objects.panel.openRequest(request.title)}
            className={TITLE_LINK}
          >
            <AiText lang="fr">{request.title}</AiText>
          </PanelLink>
        </p>
        <p className="mt-0.5 text-xs text-muted-foreground">
          {request.theme_id !== null ? (
            <PanelLink
              to={{ kind: "theme", id: request.theme_id }}
              aria-label={t.objects.panel.openTheme(themeLabel ?? String(request.theme_id))}
              className="rounded underline-offset-4 outline-none hover:text-foreground hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
            >
              <span className="mr-1">{c.theme}</span>
              <span lang="fr">{themeLabel ?? t.objects.panel.name("theme", request.theme_id)}</span>
            </PanelLink>
          ) : (
            <IsolatedTag t={t} />
          )}
        </p>
      </td>
      <td className="px-3 py-2.5 text-right">
        <Num>{request.accounts}</Num>
      </td>
      <td className="px-3 py-2.5 text-right">
        <Num>{request.evidence_count}</Num>
      </td>
      <td className="px-3 py-2.5 text-xs whitespace-nowrap">
        <BacklogState request={request} t={t} />
      </td>
      <td className="px-3 py-2.5 text-xs whitespace-nowrap text-muted-foreground">
        {stories.length === 0 ? (
          "—"
        ) : (
          <span className="flex flex-wrap items-center gap-1.5">
            {c.stories(stories.length)}
            {stories.some((s) => s.waiting) && <SignalBadge signal="neutral">{t.dashboard.toDo.review}</SignalBadge>}
          </span>
        )}
      </td>
      <td className="px-3 py-2.5 text-right whitespace-nowrap">
        {rank !== undefined ? (
          <Link
            href={`/priorisation?request=${request.id}`}
            title={c.rankTitle}
            className="rounded underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
          >
            {c.rankPrefix} <Num className="font-medium">{rank}</Num>
          </Link>
        ) : (
          <span className="text-muted-foreground" title={request.kind === "bug" ? c.bugNotRanked : c.notRanked}>
            —
          </span>
        )}
      </td>
    </tr>
  );
}

/**
 * Where a request stands in the Plane backlog, as its theme's badges say it (TU.6's rule): matched with an item by
 * the backlog check, created there by an approved story, or not yet there.
 */
function BacklogState({ request, t }: { request: CustomerRequest; t: Dictionary }) {
  const created = useCreatedItem(request);
  if (request.matched_ref) return <span>{t.catalogue.inBacklog(request.matched_ref)}</span>;
  if (created) {
    return (
      <span title={t.objects.request.createdHint(created.story)}>
        {created.ref ? t.catalogue.inBacklog(created.ref) : t.themes.createdNoRef(created.story)}
      </span>
    );
  }
  return <span className="text-muted-foreground">{t.themes.newNeed}</span>;
}
