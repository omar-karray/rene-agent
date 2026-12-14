/**
 * Priorisation's plan (rev 2 « Tableau »): what a browser keeps of it (which groups the PO folded) and what the view
 * bar counts. « Pas cet horizon », « Non classées » and the bugs « Sortis de la voie » start folded: most of the list
 * is what does not fit, and the plan is what does. Pure functions only (no React, no runtime import), so `node --test`
 * runs them as they are (plan-blocks.test.ts); the screen stores the state through `lib/layout-store.ts`.
 */

/**
 * A foldable group: a MoSCoW category, the requests not ranked, the bugs out of the lane; and in the cards view
 * « Pas cet horizon » as a column (`cards_wont`: open by default, as the boards show it, where the table's group starts
 * folded).
 */
export type PlanFoldId = "must" | "should" | "could" | "wont" | "unscored" | "bugs_out" | "cards_wont";

export const PLAN_FOLD_IDS: readonly PlanFoldId[] = ["must", "should", "could", "wont", "unscored", "bugs_out", "cards_wont"];

/** Versioned: v1 held the stacked blocks (features, bugs), meaningless now; a browser that had it starts over. */
export const PLAN_BLOCKS_KEY = "po-copilot.plan-folds.v2";

/** The folded groups, in `PLAN_FOLD_IDS` order, each at most once. */
export type PlanBlocksState = { folded: readonly PlanFoldId[] };

/** What the plan opens with: the groups that fit open, the rest folded. */
export const DEFAULT_PLAN_BLOCKS: PlanBlocksState = { folded: ["wont", "unscored", "bugs_out"] };

/** What the key holds, read: anything unreadable falls back to the default; an id this page does not have is dropped. */
export function parsePlanBlocks(raw: string | null): PlanBlocksState {
  if (!raw) return DEFAULT_PLAN_BLOCKS;
  try {
    const value: unknown = JSON.parse(raw);
    if (typeof value !== "object" || value === null || Array.isArray(value)) return DEFAULT_PLAN_BLOCKS;
    const { folded } = value as Record<string, unknown>;
    if (!Array.isArray(folded)) return DEFAULT_PLAN_BLOCKS;
    return { folded: PLAN_FOLD_IDS.filter((id) => folded.includes(id)) };
  } catch {
    return DEFAULT_PLAN_BLOCKS;
  }
}

export function isBlockFolded(state: PlanBlocksState, id: PlanFoldId): boolean {
  return state.folded.includes(id);
}

/** Folds `id`, or opens it when it is folded; the other groups do not move. */
export function togglePlanBlock(state: PlanBlocksState, id: PlanFoldId): PlanBlocksState {
  const folded = isBlockFolded(state, id);
  return { folded: PLAN_FOLD_IDS.filter((b) => (b === id ? !folded : isBlockFolded(state, b))) };
}

/** What the view bar counts: the features in the plan, the bugs in the lane and their S1, the requests not ranked. */
export type PlanBlockCounts = { features: number; bugs: number; s1: number; unscored: number };

export function planBlockCounts(plan: {
  features: readonly unknown[];
  bugs: readonly { now: boolean }[];
  unscored: readonly unknown[];
}): PlanBlockCounts {
  return {
    features: plan.features.length,
    bugs: plan.bugs.length,
    s1: plan.bugs.filter((b) => b.now).length,
    unscored: plan.unscored.length,
  };
}
