/**
 * Who wrote the words shown now (owner, 2026-12-12: whoever wrote the final words): a request's title, a theme's name,
 * a need's sentence. The API derives it from the change log (`title_by`, `statement_by`, api/app/changes/written_by.py):
 * « rene » for the assistant's proposal the PO applied as written, « po » for the PO's own words (typed, or the
 * proposal edited before applying), null for the analysis's own words. The PO's columns cannot say it alone: an
 * accepted proposal is stored there too. Pure, types only (written-by.test.ts); every screen that chooses between the
 * assistant's mark and the PO's asks here.
 */

export type WrittenBy = "rene" | "po";

/** An object with a title the PO can change: a request (and a theme's request link), a theme. */
export type Titled = { title_by?: WrittenBy | null };

/**
 * A need's sentence as the screens get it (the PO's correction first, as the API serves it), who wrote it, and, while
 * the PO's words stand, the assistant's last words for it (`statement_rene`, api/app/changes/written_by.py `rene_words`).
 */
export type Stated = { statement_by?: WrittenBy | null; statement_rene?: string | null };

/** The PO wrote the title shown: their mark (« Vous »), never the assistant's violet. Unknown: not the PO's. */
export function titleByPo(titled: Titled | null | undefined): boolean {
  return titled?.title_by === "po";
}

/** The PO wrote the need's sentence shown: their mark. Unknown: not the PO's. */
export function statementByPo(need: Stated | null | undefined): boolean {
  return need?.statement_by === "po";
}

/**
 * What the marked edit marks a need's sentence against (ADR-127 rule 5): the sentence itself when it is not the PO's
 * (every word the assistant's); the assistant's last words while the PO's stand; "" for a need the PO wrote whole (or
 * an API that does not say), every word theirs.
 */
export function statementBase(need: Stated & { statement: string }): string {
  if (need.statement_by !== "po") return need.statement;
  return need.statement_rene ?? "";
}
