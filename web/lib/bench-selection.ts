/**
 * Relaunch any selection (TC.34 parts 1 and 2), as the workbench holds it: pure helpers of the selection bar, so
 * `node --test` runs lib/bench-selection.test.ts without React. A cell is a question in a chat (`q05:b`; round 9: chats
 * A to D); each chat shows one session, so a pane's cells are a selection of that session's questions, resolved and relaunched by the
 * API (`GET /console/bench/sessions/{id}/selection`, `POST …/relaunch`), the same code as `make eval-assistant
 * SESSION=<id>`. The bench only keeps the cells it was given or the PO ticked, and writes them back as the short syntax
 * (`q01 q05:b q07-q09`, `fail:a`) the PO may type, split per pane before it goes to each session.
 */

export type SelectionSlot = "a" | "b" | "c" | "d";
export const SELECTION_SLOTS: readonly SelectionSlot[] = ["a", "b", "c", "d"];
export type Preset = "not_answered" | "fail" | "partial" | "not_pass" | "not_asked" | "all";
export type CellRef = { question: string; slot: SelectionSlot };
export type Skip = CellRef & { why: string };
/** A preset of one session (the API's), and a preset over both panes (its cells per pane). */
export type SessionPreset = { name: Preset; label: string; questions: string[]; pending: number };
export type PresetView = { name: Preset; label: string; cells: CellRef[]; pending: number };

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

/** The selection without one pane's cells (that pane's relaunch went out; the other's stay ticked). */
export function withoutSlot(selected: ReadonlySet<string>, slot: SelectionSlot): Set<string> {
  return new Set([...selected].filter((key) => !key.endsWith(`:${slot}`)));
}

/** The selected cells in the set's order, chats in letter order (keys of questions no longer in the set dropped). */
export function orderedCells(selected: ReadonlySet<string>, questionIds: readonly string[]): CellRef[] {
  return questionIds.flatMap((question) =>
    SELECTION_SLOTS.filter((slot) => selected.has(`${question}:${slot}`)).map((slot) => ({ question, slot })),
  );
}

/** The selection written back in the bar's syntax: a question in every chat of `slots` once (« q05 »), else each cell. */
export function syntaxOf(cells: readonly CellRef[], slots: readonly SelectionSlot[] = SELECTION_SLOTS): string {
  const per = new Map<string, SelectionSlot[]>();
  for (const c of cells) per.set(c.question, [...(per.get(c.question) ?? []), c.slot]);
  return [...per.entries()]
    .map(([q, s]) => (s.length === slots.length && slots.length > 1 ? q : s.map((slot) => `${q}:${slot}`).join(" ")))
    .join(" ");
}

/** The questions of one pane's cells, in order: that session's `only`. */
export function onlyOf(cells: readonly CellRef[], slot: SelectionSlot): string {
  return cells
    .filter((c) => c.slot === slot)
    .map((c) => c.question)
    .join(" ");
}

/** The bar's typed syntax split per chat: a token with `:a` … `:d` goes to that chat, any other to every chat shown.
 * A chat with nothing is left out. */
export function splitSyntax(text: string, slots: readonly SelectionSlot[]): Partial<Record<SelectionSlot, string>> {
  const out: Partial<Record<SelectionSlot, string[]>> = {};
  for (const token of text.split(/[\s,]+/).filter(Boolean)) {
    const found = /^(.*):([a-d])$/.exec(token);
    const targets = found ? slots.filter((s) => s === found[2]) : slots;
    const word = found ? found[1] : token;
    for (const s of targets) out[s] = [...(out[s] ?? []), word];
  }
  return Object.fromEntries(Object.entries(out).map(([s, words]) => [s, words.join(" ")]));
}

/** Each pane's session presets met as one menu: per preset, its cells in each pane. */
export function mergePresets(per: Partial<Record<SelectionSlot, readonly SessionPreset[]>>): PresetView[] {
  const order = (SELECTION_SLOTS.map((slot) => per[slot]).find((p) => p !== undefined) ?? []).map((p) => ({ name: p.name, label: p.label }));
  return order.map(({ name, label }) => {
    const cells: CellRef[] = [];
    let pending = 0;
    for (const slot of SELECTION_SLOTS) {
      const found = per[slot]?.find((p) => p.name === name);
      if (!found) continue;
      cells.push(...found.questions.map((question) => ({ question, slot })));
      pending += found.pending;
    }
    return { name, label, cells, pending };
  });
}

/** How many cells in all and in each chat: the bar's words count them. */
export function counts(cells: readonly CellRef[]): { total: number; per: Record<SelectionSlot, number> } {
  const per = Object.fromEntries(SELECTION_SLOTS.map((slot) => [slot, cells.filter((c) => c.slot === slot).length]));
  return { total: cells.length, per: per as Record<SelectionSlot, number> };
}

/** A preset's count in one chat, or every chat (null). */
export function presetCount(preset: PresetView, slot: SelectionSlot | null): number {
  return slot === null ? preset.cells.length : preset.cells.filter((c) => c.slot === slot).length;
}

/** A preset's cells in one chat, or every chat (null). */
export function presetCells(preset: PresetView, slot: SelectionSlot | null): CellRef[] {
  return slot === null ? preset.cells : preset.cells.filter((c) => c.slot === slot);
}

/** « 2 skipped: q01:a running… », the relaunch's skipped cells in a line; null when none. */
export function skippedLine(skipped: readonly Skip[]): string | null {
  if (skipped.length === 0) return null;
  const shown = skipped.slice(0, 4).map((s) => `${cellKey(s)} ${s.why}`);
  const more = skipped.length > 4 ? `; and ${skipped.length - 4} more` : "";
  return `${skipped.length} skipped: ${shown.join("; ")}${more}`;
}
