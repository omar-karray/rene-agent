/**
 * Which columns the plan's table shows at which width (rev 2, Priorisation « Tableau »): the table never scrolls
 * sideways, so under a width it drops what the request panel shows anyway. Measured on the table itself, not the
 * window: the docked chat takes its share. Widths from the boards (design-2/priorisation, 7a): about 1 030 px at
 * 1440 with the chat docked (every column), 870 at 1280 (Rang RICE and Confiance leave), 614 at 1024 (N°, the
 * request, RICE, Effort and Depuis). Pure (plan-columns.test.ts).
 */

export const PLAN_COLUMNS = [
  "position",
  "key",
  "title",
  "riceRank",
  "rice",
  "reach",
  "impact",
  "confidence",
  "effort",
  "backlog",
  "stories",
  "movement",
] as const;
export type PlanColumn = (typeof PLAN_COLUMNS)[number];

/** Each column's width in px; the request's title takes what is left. */
export const COLUMN_WIDTH: Record<Exclude<PlanColumn, "title">, number> = {
  position: 48,
  key: 76,
  riceRank: 76,
  rice: 60,
  reach: 60,
  impact: 72,
  confidence: 72,
  effort: 72,
  backlog: 76,
  stories: 72,
  movement: 60,
};

/** From this width every column shows. */
export const WIDE = 980;
/** From this width only Rang RICE and Confiance leave; under it, the narrow set. */
export const MEDIUM = 760;

const MEDIUM_DROPS: readonly PlanColumn[] = ["riceRank", "confidence"];
const NARROW: readonly PlanColumn[] = ["position", "key", "title", "rice", "effort", "movement"];

/** The columns shown at `width` (the table's, in px), in their order; null (not measured yet): every column. */
export function planColumns(width: number | null): PlanColumn[] {
  if (width === null || width >= WIDE) return [...PLAN_COLUMNS];
  if (width >= MEDIUM) return PLAN_COLUMNS.filter((c) => !MEDIUM_DROPS.includes(c));
  return PLAN_COLUMNS.filter((c) => NARROW.includes(c));
}

/** The bugs view's columns: the same widths rule, Comptes and Dernier leave the narrow table. */
export const BUG_COLUMNS = ["position", "severity", "key", "title", "accounts", "last", "status", "sheet"] as const;
export type BugColumn = (typeof BUG_COLUMNS)[number];

/** From this width the bugs view shows Comptes and Dernier (its sheet words are long: it needs more room). */
export const BUGS_WIDE = 860;

export function bugColumns(width: number | null): BugColumn[] {
  if (width === null || width >= BUGS_WIDE) return [...BUG_COLUMNS];
  return BUG_COLUMNS.filter((c) => c !== "accounts" && c !== "last");
}

/** The bugs' fixed columns in px, the title taking the rest; tighter under `BUGS_WIDE`, where the title needs it. */
const BUG_WIDTH: Record<Exclude<BugColumn, "title">, number> = {
  position: 52,
  severity: 76,
  key: 76,
  accounts: 72,
  last: 72,
  status: 112,
  sheet: 232,
};
const BUG_WIDTH_NARROW: Record<Exclude<BugColumn, "title">, number> = {
  ...BUG_WIDTH,
  position: 44,
  severity: 72,
  key: 72,
  status: 96,
  sheet: 168,
};

export function bugColumnWidth(column: Exclude<BugColumn, "title">, width: number | null): number {
  return (width === null || width >= BUGS_WIDE ? BUG_WIDTH : BUG_WIDTH_NARROW)[column];
}

/** How the capacity head says what is committed: the whole sentence, « 96 / 96 engagés », or not at all. */
export type CommittedForm = "long" | "short" | null;

export function committedForm(width: number | null): CommittedForm {
  if (width === null || width >= 1000) return "long";
  return width >= MEDIUM ? "short" : null;
}
