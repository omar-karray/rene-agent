"use client";

import { useRef, useSyncExternalStore } from "react";
import { ArrowRight, LayoutGrid, List as ListIcon, MessageSquareText } from "lucide-react";
import { ObjectKey } from "@/components/object-key";
import type { Dictionary } from "@/lib/i18n/fr";
import type { CustomerRequest } from "@/lib/product";
import { cn } from "@/lib/utils";
import { formatKey } from "@/lib/keys";
import { titleByPo } from "@/lib/written-by";
import type { RowPhase } from "@/lib/live-changes";
import { AiBlock, AiText } from "../_components/ai";
import { PanelLink } from "../_components/feedback-sheet";
import { PanelChip } from "../_components/object-chip";
import { RequestKindBadge } from "../_components/request-detail";
import { SignalBadge } from "../_components/status";
import { Num } from "../_components/text";
import { IsolatedTag } from "../_components/request-tags";
import { phaseClass, useLiveList, useLiveRow } from "../_components/live/live-text";
import { useFlipLanding } from "../_components/live/rene-work";
import { DraftRequestCard, RequestBacklogLine, RequestEvidenceWords, type RequestDraft } from "./request-live";
import type { Joins } from "./request-table";

/*
 * Requests as cards, the other view of the request table (request-table.tsx): Demandes and Analyse › Hors thème offer
 * both, the PO's choice kept per screen and per browser (`useRequestView`). A card is the theme cards' family made
 * smaller and request-shaped (a key, a kind, a rank; no problems, no trend: a request is not a theme). Code counts
 * and orders; René wrote each title and description (violet).
 */

export type RequestView = "cards" | "list";
const viewListeners = new Set<() => void>();

function subscribeView(onChange: () => void): () => void {
  viewListeners.add(onChange);
  window.addEventListener("storage", onChange);
  return () => {
    viewListeners.delete(onChange);
    window.removeEventListener("storage", onChange);
  };
}

function readView(key: string): RequestView {
  return window.localStorage.getItem(key) === "list" ? "list" : "cards";
}

/**
 * The PO's choice of cards or list for one screen (`key`, in `localStorage`), shared by every component that reads it
 * and kept across visits; cards until she picks.
 */
export function useRequestView(key: string): [RequestView, (view: RequestView) => void] {
  const view = useSyncExternalStore(
    subscribeView,
    () => readView(key),
    (): RequestView => "cards",
  );
  const choose = (next: RequestView) => {
    window.localStorage.setItem(key, next);
    viewListeners.forEach((listener) => listener());
  };
  return [view, choose];
}

/** Cards or list: a two-button switch, the current one filled. */
export function ViewSwitch({
  view,
  onView,
  t,
}: {
  view: RequestView;
  onView: (view: RequestView) => void;
  t: Dictionary;
}) {
  const v = t.analyse.outside.views;
  const options: { value: RequestView; label: string; Icon: typeof LayoutGrid }[] = [
    { value: "cards", label: v.cards, Icon: LayoutGrid },
    { value: "list", label: v.list, Icon: ListIcon },
  ];
  return (
    <div role="group" aria-label={v.label} className="inline-flex rounded-lg border bg-background p-0.5">
      {options.map(({ value, label, Icon }) => (
        <button
          key={value}
          type="button"
          aria-pressed={view === value}
          onClick={() => onView(value)}
          className={cn(
            "inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
            view === value ? "bg-muted font-medium text-foreground" : "text-muted-foreground hover:text-foreground",
          )}
        >
          <Icon className="size-3.5" aria-hidden />
          {label}
        </button>
      ))}
    </div>
  );
}

/** The requests as a grid of cards, in the order given. */
export function RequestCards({
  requests,
  joins,
  t,
  showTheme = true,
  label,
  drafts = NO_DRAFTS,
}: {
  requests: readonly CustomerRequest[];
  joins: Joins;
  t: Dictionary;
  /** Its theme's chip (or « signal isolé ») on each card; off where no request has one (Analyse › Hors thème). */
  showTheme?: boolean;
  /** The id of the heading that names the grid. */
  label?: string;
  /** The requests René writes now, first in the grid (`useRequestDrafts`); none where the grid is filtered. */
  drafts?: readonly RequestDraft[];
}) {
  // A live change's cards: a merged or removed request fades out at its place, a new one fades in.
  const cards = useLiveList(requests, requestKey);
  // A draft René saved slides from its place first in the grid to its sorted one, once the list holds it.
  const grid = useRef<HTMLUListElement>(null);
  const order = [...drafts.map((d) => d.key), ...cards.map((c) => c.key)].join(" ");
  useFlipLanding(grid, order, landingKeys(drafts));
  return (
    <ul ref={grid} aria-labelledby={label} className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
      {drafts.map((draft) => (
        <DraftRequestCard key={draft.key} draft={draft} t={t} />
      ))}
      {cards.map(({ key, item: request, phase }) => (
        <RequestCard key={key} request={request} joins={joins} t={t} showTheme={showTheme} phase={phase} />
      ))}
    </ul>
  );
}

