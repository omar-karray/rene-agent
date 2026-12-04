"use client";

import { useState, type ReactNode, type Ref } from "react";
import { PanelLeftClose, PanelLeftOpen, PanelRightClose, PanelRightOpen, type LucideIcon } from "lucide-react";
import { useT } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";

/*
 * One pane of the Flux workspace: a slim header that stays put (title, a mono count, its controls, the fold
 * button), an optional toolbar under it, and a body that scrolls on its own. The header's hairline and soft shadow
 * show only once the body is scrolled, so a pane at rest reads as one quiet surface.
 * Folded (wide screens only), the pane is a 44 px rail: its icon, its title written vertically, its count, and an
 * optional note (« 2 tickets liés »); the body stays mounted, hidden, so its scroll position and loaded pages wait.
 * On a phone the page scrolls instead of the body, and the header sticks under the shell's top bar (--flux-top).
 */

type Props = {
  /** The body's id, for the fold buttons' aria-controls. */
  id: string;
  label: string;
  title: string;
  icon: LucideIcon;
  /** Which edge of the workspace the pane sits on: sets the fold icons' direction. */
  side: "left" | "right";
  /** null while loading: a placeholder of the same size holds the place. */
  count: number | null;
  /** The count in words, for screen readers and the tooltip. */
  countLabel: string | null;
  /** Beside the count, inline (a filter chip, a project id). */
  meta?: ReactNode;
  /** Buttons before the fold button. */
  actions?: ReactNode;
  /** Under the title row, inside the header (search, filters, column headings). */
  toolbar?: ReactNode;
  /** A short note for the rail, under the count. */
  railNote?: string | null;
  collapsible: boolean;
  collapsed: boolean;
  onToggle: () => void;
  /** The key that folds and unfolds the pane, shown in the tooltip. */
  shortcut: string;
  scrollerRef?: Ref<HTMLDivElement>;
  /** Extra classes on the scrolling body. */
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
  meta,
  actions,
  toolbar,
  railNote,
  collapsible,
  collapsed,
  onToggle,
  shortcut,
  scrollerRef,
  bodyClassName,
  children,
}: Props) {
  const w = useT().flux.workspace;
  const [scrolled, setScrolled] = useState(false);
  const folded = collapsible && collapsed;
  const FoldIcon = side === "left" ? PanelLeftClose : PanelRightClose;

  return (
    <section aria-label={label} className="flex h-full min-w-0 flex-col bg-background">
      {folded && (
        <Rail
          controls={id}
          title={title}
          icon={Icon}
          side={side}
          count={count}
          countLabel={countLabel}
          note={railNote ?? null}
          shortcut={shortcut}
          onExpand={onToggle}
        />
      )}
      <div className={cn("flex min-h-0 flex-1 flex-col", folded && "hidden")}>
        <header
          data-scrolled={scrolled}
          className={cn(
            "relative z-[2] flex flex-col border-b border-transparent bg-background transition-[border-color,box-shadow] duration-150",
            "data-[scrolled=true]:border-border data-[scrolled=true]:shadow-[0_8px_16px_-14px_rgb(0_0_0/0.35)]",
            // A phone scrolls the page: the header sticks under the shell's top bar, always with its hairline.
            "max-md:sticky max-md:top-(--flux-top) max-md:border-border",
          )}
        >
          <div className="flex h-11 shrink-0 items-center gap-2 pr-2 pl-4">
            <Icon aria-hidden className="size-4 shrink-0 text-muted-foreground" />
            <h2 className="text-sm font-medium whitespace-nowrap">{title}</h2>
            <Count count={count} label={countLabel} />
            {meta}
            <div className="ml-auto flex shrink-0 items-center gap-0.5">
              {actions}
              {collapsible && (
                <Tooltip>
                  <TooltipTrigger asChild>
                    <Button
                      variant="ghost"
                      size="icon-sm"
                      aria-label={w.collapse(title)}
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
                    {w.collapse(title)}
                    <Kbd>{shortcut}</Kbd>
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
          onScroll={(e) => setScrolled(e.currentTarget.scrollTop > 0)}
          className={cn("scroll-thin relative md:min-h-0 md:flex-1 md:overflow-y-auto", bodyClassName)}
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
  shortcut,
  onExpand,
}: {
  controls: string;
  title: string;
  icon: LucideIcon;
  side: "left" | "right";
  count: number | null;
  countLabel: string | null;
  note: string | null;
  shortcut: string;
  onExpand: () => void;
}) {
  const w = useT().flux.workspace;
  const OpenIcon = side === "left" ? PanelLeftOpen : PanelRightOpen;
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <button
          type="button"
          aria-label={[w.expand(title), countLabel, note].filter(Boolean).join(" · ")}
          aria-expanded={false}
          aria-controls={controls}
          aria-keyshortcuts={shortcut}
          onClick={onExpand}
          className={cn(
            "group flex h-full w-full flex-col items-center gap-3 py-2.5 text-muted-foreground transition-colors outline-none",
            "hover:bg-muted/60 hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring/50 focus-visible:ring-inset",
          )}
        >
          <span className="flex size-7 items-center justify-center rounded-md group-hover:bg-background">
            <OpenIcon aria-hidden className="size-4" />
          </span>
          <Icon aria-hidden className="size-4" />
          <span aria-hidden className="text-sm font-medium whitespace-nowrap text-foreground [writing-mode:vertical-rl]">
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
              className="rounded-full bg-foreground px-0.5 py-2 text-[11px] font-medium whitespace-nowrap text-background [writing-mode:vertical-rl]"
            >
              {note}
            </span>
          )}
        </button>
      </TooltipTrigger>
      <TooltipContent side={side === "left" ? "right" : "left"}>
        {w.expand(title)}
        <Kbd>{shortcut}</Kbd>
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
