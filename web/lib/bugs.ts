/**
 * The bug sheet (rev 2 layer 4b, lane B): the types of `/bugs/sheets` (api/app/bugs/views.py, model.py, facts.py) and
 * the card's pure helpers. Code computes the severity and the priority; the web only reads them, and picks the PO's
 * severity over the code's when they set one, as the API does. Types only are imported, so `node --test` runs this file
 * as it is.
 */
import type { GeneratedBy, NeedRef, Severity, StoryStatus } from "./product";

/** Plane's priority words, as the API sends them. */
export const PRIORITIES = ["urgent", "high", "medium", "low", "none"] as const;
export type Priority = (typeof PRIORITIES)[number];

/** Where a bug stands in triage (code's facts). */
export type BugStatus = "to_triage" | "to_fix" | "wont_fix";

/** Its life once sent, read from the Plane mirror. */
export type BugLife = "sent" | "fixed" | "reopened";

/** One step to reproduce: the action is written, the quote is the customer's words, never rewritten. */
export type BugStep = { action: string; quote: string; feedback_id: number };

/** The sheet the model drafted (and the PO maybe edited). */
export type BugSheet = {
  title: string;
  impact: string;
  steps: BugStep[];
  expected: string;
  actual: string;
  module: string | null;
  severity: Severity;
  accounts: string[];
  evidence_ids: number[];
  evidence_needs: NeedRef[];
};

/** The PO's words on « Modifier »: texts and step actions; a quote that changes is refused (422). */
export type SheetEdit = Pick<BugSheet, "title" | "impact" | "steps" | "expected" | "actual" | "module">;

/** Code's facts on the request now: severity (and the PO's), status, the reporting accounts. */
export type BugFacts = {
  request_id: number;
  severity: Severity;
  override: Severity | null;
  status: BugStatus;
  accounts: string[];
  reports: number[];
  reported_at: string[];
};

/** Exactly what Plane would receive if the PO approved the sheet now. */
export type SendPreview = {
  name: string;
  description_html: string;
  labels: string[];
  priority: Priority;
  external_id: string;
};

export type LifeView = { stage: BugLife; fixed_at: string | null; new_reports: number; accounts: string[] };

/**
 * The PO's decision on a sheet (ADR-127, the stories' rule): a draft is approved, set aside (« Laisser de côté »),
 * regenerated or edited; a set-aside sheet is taken back (« Reprendre ») or edited.
 */
export type SheetAction = "approve" | "set_aside" | "take_back" | "regenerate" | "edit";

/** `GET /bugs/sheets/{id}`. */
export type SheetView = {
  sheet_id: number;
  request_id: number | null;
  status: StoryStatus;
  waiting: boolean;
  sheet: BugSheet;
  facts: BugFacts | null;
  preview?: SendPreview | null;
  plane_issue_id?: string | null;
  plane_ref?: string | null;
  plane_url?: string | null;
  push_error?: string | null;
  life?: LifeView | null;
  generated_by?: GeneratedBy | null;
  deleted_at?: string | null;
};

/** One invocation of the graph (resume, retry): where the sheet stands after it. */
export type SheetOutcome = {
  run_id: number;
  sheet_id: number;
  request_id: number;
  status: StoryStatus;
  waiting: boolean;
  sheet: BugSheet;
  plane_issue_id?: string | null;
  plane_ref?: string | null;
  priority?: Priority | null;
  push_error?: string | null;
};

/**
 * `GET /bugs/sheets`: a sheet as the Stories list shows it, beside the stories. `severity` is code's triage when the
 * sheet was drafted, `severity_po` the PO's now; `life` once sent and the Plane mirror could be read.
 */
export type SheetListItem = {
  sheet_id: number;
  request_id: number;
  title: string;
  status: StoryStatus;
  waiting: boolean;
  push_error?: string | null;
  drafted_at?: string | null;
  request_title?: string | null;
  severity?: Severity | null;
  severity_po?: Severity | null;
  accounts: number;
  plane_issue_id?: string | null;
  plane_ref?: string | null;
  life?: LifeView | null;
};

