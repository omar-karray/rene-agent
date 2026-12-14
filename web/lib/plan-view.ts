/**
 * Priorisation's body, as the PO picked it (design-2/priorisation-cards, the « Tableau / Cartes » switch): the table or
 * the cards, kept per browser like Flux's layout (`lib/layout-store.ts`), the table by default. Both read the same
 * plan, the same views and the same order: the switch swaps the body only. Pure (plan-view.test.ts).
 */

export const PLAN_LAYOUTS = ["table", "cards"] as const;
export type PlanLayout = (typeof PLAN_LAYOUTS)[number];
export const PLAN_VIEW_KEY = "po-copilot.plan-view.v1";
export const DEFAULT_PLAN_LAYOUT: PlanLayout = "table";

/** The stored layout read back: one of the two, else the default (a missing, old or broken value). */
export function parsePlanLayout(raw: string | null): PlanLayout {
  try {
    const value: unknown = raw === null ? null : JSON.parse(raw);
    return PLAN_LAYOUTS.find((layout) => layout === value) ?? DEFAULT_PLAN_LAYOUT;
  } catch {
    return DEFAULT_PLAN_LAYOUT;
  }
}

/** The switch's words show from this content width; under it, the glyphs alone (their tooltip and label say them). */
export const SWITCH_WORDS = 1000;
