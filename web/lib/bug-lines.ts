/**
 * René's bug lines (rev 2 layer 4b, lane B; conversation map §5.2), written by code from keys, codes and counts,
 * never from a title or customer text (rule 11). The words are one locale's (`lib/i18n/bug-fr.ts`, `bug-en.ts`,
 * the product dictionary's `chat.bug`); this file picks the variant (one or many, with or without a Plane reference)
 * and joins the keys. Both locales are walked line by line by `lib/bug-lines.test.ts`. Its imports name their files
 * whole (`.ts`): `node --test` reads it as it is.
 */

import type { BugStatus, Priority } from "./bugs.ts";
import type { Heard, HeardType } from "./heard.ts";
import type { Severity } from "./product.ts";

/** A count's two forms: one (« Un compte l'avait signalé ») or many (« 3 comptes l'avaient signalé »). */
type Counted<One, Many> = { one: One; many: Many };

/** The words of the bug lines and of the bug sheet card, one locale's. */
export type BugWords = {
  // ── The lines of §5.2 ────────────────────────────────────────────────────────────────────────────────────────
  /** A new blocking bug found by an analysis. */
  alarm: (feedback: string, request: string) => string;
  /** The triage status as the lines name it (« à corriger »). */
  statuses: Record<BugStatus, string>;
  statusCard: (request: string, status: string) => string;
  statusApplied: Record<BugStatus, (request: string) => string>;
  severityCard: (request: string, severity: Severity, code: Severity) => string;
  severityApplied: (request: string, severity: Severity) => string;
  reclassifyCard: (request: string) => string;
  reclassifyApplied: (request: string) => string;
  drafting: (request: string) => string;
  ready: (request: string) => string;
  /** Plane's priority as the lines name it (« urgente »). */
  priorities: Record<Priority, string>;
  sent: (request: string, planeRef: string | null, priority: string | null) => string;
  /** What will go, said before the PO's click (and when the PO asks René to send it). */
  askedToSend: (request: string, steps: string, priority: string) => string;
  steps: Counted<string, (k: number) => string>;
  fixed: (request: string, planeRef: string | null) => string;
  tell: Counted<(account: string) => string, (k: number, accounts: string) => string>;
  reopened: Counted<(request: string) => string, (request: string, k: number) => string>;
  // ── Beyond the map: the card's outcomes, and the stories' after-lines for a bug ─────────────────────────────
  rejected: (request: string) => string;
  edited: (request: string) => string;
  regenerated: (request: string) => string;
  deleted: (request: string) => string;
  restored: (request: string) => string;
  sendFailed: (request: string) => string;
  notWaiting: string;
  /** Why a feedback leads to a work item (Flux's backlog refs, `via: bug`): its bug's sheet was sent there. */
  backlogVia: string;
  // ── The plan's bugs view (rev 2, Priorisation): where a bug's sheet stands, its row's action ─────────────────
  sheetState: {
    none: string;
    waiting: string;
    sent: (planeRef: string | null) => string;
    fixed: string;
    back: (reports: number) => string;
  };
  draftSheet: string;
  /** What « Rédiger la fiche » puts in the composer, for the PO to send. */
  draftAsk: (request: string) => string;
  // ── The card ───────────────────────────────────────────────────────────────────────────────────────────────
  card: {
    label: (request: string) => string;
    loading: string;
    fields: {
      title: string;
      impact: string;
      steps: string;
      expected: string;
      actual: string;
      module: string;
      accounts: string;
      evidence: string;
      step: (n: number) => string;
    };
    severityCode: (severity: Severity) => string;
    severityPo: (severity: Severity) => string;
    priority: (priority: string) => string;
    quoteLocked: string;
    approve: string;
    approving: string;
    edit: string;
    save: string;
    saving: string;
    cancelEdit: string;
    regenerate: string;
    regenerating: string;
    reject: string;
    rejecting: string;
    delete: string;
    restore: string;
    retry: string;
    retrying: string;
    removeStep: string;
    removeStepLabel: (n: number) => string;
    openPlane: (ref: string) => string;
    /** « Autres choix » on a waiting sheet: what each choice does, one line. */
    hints: { regenerate: string; reject: string; delete: string };
    errors: { notFound: string; editRefused: string; notDeletable: string; notRetryable: string };
  };
};

