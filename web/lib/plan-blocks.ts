/**
 * Priorisation's « Plan » tab, stacked (TU.12 follow-up): the features block, then the bugs block, each folding under
 * its header. What a browser keeps (which blocks are folded) and what each header counts. Pure functions only (no
 * React, no runtime import), so `node --test` runs them as they are (plan-blocks.test.ts); the screen stores the
 * state through `lib/layout-store.ts`.
 */

export type PlanBlockId = "features" | "bugs";

export const PLAN_BLOCKS: readonly PlanBlockId[] = ["features", "bugs"];

/** Versioned: a later shape gets a new key. The two-pane layout's old key (`po-copilot.plan-layout.v1`) is ignored. */
export const PLAN_BLOCKS_KEY = "po-copilot.plan-blocks.v1";

/** The folded blocks, in `PLAN_BLOCKS` order, each at most once. */
export type PlanBlocksState = { folded: readonly PlanBlockId[] };

/** Both blocks open. */
export const DEFAULT_PLAN_BLOCKS: PlanBlocksState = { folded: [] };

/** What the key holds, read: anything unreadable falls back to both open; an id this page does not have is dropped. */
export function parsePlanBlocks(raw: string | null): PlanBlocksState {
  if (!raw) return DEFAULT_PLAN_BLOCKS;
  try {
    const value: unknown = JSON.parse(raw);
    if (typeof value !== "object" || value === null || Array.isArray(value)) return DEFAULT_PLAN_BLOCKS;
    const { folded } = value as Record<string, unknown>;
    if (!Array.isArray(folded)) return DEFAULT_PLAN_BLOCKS;
    return { folded: PLAN_BLOCKS.filter((id) => folded.includes(id)) };
  } catch {
    return DEFAULT_PLAN_BLOCKS;
  }
}

export function isBlockFolded(state: PlanBlocksState, id: PlanBlockId): boolean {
  return state.folded.includes(id);
}

/** Folds `id`, or opens it when it is folded; the other block does not move. */
export function togglePlanBlock(state: PlanBlocksState, id: PlanBlockId): PlanBlocksState {
  const folded = isBlockFolded(state, id);
  return { folded: PLAN_BLOCKS.filter((b) => (b === id ? !folded : isBlockFolded(state, b))) };
}

/** What the headers count: the features in the plan, the bugs in triage and how many of them are S1 (« now »). */
export type PlanBlockCounts = { features: number; bugs: number; s1: number };

export function planBlockCounts(plan: {
  features: readonly unknown[];
  bugs: readonly { now: boolean }[];
}): PlanBlockCounts {
  return { features: plan.features.length, bugs: plan.bugs.length, s1: plan.bugs.filter((b) => b.now).length };
}
