/**
 * Relaunch any selection (TC.34 parts 1 and 2), as the workbench holds it: the shapes of
 * `GET /console/bench/sessions/{id}/selection` and `POST …/relaunch` (api/app/bench/selection.py, routes.py), and the
 * pure helpers of the selection bar. The API resolves every preset and every typed selection (one place, the bench's
 * and the command's); here the bench only keeps the cells it was given or the PO ticked, and writes them back as the
 * short syntax the API reads (`q01:a q05:b`). No network, no DOM: `node --test` runs lib/bench-selection.test.ts.
 */

export type SelectionSlot = "a" | "b";
export const SELECTION_SLOTS: readonly SelectionSlot[] = ["a", "b"];
export type Preset = "not_answered" | "fail" | "partial" | "not_pass" | "not_asked" | "all";
export type CellRef = { question: string; slot: SelectionSlot };
export type Skip = CellRef & { why: string };
export type Resolved = { cells: CellRef[]; skipped: Skip[] };
export type PresetView = { name: Preset; label: string; cells: CellRef[]; pending: number };
export type SelectionView = { presets: PresetView[]; layers: string[]; resolved: Resolved | null };
/** How the selection is asked: as a launch asks (alone, or the next turn of each chat's conversation), or each cell
 * after the questions it follows, in a new conversation; into this session or a new one; the writes opt-in. */
export type RelaunchOptions = { replay: boolean; newSession: boolean; writes: boolean };
export const DEFAULT_RELAUNCH: RelaunchOptions = { replay: false, newSession: false, writes: false };
export type Relaunched = { session: { id: number }; queued: number; cells: CellRef[]; followed: CellRef[]; skipped: Skip[] };

/** « q05:b »: a cell's key, as the syntax writes it. */
export const cellKey = (c: CellRef): string => `${c.question}:${c.slot}`;

/** The cells as a set of keys (what the checkboxes read). */
export function keysOf(cells: readonly CellRef[]): Set<string> {
  return new Set(cells.map(cellKey));
}

/** One cell ticked or unticked. */
export function toggled(selected: ReadonlySet<string>, cell: CellRef): Set<string> {
  const next = new Set(selected);
  if (!next.delete(cellKey(cell))) next.add(cellKey(cell));
  return next;
}

/** The selected cells in the set's order, René A before René B (keys of questions no longer in the set dropped). */
export function orderedCells(selected: ReadonlySet<string>, questionIds: readonly string[]): CellRef[] {
  return questionIds.flatMap((question) =>
    SELECTION_SLOTS.filter((slot) => selected.has(`${question}:${slot}`)).map((slot) => ({ question, slot })),
  );
}

/** The selection written back in the API's syntax: a question in both chats once (« q05 »), else each cell. */
export function syntaxOf(cells: readonly CellRef[]): string {
  const slots = new Map<string, SelectionSlot[]>();
  for (const c of cells) slots.set(c.question, [...(slots.get(c.question) ?? []), c.slot]);
  return [...slots.entries()].map(([q, s]) => (s.length === SELECTION_SLOTS.length ? q : `${q}:${s[0]}`)).join(" ");
}

/** « 5 turns: 2 in René A, 3 in René B »: the bar's words (the API's `selection.summary`). */
export function summary(cells: readonly CellRef[]): string {
  const said = SELECTION_SLOTS.map((s) => [s, cells.filter((c) => c.slot === s).length] as const)
    .filter(([, n]) => n > 0)
    .map(([s, n]) => `${n} in René ${s.toUpperCase()}`)
    .join(", ");
  return `${cells.length} turn${cells.length === 1 ? "" : "s"}${said ? `: ${said}` : ""}`;
}

/** A preset's count in one chat, or both (null). */
export function presetCount(preset: PresetView, slot: SelectionSlot | null): number {
  return slot === null ? preset.cells.length : preset.cells.filter((c) => c.slot === slot).length;
}

/** A preset's cells in one chat, or both (null). */
export function presetCells(preset: PresetView, slot: SelectionSlot | null): CellRef[] {
  return slot === null ? preset.cells : preset.cells.filter((c) => c.slot === slot);
}

/** « 2 skipped: q01:a running in René A… », the relaunch's skipped cells in a line; null when none. */
export function skippedLine(skipped: readonly Skip[]): string | null {
  if (skipped.length === 0) return null;
  const shown = skipped.slice(0, 4).map((s) => `${cellKey(s)} ${s.why}`);
  const more = skipped.length > 4 ? `; and ${skipped.length - 4} more` : "";
  return `${skipped.length} skipped: ${shown.join("; ")}${more}`;
}
