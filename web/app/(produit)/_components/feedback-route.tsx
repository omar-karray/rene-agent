"use client";

import { ExternalLink } from "lucide-react";
import { ObjectKey } from "@/components/object-key";
import { Skeleton } from "@/components/ui/skeleton";
import type { BacklogRef } from "@/lib/flux";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatNumber, type Locale } from "@/lib/i18n/locale";
import { useRequestDetail } from "@/lib/objects";
import type { NeedView, WorkItemLink } from "@/lib/product";
import { cn } from "@/lib/utils";
import { AiText, Computed } from "./ai";
import { BacklogKey } from "./backlog-key";
import { SeverityBadge } from "./bug-triage";
import { PanelLink } from "./feedback-sheet";
import { Num } from "./text";

/*
 * Where one need went (B « Preuves liées », spec § 3): under its card, two quiet lines put together by code. The place
 * first: the request's rank in the plan and its RICE (code's, « calculé »), a bug's severity and its place in the
 * « Bugs » lane, or why it is not ranked; then the backlog: the item the request was matched to, the stories pushed
 * from it, or « Pas encore dans le backlog ». A need with no request says why: the documentation answers it, or it waits
 * for the PO's decision. « Pourquoi ce rang ? » stays on the request's panel (its chip, one click).
 */

/** Flux's own links from a feedback to the backlog (comments and Intake tickets included), and how to show one. */
export type FluxBacklog = { refs: BacklogRef[]; onShow: (workItemId: string) => void };

/** Resolutions the documentation answers: the need asks for no request. */
const DOCUMENTED = new Set(["exists", "shipped"]);

const LINK = "rounded font-mono underline-offset-4 outline-none hover:underline focus-visible:ring-2 focus-visible:ring-ring/50";

/** A need's route lines: its request's place and backlog, or why it has no request. */
export function NeedRoute({
  need,
  backlog,
  locale,
  t,
}: {
  need: NeedView;
  backlog: FluxBacklog | undefined;
  locale: Locale;
  t: Dictionary;
}) {
  const ft = t.feedback;
  if (need.request_id !== null) return <RequestRoute id={need.request_id} backlog={backlog} locale={locale} t={t} />;
  if (DOCUMENTED.has(need.resolution ?? "")) {
    return (
      <>
        <p>{ft.route.documented}</p>
        {need.reason && (
          <p>
            <AiText lang="fr">{need.reason}</AiText>
          </p>
        )}
      </>
    );
  }
  return <p>{ft.route.unplaced}</p>;
}

/** A request's place (rank and RICE, a bug's severity, or why unranked), then where it is in the backlog. */
export function RequestRoute({
  id,
  backlog,
  locale,
  t,
}: {
  id: number;
  backlog: FluxBacklog | undefined;
  locale: Locale;
  t: Dictionary;
}) {
  const ft = t.feedback;
  const detail = useRequestDetail(id);
  if (detail.isPending) return <Skeleton className="h-3 w-40" />;
  if (!detail.data) return null; // a request gone (merged away): its chip says what became of it
  const { priority, backlog_match: match } = detail.data;
  const pushed = detail.data.stories.filter((s) => s.plane !== null);
  return (
    <>
      {priority.state === "ranked" ? (
        <p className="flex flex-wrap items-center gap-x-1.5">
          <span className="tabular-nums">
            {ft.rankValue(priority.item.position)} · {ft.rice} {formatNumber(priority.item.rice, locale, 1)}
          </span>
          <Computed />
        </p>
      ) : priority.state === "triaged" ? (
        <p className="flex flex-wrap items-center gap-x-1.5">
          <SeverityBadge bug={priority.triage} t={t} />
          {priority.lane ? ft.bugLane(priority.lane.position) : ft.bugApart}
        </p>
      ) : (
        <p>{t.objects.request.unranked[priority.reason]}</p>
      )}
      {match || pushed.length > 0 ? (
        <p className="flex flex-wrap items-baseline gap-x-1.5 gap-y-0.5">
          {match && (
            <>
              <BacklogItem item={match} backlog={backlog} t={t} />
              <span>{ft.via.request}</span>
            </>
          )}
          {pushed.map((s, i) => (
            <span key={s.story_id} className="inline-flex flex-wrap items-baseline gap-x-1.5">
              {(match || i > 0) && <span aria-hidden>·</span>}
              {s.plane && <BacklogItem item={s.plane} backlog={backlog} t={t} />}
              <PanelLink to={{ kind: "story", id: s.story_id }} className={LINK}>
                <ObjectKey type="story" id={s.story_id} />
              </PanelLink>
              <span>{ft.via.story}</span>
            </span>
          ))}
        </p>
      ) : (
        <p>{ft.route.notInBacklog}</p>
      )}
    </>
  );
}

