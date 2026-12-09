"use client";

import { defineTwoPaneWorkspace } from "@/components/workspace/two-panes";

/*
 * The Priorisation workspace (TU.12, `components/workspace/two-panes.tsx`, as Flux's): the plan's features on the left
 * (7/10 by default: the wide table), the bug lane on the right, one layout per browser.
 */

export type PlanPaneId = "plan" | "bugs";

export const PLAN_WORKSPACE = defineTwoPaneWorkspace<PlanPaneId>("po-copilot.plan-layout.v1", ["plan", "bugs"], {
  min: 0.45,
  max: 0.85,
  initial: 0.7,
});

/** The panes' bodies, for the tabs' and the divider's aria-controls. */
export const PLAN_PANE_ID = "plan-features";
export const BUGS_PANE_ID = "plan-bugs";

export const PLAN_SHORTCUTS: Readonly<Record<string, PlanPaneId>> = { "[": "plan", "]": "bugs" };
