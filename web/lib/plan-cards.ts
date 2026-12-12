/**
 * Priorisation « Cartes », C1 « Horizon » (design-2/priorisation-cards/spec.md): the plan's features in three columns
 * along time, cut where code cuts. « Prochain sprint » holds the features code put above the line (`next_sprint`),
 * « Pas cet horizon » the ones the capacity rule placed in Won't (`moscow.category`), « Ensuite » the rest of the
 * horizon. Under a what-if the columns read code's preview instead (`MoveView.crossed`, `after_category`), and a card
 * that changed column leaves a ghost slot where it was.
 *
 * A drop on another column never sets a rank: it opens the what-if with one change (`dropChange`), the pin or the
 * MoSCoW ceiling the column means; code's preview then says what moves.
 *
 * Pure functions over the API's answers: never a score, a rank or a capacity computed here, only the API's positions
 * and fields read and put in columns. Runtime imports carry their extension, so `node --test` runs this file as it is
 * (plan-cards.test.ts).
 */
import { changeInputs, type BugItem, type Draft, type FeatureItem, type HorizonView, type MoveView } from "./plan.ts";
import type { PlanRow } from "./plan-rows.ts";
import type { Moscow, Severity } from "./product";

// ── The columns ──────────────────────────────────────────────────────────────────────────────────────

export const CARD_COLUMNS = ["next", "then", "wont"] as const;
export type CardColumn = (typeof CARD_COLUMNS)[number];

/**
 * The column a feature stands in: above code's line, « Prochain sprint » (a pinned Won't included: the pin keeps it
 * there); else in Won't, « Pas cet horizon »; else « Ensuite ». Under a what-if, the move code previewed for it: its
 * crossing of the line, and its category after (out of the plan: Won't).
 */
export function cardColumnOf(item: Pick<FeatureItem, "next_sprint" | "moscow">, move?: MoveView | null): CardColumn {
  const next = move?.crossed ? move.crossed === "into_next_sprint" : item.next_sprint;
  if (next) return "next";
  const category: Moscow = move ? (move.after_position === null ? "wont" : (move.after_category ?? item.moscow.category)) : item.moscow.category;
  return category === "wont" ? "wont" : "then";
}

/** One entry of a column: a card, or the ghost slot a card left when the what-if moved it to another column. */
export type CardEntry =
  | { kind: "card"; row: PlanRow; column: CardColumn }
  | { kind: "ghost"; requestId: number; key: string; position: number };

/**
 * The three columns, each in the order the rows come (`planRows`: the plan's, or the what-if's after order): never
 * sorted here. A card the what-if moved to another column leaves a ghost in its former column, after the cards whose
 * place is at or above its former place (« REQ-272 était ici · n° 3 »).
 */
export function cardColumns(
  rows: readonly PlanRow[],
  moves: ReadonlyMap<number, MoveView>,
): Record<CardColumn, CardEntry[]> {
  const columns: Record<CardColumn, CardEntry[]> = { next: [], then: [], wont: [] };
  const ghosts: { column: CardColumn; requestId: number; key: string; position: number }[] = [];
  for (const row of rows) {
    const move = moves.get(row.item.request_id) ?? null;
    const column = cardColumnOf(row.item, move);
    columns[column].push({ kind: "card", row, column });
    const before = cardColumnOf(row.item);
    if (move && before !== column) {
      ghosts.push({ column: before, requestId: row.item.request_id, key: row.item.key, position: row.item.position });
    }
  }
  for (const ghost of ghosts) {
    const list = columns[ghost.column];
    const at = list.findIndex((e) => e.kind === "card" && (e.row.position ?? Number.POSITIVE_INFINITY) > ghost.position);
    const entry: CardEntry = { kind: "ghost", requestId: ghost.requestId, key: ghost.key, position: ghost.position };
    if (at < 0) list.push(entry);
    else list.splice(at, 0, entry);
  }
  return columns;
}

/** How many cards a column holds (its ghosts are not cards). */
export function cardCount(entries: readonly CardEntry[]): number {
  return entries.filter((e) => e.kind === "card").length;
}

// ── The heads ────────────────────────────────────────────────────────────────────────────────────────

/**
 * What a column's head says, every number the API's as given: « Prochain sprint » its budget (code's line,
 * `horizon.next_sprint_points`), « Ensuite » which sprints it covers (2 to the horizon's last; none when the horizon is
 * one sprint), each column its count of cards.
 */
