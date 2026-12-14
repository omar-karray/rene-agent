/**
 * A bug's row in the plan's bugs view (rev 2, Priorisation « Tableau »): where its sheet stands in the PO's words,
 * and which severity mark it carries. Pure, types only (bug-rows.test.ts); the words are the dictionaries'
 * (`bug-fr.ts` `sheet`), the colours `status.tsx`'s.
 */
import type { BugItem, BugSheetState } from "./plan";
import type { Severity } from "./product";

/**
 * A sheet's state, five moments (board 4): none yet (or set aside, the PO's « Rejeter »: nothing went out), waiting for the PO (drafted, or
 * validated and its send still to retry), in Plane with its key, fixed there, or back since the fix with its new
 * reports.
 */
export type SheetState =
  | { kind: "none" }
  | { kind: "waiting" }
  | { kind: "sent"; ref: string | null }
  | { kind: "fixed"; ref: string | null }
  | { kind: "back"; reports: number };

export function sheetState(sheet: BugSheetState | null | undefined): SheetState {
  if (!sheet || sheet.status === "set_aside") return { kind: "none" };
  if (sheet.status === "draft" || sheet.status === "approved") return { kind: "waiting" };
  const ref = sheet.plane_ref ?? null;
  if (sheet.life === "reopened") return { kind: "back", reports: sheet.new_reports ?? 0 };
  if (sheet.life === "fixed") return { kind: "fixed", ref };
  return { kind: "sent", ref };
}

/** « Rédiger la fiche » is offered on a bug with no sheet going (none yet, or the last one rejected, set aside since ADR-127). */
export function canDraftSheet(sheet: BugSheetState | null | undefined): boolean {
  return sheetState(sheet).kind === "none";
}

/**
 * The severity mark (the kit keeps one, `SeverityBadge`): the severity that counts, and when the PO set it, their
 * person glyph and code's level for the tooltip (« Gravité du code : S2 · La vôtre : S1 »).
 */
export type SeverityMark = { severity: Severity; byPo: boolean; code: Severity | null };

export function severityMark(bug: Pick<BugItem, "severity" | "code_severity" | "severity_po">): SeverityMark {
  const po = bug.severity_po ?? null;
  return { severity: po ?? bug.severity, byPo: po !== null, code: po !== null ? (bug.code_severity ?? null) : null };
}
