"use client";

import type { Dispatch, ReactNode, SetStateAction } from "react";
import { CircleDashed, Flag, Inbox, Mail, type LucideIcon } from "lucide-react";
import { useT } from "@/components/locale";
import { ReneMark } from "@/components/kit/rene-mark";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import type { FeedCounts, FeedFilters } from "@/lib/flux";
import { FEED_VIEWS, toggled, type FeedView, type KindFilter } from "@/lib/flux-inbox";
import { CHANNELS } from "@/lib/product";
import { cn } from "@/lib/utils";
import { ChannelIcon } from "./channel-icon";
import { viewLabel } from "./inbox-filters";

/*
 * F2, the rail of views (design-2/flux/spec.md § 3, board 5b): the second layout the PO can switch to. A 176 px column
 * inside the feed pane: the views, then the channels and the types as one-click filters, each with its count. Where the
 * pane is too narrow for it (under 600 px) it folds into one « Vue » menu above the rows.
 */

const VIEW_ICONS: Record<FeedView, LucideIcon | "rene"> = {
  to_read: Mail,
  unanalysed: CircleDashed,
  analysed: "rene",
  flagged: Flag,
  all: Inbox,
};

const RAIL_KINDS: readonly KindFilter[] = ["feature_request", "bug", "mixed"];

type Props = { filters: FeedFilters; onFilters: Dispatch<SetStateAction<FeedFilters>>; counts: FeedCounts | undefined };

export function ViewRail({ filters, onFilters, counts }: Props) {
  const t = useT();
  const i = t.flux.inbox;
  return (
    <nav aria-label={i.views.label} className="flex flex-col gap-0.5 p-2 text-[13px]">
      {FEED_VIEWS.map((view) => {
        const Icon = VIEW_ICONS[view];
        return (
          <RailItem
            key={view}
            on={filters.view === view}
            label={i.views.names[view]}
            count={counts?.views[view]}
            icon={Icon === "rene" ? <ReneMark size={14} tone="current" className="text-ai" /> : <Icon aria-hidden className="size-3.5" />}
            onClick={() => onFilters((c) => ({ ...c, view }))}
          />
        );
      })}
      <RailHeading>{i.rail.channels}</RailHeading>
      {CHANNELS.map((channel) => (
        <RailItem
          key={channel}
          on={filters.channels.includes(channel)}
          toggle
          label={t.common.channels[channel]}
          count={counts?.facets.channel[channel]}
          icon={<ChannelIcon channel={channel} />}
          onClick={() => onFilters((c) => ({ ...c, channels: toggled(c.channels, channel) }))}
        />
      ))}
      <RailHeading>{i.rail.kinds}</RailHeading>
      {RAIL_KINDS.map((kind) => (
        <RailItem
          key={kind}
          on={filters.kinds.includes(kind)}
          toggle
          label={i.rail.kindNames[kind as keyof typeof i.rail.kindNames]}
          count={counts?.facets.kind[kind]}
          onClick={() => onFilters((c) => ({ ...c, kinds: toggled(c.kinds, kind) }))}
        />
      ))}
    </nav>
  );
}

function RailHeading({ children }: { children: ReactNode }) {
  return <h3 className="px-2 pt-4 pb-1 text-[11px] font-medium tracking-wide text-muted-foreground uppercase">{children}</h3>;
}

function RailItem({
  on,
  label,
  count,
  icon,
  toggle = false,
  onClick,
}: {
  on: boolean;
  label: string;
  count: number | undefined;
  icon?: ReactNode;
  /** A filter that adds to the others (a channel, a type) rather than a view that replaces one. */
  toggle?: boolean;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      aria-pressed={on}
      onClick={onClick}
      className={cn(
        "flex h-8 items-center gap-2 rounded-md px-2 text-left transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring/50",
        on ? "bg-muted font-medium text-foreground" : "text-foreground/85 hover:bg-muted/60 hover:text-foreground",
        toggle && on && "ring-1 ring-border ring-inset",
      )}
    >
      {icon && <span className="flex w-4 shrink-0 justify-center text-muted-foreground">{icon}</span>}
      <span className="min-w-0 flex-1 truncate">{label}</span>
      <span className="font-mono text-[11px] text-muted-foreground tabular-nums">{count ?? "·"}</span>
    </button>
  );
}

/** The rail folded into one menu, where the pane is too narrow for it. */
export function ViewPick({ filters, onFilters, counts }: Props) {
  const t = useT();
  return (
    <Select value={filters.view} onValueChange={(view) => onFilters((c) => ({ ...c, view: view as FeedView }))}>
      <SelectTrigger size="sm" aria-label={t.flux.inbox.views.label} className="self-start">
        <SelectValue />
      </SelectTrigger>
      <SelectContent>
        {FEED_VIEWS.map((view) => (
          <SelectItem key={view} value={view}>
            {viewLabel(view, counts, t)}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}