export type CardHeads = {
  next: { count: number; budget: number };
  then: { count: number; sprints: { from: number; to: number } | null };
  wont: { count: number };
};

export function cardHeads(columns: Record<CardColumn, readonly CardEntry[]>, horizon: Pick<HorizonView, "sprints" | "next_sprint_points">): CardHeads {
  return {
    next: { count: cardCount(columns.next), budget: horizon.next_sprint_points },
    then: { count: cardCount(columns.then), sprints: horizon.sprints >= 2 ? { from: 2, to: horizon.sprints } : null },
    wont: { count: cardCount(columns.wont) },
  };
}

// ── A drop ───────────────────────────────────────────────────────────────────────────────────────────

/** The MoSCoW ceiling the model proposed for a feature; it failed twice: Must, as the API reads it. */
export function modelCeiling(item: Pick<FeatureItem, "moscow">): Moscow {
  return item.moscow.model_proposed ?? "must";
}

/**
 * The one change a drop from `from` on `to` tries (spec § 5): on « Prochain sprint », the pin in; from it to
 * « Ensuite », the pin out; on « Pas cet horizon », the Won't ceiling; from it back to « Ensuite », the model's ceiling.
 * null: the same column (the rank is code's).
 */
export function dropChange(item: Pick<FeatureItem, "moscow">, from: CardColumn, to: CardColumn): Draft | null {
  if (from === to) return null;
  if (to === "next") return { sprint: "in" };
  if (to === "wont") return { moscow: "wont" };
  return from === "next" ? { sprint: "out" } : { moscow: modelCeiling(item) };
}

/** Why a column refuses a card: the simulation is full, or the drop would change nothing the plan shows. */
export type DropRefusal = "full" | "unchanged";

/**
 * Whether `to` takes a drop of `item` from `from`: the change it tries must differ from what the plan shows (a feature
 * left out by the capacity, its ceiling already the model's, gains nothing back in « Ensuite »), and the simulation
 * must have room for a new request (`full`, unless the request is already in it).
 */
export function dropVerdict(
  item: FeatureItem,
  from: CardColumn,
  to: CardColumn,
  simulation: { full: boolean; has: boolean },
): true | DropRefusal {
  const change = dropChange(item, from, to);
  if (change === null) return true; // its own column: the board's own refusal says the rank is code's
  if (changeInputs(new Map([[item.request_id, change]]), [item]).length === 0) return "unchanged";
  if (simulation.full && !simulation.has) return "full";
  return true;
}

// ── Sizes ────────────────────────────────────────────────────────────────────────────────────────────

/** Under this board width the columns keep a fixed width and scroll sideways (spec § 2: 1 024 px). */
export const CARDS_SCROLL = 820;
/** A column's fixed width while the board scrolls (px). */
export const SCROLL_COLUMN = 272;
/** From this column width a card is comfortable (its parts and foot); narrower, and in « Pas cet horizon », compact. */
export const COMFORTABLE = 250;

export type CardSize = "comfortable" | "compact";

export function cardSize(column: CardColumn, width: number | null): CardSize {
  if (column === "wont") return "compact";
  return width === null || width >= COMFORTABLE ? "comfortable" : "compact";
}

/**
 * A column's width at the board's width (null: not measured yet, the wide layout): three equal columns, or under
 * `CARDS_SCROLL` the fixed scrolling width.
 */
export function columnWidth(boardWidth: number | null, columns: number): number | null {
  if (boardWidth === null) return null;
  if (boardWidth < CARDS_SCROLL) return SCROLL_COLUMN;
  const GAP = 12;
  const PADDING = 24;
  return Math.floor((boardWidth - PADDING - GAP * (columns - 1)) / columns);
}

// ── The bugs in cards ────────────────────────────────────────────────────────────────────────────────

export const BUG_CARD_COLUMNS = ["S1", "S2", "S3"] as const satisfies readonly Severity[];

/** The lane's bugs by severity (the one that counts: the PO's when they set one), each column in code's order. */
export function bugCardColumns(bugs: readonly BugItem[]): Record<Severity, BugItem[]> {
  const columns: Record<Severity, BugItem[]> = { S1: [], S2: [], S3: [] };
  for (const bug of bugs) columns[bug.severity].push(bug);
  return columns;
}
