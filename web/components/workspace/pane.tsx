"use client";

import { useState, type ComponentType, type ReactNode, type Ref } from "react";
import {
  PanelBottomClose,
  PanelBottomOpen,
  PanelLeftClose,
  PanelLeftOpen,
  PanelRightClose,
  PanelRightOpen,
  PanelTopClose,
  PanelTopOpen,
  type LucideIcon,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";
import { INFO_CHIP } from "@/components/kit/info-chip";

/*
 * One pane of a workspace (Flux's feed and backlog, the console's question workbench): a slim header that stays put
 * (title, a mono count, its controls, the fold button), an optional toolbar under it, and a body that scrolls on its
 * own. The header's hairline and soft shadow show only once the body is scrolled, so a pane at rest reads as one
 * quiet surface.
 * Folded, the pane is a rail: on the left or right edge a 44 px column (its icon, its title written vertically, its
 * count, an optional note), at the top or bottom a 44 px strip (the same, in a row). The body stays mounted, hidden,
 * so its scroll position and loaded pages wait.
 * On a phone the page scrolls instead of the body, and the header sticks under the screen's top bar (--pane-top, set
 * by the screen). Its words come from the screen that uses it: the product's dictionaries, or English in the console.
 */

export type PaneSide = "left" | "right" | "top" | "bottom";

/** The pane's mark in its header and on its rail: a Lucide icon, or any small mark drawn the same way (a chat's colour). */
export type PaneIcon = ComponentType<{ className?: string; "aria-hidden"?: boolean }>;

export type PaneLabels = {
  collapse: (title: string) => string;
  expand: (title: string) => string;
};

const FOLD_ICONS: Record<PaneSide, { close: LucideIcon; open: LucideIcon }> = {
  left: { close: PanelLeftClose, open: PanelLeftOpen },
  right: { close: PanelRightClose, open: PanelRightOpen },
  top: { close: PanelTopClose, open: PanelTopOpen },
  bottom: { close: PanelBottomClose, open: PanelBottomOpen },
};
/** Where a rail's tooltip opens: away from the edge it sits on. */
const RAIL_TIP: Record<PaneSide, "left" | "right" | "top" | "bottom"> = {
  left: "right",
  right: "left",
  top: "bottom",
  bottom: "top",
};

type Props = {
  /** The body's id, for the fold buttons' aria-controls. */
  id: string;
  label: string;
  title: string;
  icon: PaneIcon;
  /** Which edge of the workspace the pane sits on: sets the fold icons' direction and the rail's shape. */
  side: PaneSide;
  /** null while loading: a placeholder of the same size holds the place. */
  count: number | null;
  /** The count in words, for screen readers and the tooltip. */
  countLabel: string | null;
  /** false: the count shows on the rail only (the pane says it in words elsewhere, e.g. a line under its header). */
  countInHeader?: boolean;
  /** Beside the count, inline (a filter chip, a project id). */
  meta?: ReactNode;
  /** Buttons before the fold button. */
  actions?: ReactNode;
  /** Under the title row, inside the header (search, filters, column headings). */
  toolbar?: ReactNode;
  /** A short note for the rail, after the count. */
  railNote?: string | null;
  collapsible: boolean;
  collapsed: boolean;
  onToggle: () => void;
  labels: PaneLabels;
  /** The key that folds and unfolds the pane, shown in the tooltip. */
  shortcut?: string;
  scrollerRef?: Ref<HTMLDivElement>;
  /** false: the body does not scroll, its child does (a chat thread); it fills the pane as a column. */
  scrolls?: boolean;
  /** Extra classes on the body. */
  bodyClassName?: string;
  children: ReactNode;
};

export function Pane({
  id,
  label,
  title,
  icon: Icon,
  side,
  count,
  countLabel,
  countInHeader = true,
  meta,
  actions,
  toolbar,
  railNote,
  collapsible,
  collapsed,
  onToggle,
  labels,
  shortcut,
  scrollerRef,
  scrolls = true,
  bodyClassName,
  children,
}: Props) {
  const [scrolled, setScrolled] = useState(false);
  const folded = collapsible && collapsed;
  const FoldIcon = FOLD_ICONS[side].close;

  return (
    <section data-pane aria-label={label} className="flex h-full min-w-0 flex-col bg-background">
      {folded && (
        <Rail
          controls={id}
          title={title}
          icon={Icon}
          side={side}
          count={count}
          countLabel={countLabel}
          note={railNote ?? null}
          labels={labels}
          shortcut={shortcut}
          onExpand={onToggle}
        />
      )}
      <div className={cn("flex min-h-0 flex-1 flex-col", folded && "hidden")}>
        <header
          data-pane-header
          data-scrolled={scrolled}
          className={cn(
            "relative z-[2] flex flex-col border-b border-transparent bg-background transition-[border-color,box-shadow] duration-150",
            "data-[scrolled=true]:border-border data-[scrolled=true]:shadow-[0_8px_16px_-14px_rgb(0_0_0/0.35)]",
            // A phone scrolls the page: the header sticks under the screen's top bar, always with its hairline.
            "max-md:sticky max-md:top-(--pane-top) max-md:border-border",
            !scrolls && "border-border",
          )}
        >
          <div className="flex h-11 shrink-0 items-center gap-2 pr-2 pl-4">
            <Icon aria-hidden className="size-4 shrink-0 text-muted-foreground" />
            <h2 className="text-sm font-medium whitespace-nowrap">{title}</h2>
            {countInHeader && <Count count={count} label={countLabel} />}
            {meta}
            <div className="ml-auto flex shrink-0 items-center gap-0.5">
              {actions}
              {collapsible && (
                <Tooltip>
                  <TooltipTrigger asChild>
                    <Button
                      variant="ghost"
                      size="icon-sm"
                      aria-label={labels.collapse(title)}
                      aria-expanded
                      aria-controls={id}
                      aria-keyshortcuts={shortcut}
                      onClick={onToggle}
                      className="text-muted-foreground hover:text-foreground"
                    >
                      <FoldIcon aria-hidden />
                    </Button>
                  </TooltipTrigger>
                  <TooltipContent side="bottom">
                    {labels.collapse(title)}
                    {shortcut && <Kbd>{shortcut}</Kbd>}
                  </TooltipContent>
                </Tooltip>
              )}
            </div>
          </div>
          {toolbar}
        </header>
        <div
          id={id}
          ref={scrollerRef}
          onScroll={scrolls ? (e) => setScrolled(e.currentTarget.scrollTop > 0) : undefined}
          className={cn(
            scrolls
              ? "scroll-thin relative md:min-h-0 md:flex-1 md:overflow-y-auto"
              : "relative flex min-h-0 flex-1 flex-col overflow-hidden",
            bodyClassName,
          )}
        >
          {children}
        </div>
      </div>
    </section>
  );
}

function Count({ count, label }: { count: number | null; label: string | null }) {
  if (count === null) return <Skeleton aria-hidden className="h-3 w-7" />;
  return (
    <span className="inline-block min-w-7 font-mono text-xs text-muted-foreground tabular-nums" title={label ?? undefined}>
      <span aria-hidden>{count}</span>
      {label && (
        <span className="sr-only" aria-live="polite">
          {label}
        </span>
      )}
    </span>
  );
}

function Rail({
  controls,
  title,
  icon: Icon,
  side,
  count,
  countLabel,
  note,
  labels,
  shortcut,
  onExpand,
}: {
  controls: string;
  title: string;
  icon: PaneIcon;
  side: PaneSide;
  count: number | null;
  countLabel: string | null;
  note: string | null;
  labels: PaneLabels;
  shortcut: string | undefined;
  onExpand: () => void;
}) {
  const OpenIcon = FOLD_ICONS[side].open;
  const across = side === "top" || side === "bottom"; // a strip: the rail's parts in a row
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <button
          type="button"
          aria-label={[labels.expand(title), countLabel, note].filter(Boolean).join(" · ")}
          aria-expanded={false}
          aria-controls={controls}
          aria-keyshortcuts={shortcut}
          onClick={onExpand}
          className={cn(
            "group flex h-full w-full items-center text-muted-foreground transition-colors outline-none",
            across ? "gap-2 pr-4 pl-2" : "flex-col gap-3 py-2.5",
            "hover:bg-muted/60 hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring/50 focus-visible:ring-inset",
          )}
        >
          <span className={cn("flex size-7 items-center justify-center rounded-md group-hover:bg-background", across && "shrink-0")}>
            <OpenIcon aria-hidden className="size-4" />
          </span>
          <Icon aria-hidden className={cn("size-4", across && "shrink-0")} />
          <span
            aria-hidden
            className={cn("text-sm font-medium whitespace-nowrap text-foreground", !across && "[writing-mode:vertical-rl]")}
          >
            {title}
          </span>
          {count !== null && (
            <span aria-hidden className="font-mono text-xs tabular-nums">
              {count}
            </span>
          )}
          {note && (
            <span
              aria-hidden
              className={cn(
                INFO_CHIP,
                "text-[11px]",
                across ? "truncate px-2 py-0.5" : "px-0.5 py-2 [writing-mode:vertical-rl]",
              )}
            >
              {note}
            </span>
          )}
        </button>
      </TooltipTrigger>
      <TooltipContent side={RAIL_TIP[side]}>
        {labels.expand(title)}
        {shortcut && <Kbd>{shortcut}</Kbd>}
      </TooltipContent>
    </Tooltip>
  );
}

/** A key, in the tooltip's inverted colours. */
function Kbd({ children }: { children: ReactNode }) {
  return (
    <kbd
      data-slot="kbd"
      className="ml-1 inline-flex h-4 min-w-4 items-center justify-center rounded bg-background/20 px-1 font-mono text-[10px]"
    >
      {children}
    </kbd>
  );
}
