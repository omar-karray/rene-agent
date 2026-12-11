"use client";

import type { ComponentProps, ReactElement, ReactNode } from "react";
import { InfoTip, InfoTipBody } from "./info-tip";

/*
 * The console kit's hint on an action (owner, 2026-12-11): the kit's info tip (`info-tip.tsx`: on the theme's popover
 * tokens, light in light mode and dark in dark mode, as René's cards), never the browser's `title=`. It says what the
 * action does, or why it cannot now when it is disabled (`why`), and its key as a `kbd` when it has one. The control
 * keeps its own accessible label (an icon button's aria-label); the hint adds the words a sighted PO reads on hover or
 * focus.
 */

/** The hint's words and its key, as the tip draws them (exported for the render test: a closed tip draws nothing). */
export function HintBody({ hint, why = null, keys = null }: { hint: ReactNode; why?: ReactNode | null; keys?: string | null }) {
  return <InfoTipBody body={why ?? hint} keys={keys} />;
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
}: Omit<ComponentProps<typeof InfoTip>, "children" | "body" | "title" | "items" | "keys" | "hintText"> & {
  /** What the action does. */
  hint: ReactNode;
  /** Why it is disabled now; shown instead of `hint`. */
  why?: ReactNode | null;
  /** Its key, shown as a `kbd`. */
  keys?: string | null;
  children: ReactElement;
}) {
  const shown = why ?? hint;
  return (
    <InfoTip body={shown} keys={keys} side={side} wrap={wrap} className={className} hintText={typeof shown === "string" ? shown : undefined} {...trigger}>
      {children}
    </InfoTip>
  );
}