/** « ACC-01, ACC-04, ACC-07 »: the accounts as the line lists them, in the order the API gave. */
const accountList = (accounts: readonly string[]) => accounts.join(", ");

export const alarmLine = (w: BugWords, feedback: string, request: string) => w.alarm(feedback, request);
export const statusCardLine = (w: BugWords, request: string, status: BugStatus) =>
  w.statusCard(request, w.statuses[status]);
export const statusAppliedLine = (w: BugWords, request: string, status: BugStatus) => w.statusApplied[status](request);
export const severityCardLine = (w: BugWords, request: string, severity: Severity, code: Severity) =>
  w.severityCard(request, severity, code);
export const severityAppliedLine = (w: BugWords, request: string, severity: Severity) =>
  w.severityApplied(request, severity);
export const reclassifyCardLine = (w: BugWords, request: string) => w.reclassifyCard(request);
export const reclassifyAppliedLine = (w: BugWords, request: string) => w.reclassifyApplied(request);
export const draftingLine = (w: BugWords, request: string) => w.drafting(request);
export const readyLine = (w: BugWords, request: string) => w.ready(request);

/** A priority word, or null when the API sent none or one this web does not know. */
function priorityWord(w: BugWords, priority: string | null | undefined): string | null {
  return priority && Object.hasOwn(w.priorities, priority) ? w.priorities[priority as Priority] : null;
}

export const sentLine = (w: BugWords, request: string, planeRef: string | null, priority: string | null) =>
  w.sent(request, planeRef, priorityWord(w, priority));

export function askedToSendLine(w: BugWords, request: string, steps: number, priority: Priority): string {
  const counted = steps === 1 ? w.steps.one : w.steps.many(steps);
  return w.askedToSend(request, counted, w.priorities[priority]);
}

/** Fixed in Plane, then whom to tell: one account, several, or no sentence when none reported it. */
export function fixedLine(w: BugWords, request: string, planeRef: string | null, accounts: readonly string[]): string {
  const fixed = w.fixed(request, planeRef);
  if (accounts.length === 0) return fixed;
  const tell = accounts.length === 1 ? w.tell.one(accounts[0]) : w.tell.many(accounts.length, accountList(accounts));
  return `${fixed} ${tell}`;
}

export const reopenedLine = (w: BugWords, request: string, newReports: number) =>
  newReports === 1 ? w.reopened.one(request) : w.reopened.many(request, newReports);

/** The story events a bug's sheet tells (`kind: "bug"`); the API sets the kind on no other. */
const SHEET_EVENTS = [
  "story.drafted",
  "story.pushed",
  "story.rejected",
  "story.set_aside", // the sheet's « Rejeter » since migration 0038 (its status is the stories' set_aside)
  "story.edited",
  "story.deleted",
  "story.restored",
  "story.push_failed",
] as const satisfies readonly HeardType[];
type SheetEvent = Heard & { type: (typeof SHEET_EVENTS)[number] };

/** Whether René's « after » line for this event is a bug's (`bugHeardLine`), not a story's or a change's. */
export const isBugEvent = (h: Heard): h is SheetEvent =>
  h.kind === "bug" && (SHEET_EVENTS as readonly HeardType[]).includes(h.type);

/**
 * A story event that tells a bug's sheet (its request as its key) → René's « after » line. The heard dispatch
 * (`heard-fr.ts`, `heard-en.ts`) hands every bug event here.
 */
export function bugHeardLine(h: SheetEvent, w: BugWords): string {
  const request = h.refs[0] ?? "";
  switch (h.type) {
    case "story.drafted":
      return w.ready(request);
    case "story.pushed":
      return sentLine(w, request, h.planeRef, h.priority);
    case "story.rejected":
    case "story.set_aside":
      return w.rejected(request);
    case "story.edited":
      return w.edited(request);
    case "story.deleted":
      return w.deleted(request);
    case "story.restored":
      return w.restored(request);
    case "story.push_failed":
      return w.sendFailed(request);
  }
}
