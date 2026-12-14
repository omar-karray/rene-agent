"use client";

import { useEffect, useRef } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ExternalLink, RefreshCw, SquareKanban } from "lucide-react";
import { AiLabel, AiText } from "../_components/ai";
import { useT } from "@/components/locale";
import { ObjectKey } from "@/components/object-key";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { flux, PlaneUnavailableError, type BacklogItem, type StateGroup } from "@/lib/flux";
import { formatKey } from "@/lib/keys";
import { cn } from "@/lib/utils";
import { ErrorNote } from "../_components/error-note";
import { PanelLink } from "../_components/feedback-sheet";
import { Num } from "../_components/text";
import type { ScrollRequest } from "./flux-screen";
import { Pane } from "@/components/workspace/pane";
import { InfoChip } from "@/components/kit/info-chip";

const BACKLOG_KEY = ["backlog"] as const;

/** Plane's state groups as neutral marks; only « livré » carries the ok colour (status.tsx's rule). */
const STATE_DOT: Record<StateGroup, string> = {
  backlog: "border border-foreground/40 bg-transparent",
  unstarted: "bg-foreground/25",
  started: "bg-foreground/55",
  completed: "bg-ok-dot",
  cancelled: "bg-foreground/12",
};

type Props = {
  id: string;
  activeId: string | null;
  highlighted: ReadonlySet<string>;
  scroll: ScrollRequest | null;
  onSelect: (item: BacklogItem) => void;
  collapsible: boolean;
  collapsed: boolean;
  onToggle: () => void;
};

/** The right pane: the Plane backlog, read-only, most backed first. */
export function BacklogColumn({ id, activeId, highlighted, scroll, onSelect, collapsible, collapsed, onToggle }: Props) {
  const t = useT();
  const b = t.flux.backlog;
  const w = t.flux.workspace;
  const client = useQueryClient();
  const rows = useRef(new Map<string, HTMLLIElement>());
  // Plane down is an answer, not a failure to retry: the calm message shows at once.
  const backlog = useQuery({ queryKey: BACKLOG_KEY, queryFn: () => flux.backlog(), retry: false });
  const refresh = useMutation({
    mutationFn: () => flux.backlog(true),
    onSuccess: (fresh) => {
      client.setQueryData(BACKLOG_KEY, fresh);
      void client.invalidateQueries({ queryKey: ["feed"] }); // a new comment or push changes the feed's links
    },
    onError: () => void client.invalidateQueries({ queryKey: BACKLOG_KEY }),
  });

  // A folded pane is hidden: the request waits until it unfolds.
  useEffect(() => {
    if (scroll && !(collapsible && collapsed)) {
      rows.current.get(scroll.id)?.scrollIntoView({ block: "nearest", behavior: "smooth" });
    }
  }, [scroll, collapsible, collapsed]);

  const items = backlog.data?.items ?? [];
  const linked = highlighted.size > 0 ? w.linked(highlighted.size) : null;
  return (
    <Pane
      id={id}
      label={b.label}
      title={t.flux.tabs.backlog}
      icon={SquareKanban}
      side="right"
      count={backlog.isPending ? null : items.length}
      countLabel={backlog.data ? b.items(items.length) : null}
      meta={
        <>
          {backlog.data && <Num className="text-xs text-muted-foreground/70">{backlog.data.project}</Num>}
          {linked && (
            <InfoChip className="text-[11px]">{linked}</InfoChip>
          )}
        </>
      }
      actions={
        <Button
          variant="ghost"
          size="icon-sm"
          aria-label={b.refresh}
          title={b.refresh}
          disabled={refresh.isPending}
          onClick={() => refresh.mutate()}
          className="text-muted-foreground hover:text-foreground"
        >
          <RefreshCw aria-hidden className={cn(refresh.isPending && "animate-spin")} />
        </Button>
      }
      toolbar={
        items.length > 0 && (
          // Column headings, aligned on the rows below (same insets and widths).
          <div
            aria-hidden
            className="flex h-7 items-center gap-2 border-t pr-3 pl-4 text-[11px] font-medium tracking-wide text-muted-foreground uppercase"
          >
            <span className="flex min-w-0 flex-1 items-center gap-3">
              <span className="w-2 shrink-0" />
              <span className="w-16 shrink-0">{w.columns.ticket}</span>
              <span className="flex-1">{w.columns.title}</span>
              <span className="shrink-0 text-right whitespace-nowrap">{w.columns.feedback}</span>
            </span>
            <span className="w-[22px] shrink-0" />
          </div>
        )
      }
      railNote={linked}
      collapsible={collapsible}
      collapsed={collapsed}
      onToggle={onToggle}
      labels={t.common.panes}
      shortcut="]"
    >
      {backlog.isPending ? (
        <BacklogSkeleton />
      ) : backlog.isError ? (
        <Unavailable error={backlog.error} onRetry={() => refresh.mutate()} retrying={refresh.isPending} />
      ) : items.length === 0 ? (
        <p className="m-4 rounded-xl border border-dashed p-5 text-sm text-muted-foreground">{b.empty}</p>
      ) : (
        <ul className="divide-y pb-24">
          {items.map((item) => (
            <BacklogRow
              key={item.id}
              item={item}
              active={item.id === activeId}
              highlighted={highlighted.has(item.id)}
              onSelect={() => onSelect(item)}
              rowRef={(el) => {
                if (el) rows.current.set(item.id, el);
                else rows.current.delete(item.id);
              }}
            />
          ))}
        </ul>
      )}
    </Pane>
  );
}

