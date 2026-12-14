/**
 * The plan as rows, before any layout (rev 2, Priorisation « Tableau »; the cards view to come reads the same): the
 * features in the plan's order, or, under a what-if, in its after order with each move as a chip (« 4 → 2 »); then
 * the groups the rows fall in (Must, Should, Could, « Pas cet horizon »), each with its budget, and where the
 * next-sprint line is drawn. Pure functions over the API's answers: never a score, a rank or a capacity computed
 * here, only the API's positions put in order. Runtime imports carry their extension, so `node --test` runs this file
 * as it is (plan-rows.test.ts).
 */
import { moveKind, type BudgetView, type FeatureItem, type MoveKind, type MoveView } from "./plan.ts";
import type { Moscow } from "./product";

/** A what-if's move on one row: from its place now to its place after (null: it leaves the plan). */
export type MoveChip = { from: number; to: number | null; kind: MoveKind };

export type PlanRow = {
  item: FeatureItem;
  /** The place shown: the what-if's after place, else the plan's. null: the what-if takes it out of the plan. */
  position: number | null;
  /** The group it shows in: the what-if's after category, else the plan's; « Pas cet horizon » once out. */
  category: Moscow;
  move: MoveChip | null;
};

/** The chip of a move; none for a request entering the plan (it has no row now: the bar says it in words). */
export function moveChip(move: MoveView): MoveChip | null {
  if (move.before_position === null) return null;
  return { from: move.before_position, to: move.after_position, kind: moveKind(move) };
}

/**
 * The rows in the order to show: the plan's, or under a what-if (`moves`, by request id) the after order, the moved
 * rows at their new place with their chip and the rows leaving the plan last, in their former order. A feature the
 * what-if leaves alone keeps its place: the API lists every feature whose place or category changes.
 */
export function planRows(features: readonly FeatureItem[], moves: ReadonlyMap<number, MoveView>): PlanRow[] {
  const rows = features.map((item): PlanRow => {
    const move = moves.get(item.request_id);
    if (!move) return { item, position: item.position, category: item.moscow.category, move: null };
    return {
      item,
      position: move.after_position,
      category: move.after_position === null ? "wont" : (move.after_category ?? item.moscow.category),
      move: moveChip(move),
    };
  });
  const placed = (row: PlanRow) => (row.position === null ? 1 : 0);
  return rows.sort(
    (a, b) => placed(a) - placed(b) || (a.position ?? a.item.position) - (b.position ?? b.item.position),
  );
}

/** Only the rows judged before the latest feedback (« 13 à revoir », a click on the run status). */
export function staleRows(rows: readonly PlanRow[]): PlanRow[] {
  return rows.filter((row) => !row.item.judged_on_current_needs);
}

export type PlanGroup = {
  category: Moscow;
  rows: PlanRow[];
  /** The category's budget against the horizon (« 55 points sur 58 »); none for « Pas cet horizon ». */
  budget: BudgetView | null;
  /** The next-sprint line is drawn after this row of the group (its index); null: not in this group. */
  cutAfter: number | null;
};

/**
 * The rows cut into consecutive runs of one category (the API's order, never sorted: a pinned Could may open the
 * plan before the Must), and the next-sprint line after the `cutLine`-th row, unless every row is above it.
 */
export function planGroups(rows: readonly PlanRow[], cutLine: number, budgets: readonly BudgetView[]): PlanGroup[] {
  const byCategory = new Map(budgets.map((b) => [b.category, b]));
  const groups: PlanGroup[] = [];
  rows.forEach((row, index) => {
    let group = groups[groups.length - 1];
    if (!group || group.category !== row.category) {
      group = { category: row.category, rows: [], budget: byCategory.get(row.category) ?? null, cutAfter: null };
      if (row.category === "wont") group.budget = null;
      groups.push(group);
    }
    if (cutLine > 0 && index === cutLine - 1 && index < rows.length - 1) group.cutAfter = group.rows.length;
    group.rows.push(row);
  });
  return groups;
}

/** A budget's bar: its points against its limit, as a share of the bar's width (drawing only). */
export function budgetShare(budget: Pick<BudgetView, "points" | "limit">): number {
  return budget.limit > 0 ? Math.min(1, Math.max(0, budget.points / budget.limit)) : 0;
}