export type SheetDeletion = {
  sheet_id: number;
  request_id: number | null;
  status: StoryStatus;
  deleted_at: string | null;
};

/** The severity that counts: the PO's when they set one, the code's otherwise. */
export function effectiveSeverity(facts: Pick<BugFacts, "severity" | "override">): Severity {
  return facts.override ?? facts.severity;
}

/** The priority Plane gets for a severity, as the API maps it (api/app/bugs/facts.py PRIORITY_OF). */
export const PRIORITY_OF: Record<Severity, Priority> = { S1: "urgent", S2: "high", S3: "medium" };

/** The edit form's start: the sheet's own texts. */
export function sheetEditOf(sheet: BugSheet): SheetEdit {
  return {
    title: sheet.title,
    impact: sheet.impact,
    steps: sheet.steps.map((step) => ({ ...step })),
    expected: sheet.expected,
    actual: sheet.actual,
    module: sheet.module,
  };
}

/** The edit without step `index` (« Retirer l'étape »); the last step stays, a sheet has at least one. */
export function withoutStep(edit: SheetEdit, index: number): SheetEdit {
  if (edit.steps.length <= 1) return edit;
  return { ...edit, steps: edit.steps.filter((_, i) => i !== index) };
}

/** The edit with step `index`'s action replaced. */
export function withStepAction(edit: SheetEdit, index: number, action: string): SheetEdit {
  return { ...edit, steps: edit.steps.map((step, i) => (i === index ? { ...step, action } : step)) };
}

/** Whether the PO changed anything (trimmed): the save sends `edit`, else nothing. */
export function sheetEdited(sheet: BugSheet, edit: SheetEdit): boolean {
  return JSON.stringify(sheetEditOf(sheet)) !== JSON.stringify(cleanEdit(edit));
}

/** An outcome over the view the card holds: the facts, preview and life stay until the next read. */
export function outcomeSheetView(outcome: SheetOutcome, view: SheetView): SheetView {
  return {
    ...view,
    status: outcome.status,
    waiting: outcome.waiting,
    sheet: outcome.sheet,
    plane_issue_id: outcome.plane_issue_id ?? view.plane_issue_id,
    plane_ref: outcome.plane_ref ?? view.plane_ref,
    push_error: outcome.push_error ?? null,
  };
}

/** The lengths the API takes (api/app/bugs/model.py): the save stays off outside them, the API checks again. */
export const SHEET_LIMITS = {
  title: [5, 120],
  impact: [5, 400],
  expected: [3, 300],
  actual: [3, 300],
  action: [3, 200],
} as const;

const within = (text: string, [min, max]: readonly [number, number]) => {
  const n = text.trim().length;
  return n >= min && n <= max;
};

/** Whether the PO's edit can be sent: every text within its lengths, at least one step. */
export function editValid(edit: SheetEdit): boolean {
  return (
    within(edit.title, SHEET_LIMITS.title) &&
    within(edit.impact, SHEET_LIMITS.impact) &&
    within(edit.expected, SHEET_LIMITS.expected) &&
    within(edit.actual, SHEET_LIMITS.actual) &&
    edit.steps.length > 0 &&
    edit.steps.every((step) => within(step.action, SHEET_LIMITS.action))
  );
}

/** The edit as sent: texts trimmed, an empty module none. */
export function cleanEdit(edit: SheetEdit): SheetEdit {
  const named = edit.module?.trim() ?? "";
  return {
    title: edit.title.trim(),
    impact: edit.impact.trim(),
    steps: edit.steps.map((step) => ({ ...step, action: step.action.trim() })),
    expected: edit.expected.trim(),
    actual: edit.actual.trim(),
    module: named === "" ? null : named,
  };
}

/**
 * What « Revoir avec René » puts in the composer for a bug's sheet: the bug's key, no command. No skill or command is
 * a sheet's own: the story skill drafts sheets too, but its command (`/story`) says stories, and a sheet is not one.
 * The key makes the bug the conversation's subject once sent (the pane already selects it); the PO writes the rest
 * and sends it themselves, nothing is sent alone.
 */
export function sheetReviewDraft(requestKey: string): string {
  return `${requestKey} `;
}