/**
 * One request as a card, in the theme cards' family but request-shaped: its key, kind and rank on top; René's title
 * and description; its theme (a chip, or « signal isolé »); where it stands in the backlog and its stories; then
 * « Créé à partir de n retours, de m comptes → », which opens its evidence in the panel. The whole card opens the
 * request in the panel (the title's link stretches over it); the rank, the theme, the backlog key and the evidence
 * sit above that layer with their own action.
 */
const requestKey = (request: CustomerRequest) => formatKey("request", request.id);

const NO_DRAFTS: readonly RequestDraft[] = [];
const landingCache = new WeakMap<readonly RequestDraft[], readonly string[]>();

/** The keys of the drafts already saved (they slide once the list holds them), the same array for the same drafts. */
function landingKeys(drafts: readonly RequestDraft[]): readonly string[] {
  const held = landingCache.get(drafts);
  if (held) return held;
  const keys = drafts.filter((d) => d.id !== null).map((d) => d.key);
  landingCache.set(drafts, keys);
  return keys;
}

function RequestCard({
  request,
  joins,
  t,
  showTheme,
  phase,
}: {
  request: CustomerRequest;
  joins: Joins;
  t: Dictionary;
  showTheme: boolean;
  phase: RowPhase;
}) {
  const key = formatKey("request", request.id);
  const changed = useLiveRow(key);
  const c = t.catalogue;
  const rank = joins.ranks.get(request.id);
  const stories = joins.stories.get(request.id) ?? [];
  const titleId = `request-card-${request.id}`;
  return (
    <li
      aria-labelledby={titleId}
      data-live-key={key}
      className={cn(
        "relative flex flex-col gap-3 rounded-xl border bg-background p-4 transition-colors hover:border-foreground/20",
        changed,
        phaseClass(phase),
      )}
    >
      <div className="flex items-center gap-2 text-xs">
        <ObjectKey type="request" id={request.id} />
        <RequestKindBadge kind={request.kind} bug={joins.triage?.get(request.id)} t={t} />
        <span className="ml-auto">
          {rank !== undefined ? (
            <PanelLink
              to={{ kind: "request", id: request.id, focus: "why" }}
              title={c.rankTitle}
              aria-label={c.rankLabel(rank, request.title)}
              className="relative z-10 rounded text-muted-foreground underline-offset-4 outline-none hover:text-foreground hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
            >
              {c.rankPrefix} <Num className="font-medium text-foreground">{rank}</Num>
            </PanelLink>
          ) : (
            <span className="text-muted-foreground" title={request.kind === "bug" ? c.bugNotRanked : c.notRanked}>
              —
            </span>
          )}
        </span>
      </div>

      {/* Written by René (write_requests), French in both locales; the PO's own title (ADR-063) carries no mark. */}
      <AiBlock className="flex min-w-0 flex-col gap-1">
        <h3 id={titleId} className="leading-snug font-medium">
          <PanelLink
            to={{ kind: "request", id: request.id }}
            aria-label={t.objects.panel.openRequest(request.title)}
            className="rounded underline-offset-4 outline-none after:absolute after:inset-0 after:rounded-xl after:content-[''] hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
          >
            <AiText lang="fr" po={titleByPo(request)} live={{ target: key }}>
              {request.title}
            </AiText>
          </PanelLink>
        </h3>
        <p lang="fr" className="line-clamp-2 text-sm text-muted-foreground">
          {request.description}
        </p>
      </AiBlock>

      {showTheme &&
        (request.theme_id !== null ? (
          <div className="relative z-10 flex max-w-full min-w-0">
            <PanelChip
              type="theme"
              id={request.theme_id}
              fallback={joins.themes.get(request.theme_id) ?? null}
              className="max-w-full"
            />
          </div>
        ) : (
          <div>
            <IsolatedTag t={t} />
          </div>
        ))}

      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs">
        <RequestBacklogLine request={request} t={t} />
        {stories.length > 0 && (
          <span className="inline-flex items-center gap-1.5 text-muted-foreground">
            {c.stories(stories.length)}
            {stories.some((s) => s.waiting) && <SignalBadge signal="neutral">{t.dashboard.stories.review}</SignalBadge>}
          </span>
        )}
      </div>

      <PanelLink
        to={{ kind: "evidence", id: request.id }}
        aria-label={t.objects.evidence.linkLabel(request.evidence_count, request.title)}
        className={cn(
          "group/from relative z-10 mt-auto inline-flex w-fit items-center gap-1.5 rounded text-left text-sm",
          "text-muted-foreground underline-offset-4 outline-none hover:text-foreground hover:underline",
          "focus-visible:ring-3 focus-visible:ring-ring/50",
        )}
      >
        <MessageSquareText className="size-3.5 shrink-0" aria-hidden />
        <RequestEvidenceWords request={request} t={t} />
        <ArrowRight className="size-3.5 shrink-0 transition-transform group-hover/from:translate-x-0.5" aria-hidden />
      </PanelLink>
    </li>
  );
}
