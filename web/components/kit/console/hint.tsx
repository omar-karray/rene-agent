"use client";

import { cloneElement, type ComponentProps, type ReactElement, type ReactNode } from "react";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";

/*
 * The console kit's hint on an action (the bench's `ActionHint`, ported to the kit; owner, 2026-12-11): the app's
 * tooltip (`components/ui/tooltip.tsx`, dark, épuré), never the browser's `title=`. It says what the action does, or why it cannot now when it is disabled
 * (`why`), and its key as a `kbd` slot when it has one, as the product's chat window does. The control keeps its own
 * accessible label (an icon button's aria-label); the hint adds the words a sighted PO reads on hover or focus.
 */

/** The hint's words and its key, as the tooltip draws them (exported for the render test: a closed tooltip draws nothing). */
export function HintBody({ hint, why = null, keys = null }: { hint: ReactNode; why?: ReactNode | null; keys?: string | null }) {
  return (
    <>
      <span>{why ?? hint}</span>
      {keys && (
        <kbd data-slot="kbd" className="ml-1 inline-flex h-4 min-w-4 items-center justify-center rounded bg-background/20 px-1 font-mono text-[10px]">
          {keys}
        </kbd>
      )}
    </>
  );
}

export function ActionHint({
  hint,
  why = null,
  keys = null,
  side = "bottom",
  wrap = false,
  className,
  children,
  ...trigger
}: Omit<ComponentProps<typeof TooltipTrigger>, "children" | "asChild"> & {
  /** What the action does. */
  hint: ReactNode;
  /** Why it is disabled now; shown instead of `hint`. */
  why?: ReactNode | null;
  /** Its key, shown as a `kbd`. */
  keys?: string | null;
  side?: "top" | "bottom" | "left" | "right";
  /** Wraps the control in a span: a disabled button gets no pointer events, the span keeps its hint. */
  wrap?: boolean;
  className?: string;
  children: ReactElement;
}) {
  if (!hint && !why) return cloneElement(children, trigger);
  const shown = why ?? hint;
  return (
    <Tooltip>
      {/* What an outer trigger (a menu's, a popover's, `asChild`) passes on reaches the control. The words also sit in
          `data-hint`, for the render tests and the end-to-end run: a closed tooltip draws nothing. */}
      <TooltipTrigger asChild data-hint={typeof shown === "string" ? shown : undefined} {...trigger}>{wrap ? <span className={cn("inline-flex", className)}>{children}</span> : children}</TooltipTrigger>
      <TooltipContent side={side} className="max-w-72">
        <HintBody hint={hint} why={why} keys={keys} />
      </TooltipContent>
    </Tooltip>
  );
}
