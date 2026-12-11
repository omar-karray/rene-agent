"use client";

import type { ReactElement, ReactNode } from "react";
import { Tooltip as TooltipPrimitive } from "radix-ui";
import { cn } from "@/lib/utils";

/*
 * The console's one info popover (owner, 2026-12-11: « the popovers that show info: in dark mode they are dark, in light
 * mode light, like in René the app »; FigCraft library « Info tip »). What René's object cards are (`object-hover.tsx`):
 * a card on the theme's popover tokens (`bg-popover`, `text-popover-foreground`, a hairline border, a soft shadow), light
 * in light mode and dark in dark mode, never the inverted bubble. It opens on hover after a short rest and at once on
 * keyboard focus, closes on Escape, on blur and when the pointer leaves (Radix's tooltip: `role="tooltip"`, the trigger
 * `aria-describedby` it while open). It never takes the focus and holds no control: an action goes in a menu or a
 * modal.
 *
 * Content, any of: a short `title`, a `body` (wraps, never cut), a key/value list (`items`), a key as a `kbd`. Sizes:
 * `sm` (a hint, up to 18 rem, as wide as its words) or `md` (a card, 18 rem). Placement: `side` and `align`, flipped by
 * Radix near an edge (8 px from it). No arrow by default, as René's cards; `arrow` draws one in the card's colours.
 *
 * The trigger is the child, as is (`asChild`): it must take a ref and be focusable to be reached by keyboard. A disabled
 * button gets no pointer events: `wrap` puts it in a span that keeps the tip.
 */

export type InfoItem = { label: string; value: ReactNode; mono?: boolean };

export type InfoTipContent = {
  title?: ReactNode;
  body?: ReactNode;
  items?: readonly InfoItem[];
  /** A key that does the action, shown as a `kbd`. */
  keys?: string | null;
};

export type InfoTipProps = InfoTipContent & {
  side?: "top" | "bottom" | "left" | "right";
  align?: "start" | "center" | "end";
  /** How long the pointer rests before it opens, in ms (focus opens it at once). */
  delay?: number;
  size?: "sm" | "md";
  arrow?: boolean;
  /** Wraps the trigger in a span (a disabled control keeps its tip). */
  wrap?: boolean;
  className?: string;
  /** The words, for render tests and the end-to-end run (a closed tip draws nothing): on the trigger as `data-hint`. */
  hintText?: string;
  children: ReactElement;
};

/** The rest before a tip opens: the app's plain tips wait 200 ms, René's object cards 350. */
export const INFO_DELAY_MS = 300;

/** The card's surface: the theme's popover tokens (light in light mode, dark in dark mode). */
export const INFO_SURFACE = "rounded-lg border bg-popover text-popover-foreground shadow-md";

/** Something to show: a tip with none of title, body, items is no tip. */
export function hasInfo({ title, body, items }: InfoTipContent): boolean {
  return Boolean(title) || Boolean(body) || (items?.length ?? 0) > 0;
}

/** The card's inside: title, body, key/value list, key (exported for the render tests: a closed tip draws nothing). */
export function InfoTipBody({ title, body, items, keys }: InfoTipContent) {
  const kbd = keys ? (
    <kbd data-slot="kbd" className="ml-auto inline-flex h-4 min-w-4 shrink-0 items-center justify-center rounded border bg-muted px-1 font-mono text-[10px] font-normal text-muted-foreground">
      {keys}
    </kbd>
  ) : null;
  return (
    <>
      {title && (
        <p className="flex items-center gap-2 font-medium text-foreground">
          <span className="min-w-0">{title}</span>
          {kbd}
        </p>
      )}
      {body && (
        <p className={cn("flex items-start gap-2", title && "text-muted-foreground")}>
          <span className="min-w-0 break-words">{body}</span>
          {!title && kbd}
        </p>
      )}
      {items && items.length > 0 && (
        <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5">
          {items.map((item) => (
            <div key={item.label} className="contents">
              <dt className="text-muted-foreground">{item.label}</dt>
              <dd className={cn("min-w-0 break-words", item.mono && "font-mono text-[11px]")}>{item.value}</dd>
            </div>
          ))}
        </dl>
      )}
    </>
  );
}

export function InfoTip({
  title,
  body,
  items,
  keys = null,
  side = "bottom",
  align = "center",
  delay = INFO_DELAY_MS,
  size = "sm",
  arrow = false,
  wrap = false,
  className,
  hintText,
  children,
  ...trigger
}: InfoTipProps & Omit<TooltipPrimitive.TooltipTriggerProps, "children" | "asChild" | "title">) {
  if (!hasInfo({ title, body, items })) return children;
  return (
    <TooltipPrimitive.Root delayDuration={delay}>
      <TooltipPrimitive.Trigger asChild data-hint={hintText} {...trigger}>
        {wrap ? <span className={cn("inline-flex", className)}>{children}</span> : children}
      </TooltipPrimitive.Trigger>
      <TooltipPrimitive.Portal>
        <TooltipPrimitive.Content
          side={side}
          align={align}
          sideOffset={6}
          collisionPadding={8}
          data-slot="info-tip"
          className={cn(
            INFO_SURFACE,
            "z-[70] flex max-w-[min(18rem,calc(100vw-1rem))] flex-col gap-1 px-3 py-2 text-xs leading-snug",
            size === "md" ? "w-72" : "w-fit",
            "origin-(--radix-tooltip-content-transform-origin) data-[state=delayed-open]:animate-in data-[state=delayed-open]:fade-in-0 data-[state=instant-open]:animate-in data-[state=instant-open]:fade-in-0 data-closed:animate-out data-closed:fade-out-0 motion-reduce:animate-none",
          )}
        >
          <InfoTipBody title={title} body={body} items={items} keys={keys} />
          {arrow && (
            <TooltipPrimitive.Arrow asChild width={10} height={5}>
              <svg viewBox="0 0 10 5" aria-hidden className="fill-popover stroke-border [stroke-width:1px]">
                <path d="M0 0 L5 5 L10 0" />
              </svg>
            </TooltipPrimitive.Arrow>
          )}
        </TooltipPrimitive.Content>
      </TooltipPrimitive.Portal>
    </TooltipPrimitive.Root>
  );
}