function BacklogRow({
  item,
  active,
  highlighted,
  onSelect,
  rowRef,
}: {
  item: BacklogItem;
  active: boolean;
  highlighted: boolean;
  onSelect: () => void;
  rowRef: (el: HTMLLIElement | null) => void;
}) {
  const t = useT();
  const b = t.flux.backlog;
  const group = item.state.group;
  return (
    <li
      ref={rowRef}
      // Linked to the chosen feedback, or filtering the feed: a quiet tint and a neutral rule on the left.
      className={cn(
        "border-l-2 border-l-transparent transition-colors",
        highlighted && "border-l-foreground/70 bg-muted/50",
        active && "border-l-foreground bg-muted",
        !highlighted && !active && "hover:bg-muted/40",
      )}
    >
      <div className="flex min-h-10 items-center gap-2 pr-3">
        <button
          type="button"
          aria-pressed={active}
          title={b.select(item.ref)}
          onClick={onSelect}
          className="flex min-w-0 flex-1 items-center gap-3 self-stretch py-2.5 pl-3.5 text-left text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring/50 focus-visible:ring-inset"
        >
          <span
            className={cn("size-2 shrink-0 rounded-full", group ? STATE_DOT[group] : "bg-foreground/12")}
            title={group ? b.states[group] : item.state.name}
            aria-hidden
          />
          <span className="sr-only">{group ? b.states[group] : item.state.name}</span>
          <ObjectKey type="backlog" label={item.ref} className={cn("w-16 shrink-0 text-xs", active && "font-semibold")} />
          <span className="min-w-0 flex-1 truncate">{item.title}</span>
          {item.by_rene && item.story_id !== null && (
            <AiLabel title={b.byReneHint(item.story_id)} className="shrink-0">
              {b.byRene}
            </AiLabel>
          )}
          {highlighted && <span className="sr-only">{b.highlighted}</span>}
          <span className="w-8 shrink-0 text-right text-xs" title={b.feedbackCount(item.feedback_count)}>
            <Num className={item.feedback_count === 0 ? "text-muted-foreground/60" : undefined}>
              {item.feedback_count === 0 ? "—" : item.feedback_count}
            </Num>
            <span className="sr-only">{b.feedbackCount(item.feedback_count)}</span>
          </span>
        </button>
        <a
          href={item.url}
          target="_blank"
          rel="noreferrer"
          aria-label={b.open(item.ref)}
          title={b.open(item.ref)}
          className="rounded p-1 text-muted-foreground hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring/50 focus-visible:outline-none"
        >
          <ExternalLink aria-hidden className="size-3.5" />
        </a>
      </div>
      {active && (
        <div className="flex flex-col gap-1 pr-4 pb-3 pl-[6.875rem] text-xs">
          <span className="text-muted-foreground">{b.requests}</span>
          {item.requests.length === 0 ? (
            <span className="text-muted-foreground">{b.noRequests}</span>
          ) : (
            <ul className="flex flex-col gap-1">
              {item.requests.map((r) => (
                <li key={r.id} className="flex flex-wrap items-baseline gap-x-2">
                  <PanelLink
                    to={{ kind: "request", id: r.id }}
                    aria-label={t.objects.panel.openRequest(r.title)}
                    className="rounded underline-offset-4 outline-none hover:underline focus-visible:ring-2 focus-visible:ring-ring/50"
                  >
                    <ObjectKey type="request" id={r.id} />{" "}
                    <AiText lang="fr" live={{ target: formatKey("request", r.id) }}>
                      {r.title}
                    </AiText>
                  </PanelLink>
                  <span className="text-muted-foreground">
                    {[
                      r.matched ? (r.verdict ? `${b.matched} · ${b.verdicts[r.verdict]}` : b.matched) : null,
                      r.story_id !== null ? b.story(r.story_id) : null,
                    ]
                      .filter(Boolean)
                      .join(" · ")}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </li>
  );
}

function Unavailable({ error, onRetry, retrying }: { error: Error; onRetry: () => void; retrying: boolean }) {
  const t = useT();
  const b = t.flux.backlog;
  if (!(error instanceof PlaneUnavailableError)) {
    return (
      <div className="p-4">
        <ErrorNote error={error} />
      </div>
    );
  }
  return (
    <div className="m-4 flex flex-col items-start gap-3 rounded-xl border border-dashed p-5 text-sm text-muted-foreground" role="status">
      <p>{error.reason === "no_project" ? b.noProject : b.unavailable}</p>
      <Button variant="outline" size="sm" onClick={onRetry} disabled={retrying}>
        {b.retry}
      </Button>
    </div>
  );
}

function BacklogSkeleton() {
  return (
    <ul className="divide-y" aria-busy>
      {Array.from({ length: 12 }, (_, i) => (
        <li key={i} className="flex h-10 items-center gap-3 border-l-2 border-l-transparent pr-[3.25rem] pl-3.5">
          <Skeleton className="size-2 rounded-full" />
          <Skeleton className="h-3 w-12" />
          <Skeleton className="h-3 flex-1" />
          <Skeleton className="h-3 w-5" />
        </li>
      ))}
    </ul>
  );
}
