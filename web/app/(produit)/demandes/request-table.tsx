"use client";

import { useMemo, type ReactNode } from "react";
import { ArrowDown, ArrowUp, ArrowUpDown } from "lucide-react";
import type { Dictionary } from "@/lib/i18n/fr";
import { useStories } from "@/lib/objects";
import type { BugTriage, CustomerRequest, StoryListItem } from "@/lib/product";
import type { RequestSort, SortKey } from "@/lib/requests";
import { titleByPo } from "@/lib/written-by";
import { cn } from "@/lib/utils";
import { formatKey } from "@/lib/keys";
import type { RowPhase } from "@/lib/live-changes";
import { AiText } from "../_components/ai";
import { useTriage } from "../_components/bug-triage";
import { useThemes } from "../_components/catalog";
import { PanelLink } from "../_components/feedback-sheet";
import { RequestKindBadge } from "../_components/request-detail";
import { SignalBadge } from "../_components/status";
import { Num } from "../_components/text";
import { IsolatedTag, TITLE_LINK } from "../_components/request-tags";
import { phaseClass, useLiveList, useLiveRow } from "../_components/live/live-text";
import { DraftRequestRow, RequestBacklogLine, type RequestDraft } from "./request-live";
import { usePlan } from "../priorisation/use-plan";

/** What a row joins to its request, each from the endpoint that owns it. */
export type Joins = {
  themes: ReadonlyMap<number, string>;
  triage: ReadonlyMap<number, BugTriage> | undefined;
  ranks: ReadonlyMap<number, number>;
  stories: ReadonlyMap<number, StoryListItem[]>;
};

/**
 * The joins every row needs, read once for the table: the theme names (`GET /themes`), the bugs' severities (`GET
 * /triage`), the features' places in the plan (`GET /prioritize`, no lens) and the stories
 * (`GET /stories`). Each shares its cache entry with the page that owns it.
 */
export function useJoins(): Joins {
  const themes = useThemes();
  const triage = useTriage();
  const plan = usePlan(null);
  const stories = useStories();
  return useMemo(() => {
    const byRequest = new Map<number, StoryListItem[]>();
    for (const story of stories.data ?? []) {
      byRequest.set(story.request_id, [...(byRequest.get(story.request_id) ?? []), story]);
    }
    return {
      themes: new Map((themes.data ?? []).map((th) => [th.id, th.label])),
      triage,
      ranks: new Map((plan.data?.features ?? []).map((i) => [i.request_id, i.position])),
      stories: byRequest,
    };
  }, [themes.data, triage, plan.data, stories.data]);
}

const requestKey = (request: CustomerRequest) => formatKey("request", request.id);

/**
 * The requests as one compact table, in the order given: its kind (a bug's severity from the triage), its title
 * (René's, opening the request's side panel), its theme (opening the theme's panel) or « signal isolé », the accounts
 * and evidence behind it, where it stands in the backlog, its stories, and its rank in the plain ranking (opening the
 * request's panel at « Pourquoi ce rang ? »). Demandes lists every request in it; Analyse › Hors thème the ones no theme carries.
 */
export function RequestTable({
  requests,
  joins,
  t,
  isolatedTag = true,
  sort,
  onSort,
  drafts = [],
}: {
  requests: readonly CustomerRequest[];
  joins: Joins;
  t: Dictionary;
  /** « signal isolé » under a request with no theme; off where every row has none (Analyse's « Hors thème »). */
  isolatedTag?: boolean;
  /** The sort shown on the headers, and what a header's click asks for; without them the headers are plain. */
  sort?: RequestSort;
  onSort?: (key: SortKey) => void;
  /** The requests René writes now: a row each, first under the sort line (`useRequestDrafts`). */
  drafts?: readonly RequestDraft[];
}) {
  const c = t.catalogue.columns;
  // A live change's rows: a merged or removed request fades out at its place, a new one fades in.
  const rows = useLiveList(requests, requestKey);
  const head = (key: SortKey, label: string, align: "left" | "right" = "left"): ReactNode =>
    sort && onSort ? (
      <SortHeader column={key} label={label} sort={sort} onSort={onSort} align={align} t={t} />
    ) : (
      <th scope="col" className={cn("px-3 py-2 font-medium", align === "right" && "text-right")}>
        {label}
      </th>
    );
  return (
    <section className="overflow-x-auto rounded-xl border bg-background">
      <table className="w-full text-sm">
        <thead className="border-b bg-muted/40 text-left text-xs text-muted-foreground">
          <tr>
            <th scope="col" className="px-3 py-2 font-medium">
              {c.kind}
            </th>
            {head("title", c.request)}
            {head("accounts", c.accounts, "right")}
            {head("evidence", c.evidence, "right")}
            <th scope="col" className="px-3 py-2 font-medium">
              {c.backlog}
            </th>
            <th scope="col" className="px-3 py-2 font-medium">
              {c.stories}
            </th>
            {head("rank", c.rank, "right")}
          </tr>
        </thead>
        <tbody className="divide-y">
          {drafts.map((draft) => (
            <DraftRequestRow key={draft.key} draft={draft} t={t} />
          ))}
          {rows.map(({ key, item: request, phase }) => (
            <RequestRow key={key} request={request} joins={joins} t={t} isolatedTag={isolatedTag} phase={phase} />
          ))}
        </tbody>
      </table>
    </section>
  );
}

