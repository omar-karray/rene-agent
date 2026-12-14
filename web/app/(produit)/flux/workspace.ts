"use client";

import { defineTwoPaneWorkspace } from "@/components/workspace/two-panes";

/*
 * The Flux workspace (`components/workspace/two-panes.tsx`): the feed on the left (7/12 by default), the backlog on the
 * right. The split is kept per browser; the fold only for the visit (owner's pick, 2026-12-12: « Retours » opens on
 * every visit). v2 holds the split alone and starts from v1's, so nobody loses their divider.
 */

export type PaneId = "feed" | "backlog";

export const FLUX_WORKSPACE = defineTwoPaneWorkspace<PaneId>(
  "po-copilot.flux-layout.v2",
  ["feed", "backlog"],
  { min: 0.3, max: 0.75, initial: 7 / 12 },
  { persistFold: false, legacyKey: "po-copilot.flux-layout.v1" },
);

/** From here the Flux page fills the viewport and only its panes scroll (globals.css, « Flux workspace »). */
export const FRAMED_QUERY = "(min-width: 768px)";
