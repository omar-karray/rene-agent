// A proposal card's line (ADR-112, plan L2.7): what René proposes, in the PO's words and by key, from the API's diff
// (`ChangeDetail`), for every operation a card shows with no form of its own (a rename, a new request and a priority
// have theirs). The history's lines (`changeLine`) say what happened; these say what would happen.
import type { ChangeDetail, ChangeOperation, Named, NeedAside } from "./changes";

/** The words of the lines (`t.changes.proposal.lines`): each takes the keys and counts code gave. */
export type ProposalLineWords = {
  place: (need: string, from: string | null, to: string) => string;
  release: (need: string, from: string | null, choice: NeedAside | null) => string;
  merge: (absorbed: string, into: string, needs: number) => string;
  move: (request: string, from: string | null, to: string) => string;
  delete: (request: string, needs: number, choice: NeedAside | null) => string;
  exclude: (feedback: string) => string;
  include: (feedback: string) => string;
  create_theme: (theme: string, requests: number) => string;
  merge_theme: (absorbed: string, into: string, requests: number) => string;
  delete_theme: (theme: string) => string;
  edit_need: (need: string) => string;
  split_need: (need: string) => string;
  merge_needs: (feedback: string) => string;
  add_need: (feedback: string) => string;
  delete_need: (need: string) => string;
  bug_status: (request: string) => string;
  bug_severity: (request: string) => string;
  reclassify: (request: string) => string;
};

/** « REQ-12 « SSO SAML » »: an object by its key and its title as shown. */
export function named(value: Named | null | undefined): string | null {
  return value ? `${value.key} « ${value.title} »` : null;
}

/** The card's line for `operation`; null when the diff lacks what the line needs (the card then shows before → after). */
export function proposalLine(operation: ChangeOperation, detail: ChangeDetail, w: ProposalLineWords): string | null {
  const subject = named(detail.subject);
  const source = named(detail.source);
  const destination = named(detail.destination);
  const need = detail.need?.feedback_key ?? detail.feedback ?? null;
  const feedback = detail.feedback ?? detail.need?.feedback_key ?? null;
  switch (operation) {
    case "place":
      return need && destination ? w.place(need, source, destination) : null;
    case "release":
      return need ? w.release(need, source, detail.choice ?? null) : null;
    case "merge":
      return subject && destination ? w.merge(subject, destination, detail.needs ?? 0) : null;
    case "move":
      return subject && destination ? w.move(subject, source, destination) : null;
    case "delete":
      return subject ? w.delete(subject, detail.needs ?? 0, detail.choice ?? null) : null;
    case "exclude":
      return feedback ? w.exclude(feedback) : null;
    case "include":
      return feedback ? w.include(feedback) : null;
    case "create_theme":
      return subject ? w.create_theme(subject, detail.requests ?? 0) : null;
    case "merge_theme":
      return subject && destination ? w.merge_theme(subject, destination, detail.requests ?? 0) : null;
    case "delete_theme":
      return subject ? w.delete_theme(subject) : null;
    case "edit_need":
      return need ? w.edit_need(need) : null;
    case "split_need":
      return need ? w.split_need(need) : null;
    case "merge_needs":
      return feedback ? w.merge_needs(feedback) : null;
    case "add_need":
      return feedback ? w.add_need(feedback) : null;
    case "delete_need":
      return need ? w.delete_need(need) : null;
    case "bug_status":
      return subject ? w.bug_status(subject) : null;
    case "bug_severity":
      return subject ? w.bug_severity(subject) : null;
    case "reclassify":
      return subject ? w.reclassify(subject) : null;
    default:
      return null;
  }
}

/** The operations whose card also shows the value that changes (`before` → `after`): a need's sentence or kind, a
 * split's or a merge's new sentences, a bug's status, severity or kind. */
const VALUE_OPERATIONS: ReadonlySet<ChangeOperation> = new Set<ChangeOperation>([
  "edit_need",
  "split_need",
  "merge_needs",
  "add_need",
  "bug_status",
  "bug_severity",
  "reclassify",
]);

/** The value a card shows changing, or null: none for the other operations, nor when nothing differs. */
export function proposalValues(
  operation: ChangeOperation,
  detail: ChangeDetail,
): { before: string | null; after: string } | null {
  if (!VALUE_OPERATIONS.has(operation) || !detail.after || detail.after === detail.before) return null;
  return { before: detail.before && detail.before !== "None" ? detail.before : null, after: detail.after };
}