/**
 * A sortable column's header: a button with the column's name and the sort's arrow (both arrows, faint, when another
 * column sorts); `aria-sort` says the order to a screen reader.
 */
function SortHeader({
  column,
  label,
  sort,
  onSort,
  align,
  t,
}: {
  column: SortKey;
  label: string;
  sort: RequestSort;
  onSort: (key: SortKey) => void;
  align: "left" | "right";
  t: Dictionary;
}) {
  const active = sort.key === column;
  const Arrow = !active ? ArrowUpDown : sort.dir === "asc" ? ArrowUp : ArrowDown;
  return (
    <th
      scope="col"
      aria-sort={active ? (sort.dir === "asc" ? "ascending" : "descending") : "none"}
      className={cn("px-3 py-1.5 font-medium", align === "right" && "text-right")}
    >
      <button
        type="button"
        onClick={() => onSort(column)}
        title={t.catalogue.sortLabel(label)}
        className={cn(
          "inline-flex items-center gap-1 rounded px-1 py-0.5 outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50",
          align === "right" && "-mr-1 flex-row-reverse",
          align === "left" && "-ml-1",
          active && "text-foreground",
        )}
      >
        {label}
        <Arrow className={cn("size-3", !active && "opacity-40")} aria-hidden />
      </button>
    </th>
  );
}

function RequestRow({
  request,
  joins,
  t,
  isolatedTag,
  phase,
}: {
  request: CustomerRequest;
  joins: Joins;
  t: Dictionary;
  isolatedTag: boolean;
  /** A live change brings it (fades in) or takes it (fades out, at its place). */
  phase: RowPhase;
}) {
  const key = formatKey("request", request.id);
  const changed = useLiveRow(key);
  const c = t.catalogue;
  const bug = joins.triage?.get(request.id);
  const themeLabel = request.theme_id === null ? undefined : joins.themes.get(request.theme_id);
  const rank = joins.ranks.get(request.id);
  const stories = joins.stories.get(request.id) ?? [];
  return (
    <tr className={cn("align-middle", changed, phaseClass(phase))}>
      <td className="px-3 py-2.5 whitespace-nowrap">
        <RequestKindBadge kind={request.kind} bug={bug} t={t} />
      </td>
      <td className="min-w-64 px-3 py-2.5">
        <p>
          <PanelLink
            to={{ kind: "request", id: request.id }}
            aria-label={t.objects.panel.openRequest(request.title)}
            className={TITLE_LINK}
          >
            {/* René's title carries his mark; the PO's own (ADR-063) the PO's. A change plays here as it lands. */}
            <AiText lang="fr" po={titleByPo(request)} live={{ target: key }}>
              {request.title}
            </AiText>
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
            isolatedTag && <IsolatedTag t={t} />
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
        <RequestBacklogLine request={request} t={t} />
      </td>
      <td className="px-3 py-2.5 text-xs whitespace-nowrap text-muted-foreground">
        {stories.length === 0 ? (
          "—"
        ) : (
          <span className="flex flex-wrap items-center gap-1.5">
            {c.stories(stories.length)}
            {stories.some((s) => s.waiting) && <SignalBadge signal="neutral">{t.dashboard.stories.review}</SignalBadge>}
          </span>
        )}
      </td>
      <td className="px-3 py-2.5 text-right whitespace-nowrap">
        {rank !== undefined ? (
          // The rank opens the request in the panel at « Pourquoi ce rang ? »: the page stays where it is (TU.9).
          <PanelLink
            to={{ kind: "request", id: request.id, focus: "why" }}
            title={c.rankTitle}
            aria-label={c.rankLabel(rank, request.title)}
            className="rounded underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
          >
            {c.rankPrefix} <Num className="font-medium">{rank}</Num>
          </PanelLink>
        ) : (
          <span className="text-muted-foreground" title={request.kind === "bug" ? c.bugNotRanked : c.notRanked}>
            —
          </span>
        )}
      </td>
    </tr>
  );
}
