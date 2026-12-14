import type { ChangeDetail, ChangeOperation } from "@/lib/changes";
import type { Dictionary } from "@/lib/i18n/fr";
import { changeLine } from "../analysis-edit";

/** A change in one line for the « C'est fait » line: its own line, a rename's titles, or at least its name. */
export function changeText(operation: ChangeOperation, detail: ChangeDetail, t: Dictionary): string {
  const line = changeLine(operation, detail, t);
  if (line) return line;
  return operation === "rename" ? `${detail.before} → ${detail.after}` : t.changes.history.operations[operation];
}
