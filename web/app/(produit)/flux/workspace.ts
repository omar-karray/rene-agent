"use client";

import { defineTwoPaneWorkspace } from "@/components/workspace/two-panes";

/*
 * The Flux workspace (`components/workspace/two-panes.tsx`): the feed on the left (7/12 by default), the backlog on the
 * right, one layout per browser. The key and its shape are the first version's, so a stored layout still reads.
 */

export type PaneId = "feed" | "backlog";

export const FLUX_WORKSPACE = defineTwoPaneWorkspace<PaneId>("po-copilot.flux-layout.v1", ["feed", "backlog"], {
  min: 0.3,
  max: 0.75,
  initial: 7 / 12,
});

/** From here the Flux page fills the viewport and only its panes scroll (globals.css, « Flux workspace »). */
export const FRAMED_QUERY = "(min-width: 768px)";
