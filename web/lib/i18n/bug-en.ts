/**
 * René's bug lines and the bug sheet card in English: the twin of `bug-fr.ts` (the product dictionary's `chat.bug`).
 */

import { BRAND } from "../brand.ts";
import type { BugWords } from "../bug-lines.ts"; // with its extension: `node --test` loads it

export const BUG_EN: BugWords = {
  alarm: (feedback, request) => `Heads up: ${feedback} reports a blocking bug; ${request} moves to S1.`,
  statuses: { to_triage: "to triage", to_fix: "to fix", wont_fix: "won't fix" },
  statusCard: (request, status) => `Awaiting your decision: move bug ${request} to « ${status} ».`,
  statusApplied: {
    to_triage: (request) => `Done: ${request} is back to triage.`,
    to_fix: (request) => `Done: ${request} is to fix; it takes its place in the sprint's bug reserve.`,
    wont_fix: (request) => `Done: ${request} won't be fixed. Your reason is kept in the history.`,
  },
  severityCard: (request, severity, code) =>
    `Awaiting your decision: move ${request} to ${severity} (the computation gives ${code}).`,
  severityApplied: (request, severity) => `Done: ${request} is ${severity}, at your request.`,
  reclassifyCard: (request) => `Awaiting your decision: treat ${request} as a feature.`,
  reclassifyApplied: (request) => `Done: ${request} is now a feature; it enters the ranking.`,
  drafting: (request) => `I'm writing the sheet of bug ${request}…`,
  ready: (request) => `The sheet of bug ${request} is ready: it awaits your approval.`,
  priorities: { urgent: "urgent", high: "high", medium: "medium", low: "low", none: "none" },
  sent: (request, planeRef, priority) =>
    `Sent: bug ${request} is in Plane${planeRef ? `, ${planeRef}` : ""}${priority ? ` (priority ${priority})` : ""}.`,
  askedToSend: (request, steps, priority) =>
    `Sending to Plane takes your approval: click « Approve and send to Plane ». The sheet of bug ${request} will go with ${steps} and priority ${priority}.`,
  steps: { one: "its one step", many: (k) => `its ${k} steps` },
  fixed: (request, planeRef) => `Bug ${request} is fixed in Plane${planeRef ? ` (${planeRef})` : ""}.`,
  tell: {
    one: (account) => `One account reported it: ${account}; you can let them know.`,
    many: (k, accounts) => `${k} accounts reported it: ${accounts}; you can let them know.`,
  },
  reopened: {
    one: (request) => `${request} seems to be back: one new report since the fix. I'm moving it back to triage.`,
    many: (request, k) => `${request} seems to be back: ${k} new reports since the fix. I'm moving it back to triage.`,
  },
  rejected: (request) => `Sheet of bug ${request} rejected: nothing was sent to Plane.`,
  edited: (request) => `Noted: the sheet of bug ${request} is edited, it awaits your approval.`,
  regenerated: (request) => `Here is a new draft of the sheet of bug ${request}: it awaits your approval.`,
  deleted: (request) => `Done: the sheet of bug ${request} is deleted. You can bring it back with « Undo ».`,
  restored: (request) => `Undone: the sheet of bug ${request} is back.`,
  sendFailed: (request) =>
    `Sending bug ${request} to Plane did not go through, but nothing is lost: you can try again with « Retry sending ».`,
  notWaiting: "This sheet no longer awaits a decision.",
  backlogVia: `bug sheet sent by ${BRAND.name}`,
  sheetState: {
    none: "no sheet yet",
    waiting: "sheet awaiting your approval",
    sent: (planeRef) => (planeRef ? `in Plane · ${planeRef}` : "in Plane"),
    fixed: "fixed",
    back: (reports) => `seems back · ${reports} ${reports > 1 ? "reports" : "report"}`,
  },
  draftSheet: "Draft the sheet",
  draftAsk: (request) => `Draft the bug sheet for ${request}.`,
  card: {
    label: (request) => `Sheet of bug ${request}`,
    loading: "Loading the bug sheet…",
    fields: {
      title: "Title",
      impact: "Impact",
      steps: "Steps to reproduce",
      expected: "Expected",
      actual: "Actual",
      module: "Module",
      accounts: "Accounts",
      evidence: "Evidence",
      step: (n) => `Step ${n}`,
    },
    severityCode: (severity) => `Code's severity: ${severity}`,
    severityPo: (severity) => `Yours: ${severity}`,
    priority: (priority) => `Priority ${priority}`,
    quoteLocked: "The customers' words stay as they are.",
    approve: "Approve and send to Plane",
    approving: "Sending to Plane…",
    edit: "Edit",
    save: "Save",
    saving: "Saving…",
    cancelEdit: "Cancel",
    regenerate: "Regenerate",
    regenerating: "Redrafting…",
    reject: "Reject",
    rejecting: "Rejecting…",
    delete: "Delete",
    restore: "Undo",
    retry: "Retry sending",
    retrying: "Sending again…",
    removeStep: "Remove the step",
    removeStepLabel: (n) => `Remove step ${n}`,
    openPlane: (ref) => `Open ${ref} in Plane`,
    hints: {
      regenerate: `${BRAND.name} drafts the sheet again from the same feedback; nothing is sent meanwhile.`,
      reject: "Set the sheet aside: nothing goes to Plane.",
      delete: "Delete the sheet: « Undo » brings it back.",
    },
    errors: {
      notFound: "This sheet cannot be found: it may have been deleted.",
      editRefused: "Edit refused: the customers' words cannot change, and every text must stay readable.",
      notDeletable: "An approved sheet, or one sent to Plane, cannot be deleted.",
      notRetryable: "No send to retry for this sheet.",
    },
  },
};
