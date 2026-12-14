import type { ComponentProps, ReactNode } from "react";

import { cn } from "@/lib/utils";

/**
 * A card the person reads and decides on, in a conversation or a list: one component, three looks (the owner's pick,
 * 2026-12-11). Every look puts its head (a title, a key, a status) on a band; a footer band is optional.
 *
 * - `raised`: a hairline, the raised surface (`--popover`) and a soft shadow: an object above the thread.
 * - `tinted`: a faint violet tint (`--ai-muted`): the agent's proposal.
 * - `outline`: a hairline on the window's own surface, no shadow.
 *
 * The body is a column (`gap-3`, `p-3`); the head and the footer are rows the caller fills. The head keeps its status on
 * the right of the first line: a title that wraps (`min-w-0`) wraps on the left of it.
 */
export type CardLook = "raised" | "tinted" | "outline";

export const CARD_LOOKS: readonly CardLook[] = ["raised", "tinted", "outline"];

/** Each look's classes: the frame, its head and footer bands (the same fill), the hairline between them and the body. */
export const CARD_LOOK: Record<CardLook, { frame: string; band: string; line: string }> = {
  raised: { frame: "border bg-popover text-popover-foreground shadow-sm", band: "bg-accent", line: "border-border" },
  tinted: { frame: "border border-ai/25 bg-ai-muted", band: "bg-ai/[0.06]", line: "border-ai/15" },
  outline: { frame: "border bg-background", band: "bg-muted/60", line: "border-border" },
};

const FRAME = "flex flex-col overflow-hidden rounded-lg text-sm";
// A card with nothing in its body (a decided card compacted to its head) shows its head alone, with no empty band.
const HEAD = "flex items-start justify-between gap-2 border-b px-3 py-2 [&:has(+:empty)]:border-b-0";
const BODY = "flex flex-col gap-3 p-3 empty:hidden";
const FOOT = "border-t px-3 py-1.5";

export function CardFrame({
  look = "outline",
  head,
  footer,
  children,
  className,
  bodyClassName,
  ...props
}: Omit<ComponentProps<"article">, "children"> & {
  look?: CardLook;
  /** The head band's content: the title and its key on the left, a status on the right. */
  head: ReactNode;
  /** The footer band's content; none: the card is head and body only. */
  footer?: ReactNode;
  children?: ReactNode;
  bodyClassName?: string;
}) {
  const l = CARD_LOOK[look];
  return (
    <article data-slot="card-frame" data-look={look} className={cn(FRAME, l.frame, className)} {...props}>
      <header data-slot="card-head" className={cn(HEAD, l.band, l.line)}>
        {head}
      </header>
      <div data-slot="card-body" className={cn(BODY, bodyClassName)}>
        {children}
      </div>
      {footer != null && footer !== false && (
        <footer data-slot="card-foot" className={cn(FOOT, l.band, l.line)}>
          {footer}
        </footer>
      )}
    </article>
  );
}
