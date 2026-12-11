import type { ComponentProps } from "react";

import { cn } from "@/lib/utils";

/**
 * A chip that informs: a status (« en attente »), a note, a count, a badge. It never takes the inverted look: that is the
 * main action's alone (the owner's pick, 2026-12-11). A hairline, no fill, muted text: 4.7:1 on the light window, 7.4:1
 * on the dark one (WCAG AA for its 12 px). `INFO_CHIP` is the look alone, for an element that must stay a different tag
 * or lay its text out otherwise (a rail's vertical note).
 */
export const INFO_CHIP =
  "inline-flex shrink-0 items-center gap-1 rounded-full border border-border bg-transparent font-medium whitespace-nowrap text-muted-foreground";

/** The usual size: a 20 px pill, text-xs, as the UI kit's Badge; its line as tall as the inside of the border (18), so the text centres. */
export const INFO_CHIP_SIZE = "h-5 px-2 text-xs leading-[18px]";

export function InfoChip({ className, ...props }: ComponentProps<"span">) {
  return <span data-slot="info-chip" className={cn(INFO_CHIP, INFO_CHIP_SIZE, className)} {...props} />;
}