/** A work item of the backlog: on Flux, a click shows it in the backlog column; elsewhere, its page in Plane. */
function BacklogItem({ item, backlog, t }: { item: WorkItemLink; backlog: FluxBacklog | undefined; t: Dictionary }) {
  if (!backlog) return <PlaneRef item={item} t={t} />;
  const label = item.ref ?? t.feedback.unknownRef;
  return (
    <button
      type="button"
      onClick={() => backlog.onShow(item.id)}
      aria-label={t.feedback.showInBacklog(label)}
      title={t.feedback.showInBacklog(label)}
      className={cn(LINK, "text-foreground")}
    >
      {label}
    </button>
  );
}

/** A work item's reference, linked to its page in Plane once known. */
export function PlaneRef({ item, t, className }: { item: WorkItemLink; t: Dictionary; className?: string }) {
  const label = item.ref ?? t.objects.chain.planeUnknown;
  // A known key: its card on hover, the same chip as everywhere else (backlog-key.tsx).
  if (item.ref) return <BacklogKey refText={item.ref} url={item.url} external className={cn("font-mono", className)} />;
  if (!item.url) return <Num className={className}>{label}</Num>;
  return (
    <a
      href={item.url}
      target="_blank"
      rel="noreferrer"
      aria-label={t.objects.chain.planeOpen(label)}
      className={cn(
        "inline-flex items-center gap-1 rounded font-mono tabular-nums underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50",
        className,
      )}
    >
      {label}
      <ExternalLink className="size-3" aria-hidden />
    </a>
  );
}

/**
 * On Flux, the feed's links that belong to the feedback itself, not to one of its needs: a comment under a work item,
 * an Intake ticket. Each shows its item in the backlog column. The links through a request or a story are its needs'.
 */
export function FeedbackBacklogRefs({ backlog, t }: { backlog: FluxBacklog | undefined; t: Dictionary }) {
  const own = backlog?.refs.filter((r) => r.via.some((v) => v === "comment" || v === "intake")) ?? [];
  if (!backlog || own.length === 0) return null;
  const ft = t.feedback;
  return (
    <div className="flex flex-col gap-1 text-xs text-muted-foreground">
      <p className="font-medium">{ft.alsoInBacklog}</p>
      <ul className="flex flex-col gap-1">
        {own.map((ref) => (
          <li key={ref.id} className="flex flex-wrap items-baseline gap-x-1.5">
            <button
              type="button"
              onClick={() => backlog.onShow(ref.id)}
              aria-label={ft.showInBacklog(ref.ref ?? ft.unknownRef)}
              title={ft.showInBacklog(ref.ref ?? ft.unknownRef)}
              className={cn(LINK, "text-foreground")}
            >
              {ref.ref ?? ft.unknownRef}
            </button>
            {ref.title && <span className="min-w-0 truncate text-foreground">{ref.title}</span>}
            <span>{ref.via.filter((v) => v === "comment" || v === "intake").map((v) => ft.via[v]).join(" · ")}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
