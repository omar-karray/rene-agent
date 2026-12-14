/**
 * Pure helpers of the Stories screen (TV.1; rev 2, design-2/stories/spec.md): a story's state in the PO's words; the
 * review list, stories and bug sheets in one (its views, « Pour vous » in groups, the board's columns, the layout
 * switch, the search and « Filtres » with their counts, a row's facts); the check strip; a batch's progress; the
 * fields the PO changed. Counts are code's, on the rows the API gave (≤ a few hundred). Types only are imported, so
 * `node --test` runs them as they are (stories.test.ts).
 */
import type { SheetListItem } from "./bugs";
import type { BatchReport, InvestCriterion, Severity, StoryListItem, StoryStatus, UserStory } from "./product";

/**
 * Where a story stands for the PO: its status, with three states of its own. `waiting`: a draft paused at the review;
 * `push_failed`: approved, the push to Plane failed (« Validée, envoi à reprendre »); `deleted`: the PO deleted it
 * (rev 2, ADR-114), read by id only, since it leaves every list.
 */
export type StoryState = StoryStatus | "waiting" | "push_failed" | "deleted";

export function storyState(story: {
  status: StoryStatus;
  waiting?: boolean;
  push_error?: string | null;
  deleted_at?: string | null;
}): StoryState {
  if (story.deleted_at) return "deleted";
  if (story.waiting) return "waiting";
  if (story.status === "approved" && story.push_error) return "push_failed";
  return story.status;
}

// ── The review list (design-2/stories/spec.md § 2, owner's picks 2026-12-12) ───────────────────────────────

/** What the list holds: René's user stories and his bug sheets, one list, one pane, one decision. */
export const ITEM_KINDS = ["story", "bug"] as const;
export type ItemKind = (typeof ITEM_KINDS)[number];

export type ReviewItem = { kind: "story"; row: StoryListItem } | { kind: "bug"; row: SheetListItem };

/** One item's id in the list: a story and a sheet share the `story` table's ids, never mixed up by kind. */
export function itemKey(item: ReviewItem): string {
  return item.kind === "story" ? `story:${item.row.story_id}` : `bug:${item.row.sheet_id}`;
}

/** The stories and the sheets in one list, newest first (by when they were drafted, then by id). */
export function reviewItems(stories: readonly StoryListItem[], sheets: readonly SheetListItem[]): ReviewItem[] {
  const items: ReviewItem[] = [
    ...stories.map((row): ReviewItem => ({ kind: "story", row })),
    ...sheets.map((row): ReviewItem => ({ kind: "bug", row })),
  ];
  const at = (item: ReviewItem) => (item.row.drafted_at ? Date.parse(item.row.drafted_at) : 0);
  const id = (item: ReviewItem) => (item.kind === "story" ? item.row.story_id : item.row.sheet_id);
  return items.sort((a, b) => at(b) - at(a) || id(b) - id(a));
}

/**
 * Where an item stands for the PO, as its row's mark says it. `drafting`: a draft that does not wait yet (René drafts it
 * now; a draft whose run failed looks the same, the list cannot tell); `push_failed`: approved, the send failed;
 * `approved`: approved, the send under way; a sent bug's life once Plane is read: `fixed`, `reopened`.
 */
export const REVIEW_STATES = [
  "drafting",
  "waiting",
  "push_failed",
  "approved",
  "sent",
  "fixed",
  "reopened",
  "set_aside",
] as const;
export type ReviewState = (typeof REVIEW_STATES)[number];

export function reviewState(item: ReviewItem): ReviewState {
  return stateOf(item.kind === "bug" ? item.row : { ...item.row, life: null });
}

/** The same state from any of the item's shapes (a list row, the story or sheet read whole, a decision's answer). */
export function stateOf(item: {
  status: StoryStatus;
  waiting: boolean;
  push_error?: string | null;
  life?: { stage: "sent" | "fixed" | "reopened" } | null;
}): ReviewState {
  if (item.waiting) return "waiting";
  if (item.status === "draft") return "drafting";
  if (item.status === "set_aside") return "set_aside";
  if (item.status === "approved") return item.push_error ? "push_failed" : "approved";
  if (item.life?.stage === "fixed") return "fixed";
  if (item.life?.stage === "reopened") return "reopened";
  return "sent";
}

/** The views, one question each: what waits for me (« Pour vous »), what went to Plane, what I set aside, everything. */
export const STORY_VIEWS = ["forYou", "sent", "set_aside", "all"] as const;
export type ListView = (typeof STORY_VIEWS)[number];

const VIEW_OF: Record<ReviewState, Exclude<ListView, "all">> = {
  drafting: "forYou",
  waiting: "forYou",
  push_failed: "forYou",
  approved: "sent",
  sent: "sent",
  fixed: "sent",
  reopened: "sent",
  set_aside: "set_aside",
};

/** The view an item falls in (besides « Toutes »). */
export function viewOf(item: ReviewItem): Exclude<ListView, "all"> {
  return VIEW_OF[reviewState(item)];
}

export function inView(items: readonly ReviewItem[], view: ListView): ReviewItem[] {
  return view === "all" ? [...items] : items.filter((item) => viewOf(item) === view);
}

/** Each view's count, by code, on the rows the API gave. */
export function viewCounts(items: readonly ReviewItem[]): Record<ListView, number> {
  const counts: Record<ListView, number> = { forYou: 0, sent: 0, set_aside: 0, all: items.length };
  for (const item of items) counts[viewOf(item)] += 1;
  return counts;
}

/** « Pour vous » in three groups, in this order: what René drafts now, what waits for the PO, what must be sent again. */
export const FOR_YOU_GROUPS = ["drafting", "waiting", "resend"] as const;
export type ForYouGroup = (typeof FOR_YOU_GROUPS)[number];

const GROUP_OF: Partial<Record<ReviewState, ForYouGroup>> = {
  drafting: "drafting",
  waiting: "waiting",
  push_failed: "resend",
};

/** The view's rows in their groups: « Pour vous » in its three (empty ones left out), any other view as one group. */
export function viewGroups(
  items: readonly ReviewItem[],
  view: ListView,
): { group: ForYouGroup | null; items: ReviewItem[] }[] {
  const rows = inView(items, view);
  if (view !== "forYou") return rows.length > 0 ? [{ group: null, items: rows }] : [];
  return FOR_YOU_GROUPS.map((group) => ({ group, items: rows.filter((item) => GROUP_OF[reviewState(item)] === group) })).filter(
    (g) => g.items.length > 0,
  );
}

/** The view a PO lands on: « Pour vous » while something waits there, else every item. */
export function landingView(items: readonly ReviewItem[]): ListView {
  return items.some((item) => viewOf(item) === "forYou") ? "forYou" : "all";
}

// ── B · the board, one column per state ─────────────────────────────────────────────────────────────

export const BOARD_COLUMNS = ["waiting", "resend", "sent", "set_aside"] as const;
export type BoardColumn = (typeof BOARD_COLUMNS)[number];

/** An item's column: a draft René writes now waits with the others, a fixed or reopened bug stays with the sent. */
export function boardColumn(item: ReviewItem): BoardColumn {
  const state = reviewState(item);
  if (state === "drafting" || state === "waiting") return "waiting";
  if (state === "push_failed") return "resend";
  if (state === "set_aside") return "set_aside";
  return "sent";
}

export function boardColumns(items: readonly ReviewItem[]): Record<BoardColumn, ReviewItem[]> {
  const columns: Record<BoardColumn, ReviewItem[]> = { waiting: [], resend: [], sent: [], set_aside: [] };
  for (const item of items) columns[boardColumn(item)].push(item);
  return columns;
}

// ── The layout switch (A · « Liste et lecture », the default; B · « Tableau par état ») ──────────────

export const STORY_LAYOUTS = ["list", "board"] as const;
export type StoryLayout = (typeof STORY_LAYOUTS)[number];
export const STORY_LAYOUT_KEY = "po-copilot.stories-layout.v1";
export const DEFAULT_STORY_LAYOUT: StoryLayout = "list";

/** The stored layout read back: one of the two, else the default (a missing, old or broken value). */
export function parseStoryLayout(raw: string | null): StoryLayout {
  try {
    const value: unknown = raw === null ? null : JSON.parse(raw);
    return STORY_LAYOUTS.find((layout) => layout === value) ?? DEFAULT_STORY_LAYOUT;
  } catch {
    return DEFAULT_STORY_LAYOUT;
  }
}

// ── Search and « Filtres » (counts by code, on the rows) ─────────────────────────────────────────────

export const CHECK_FILTERS = ["invest_review", "split"] as const;
export type CheckFilter = (typeof CHECK_FILTERS)[number];
/** A batch's run id, or `alone`: drafted one at a time. */
export type BatchFilter = number | "alone";

export type ReviewFilters = {
  q: string;
  kinds: ItemKind[];
  requests: number[];
  checks: CheckFilter[];
  batches: BatchFilter[];
};

export const NO_REVIEW_FILTERS: ReviewFilters = { q: "", kinds: [], requests: [], checks: [], batches: [] };

function batchOf(item: ReviewItem): BatchFilter {
  return item.kind === "story" && item.row.batch_run_id != null ? item.row.batch_run_id : "alone";
}

function checksOf(item: ReviewItem): CheckFilter[] {
  if (item.kind !== "story") return [];
  const checks: CheckFilter[] = [];
  if (item.row.invest_passed === false) checks.push("invest_review");
  if (item.row.split_suggested) checks.push("split");
  return checks;
}

/** Lower case, accents dropped: « Écran » finds « ecran ». */
function folded(text: string): string {
  return text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
}

/** The words a search reads: the title, the request's title, and the keys (US-12, REQ-34). */
function searchText(item: ReviewItem): string {
  const key = item.kind === "story" ? `US-${item.row.story_id}` : "";
  return folded([item.row.title, item.row.request_title ?? "", key, `REQ-${item.row.request_id}`].join(" "));
}

/** The rows that pass every filter set (within a section any value passes, across sections all must). */
export function applyFilters(items: readonly ReviewItem[], filters: ReviewFilters): ReviewItem[] {
  const q = folded(filters.q.trim());
  return items.filter(
    (item) =>
      (filters.kinds.length === 0 || filters.kinds.includes(item.kind)) &&
      (filters.requests.length === 0 || filters.requests.includes(item.row.request_id)) &&
      (filters.checks.length === 0 || filters.checks.some((c) => checksOf(item).includes(c))) &&
      (filters.batches.length === 0 || filters.batches.includes(batchOf(item))) &&
      (q === "" || searchText(item).includes(q)),
  );
}

export type FilterFacets = {
  kinds: Record<ItemKind, number>;
  /** The requests the rows name, newest first, with their title and count. */
  requests: { id: number; title: string | null; n: number }[];
  checks: Record<CheckFilter, number>;
  /** The batches, newest first, then « Rédigées une à une ». */
  batches: { batch: BatchFilter; n: number }[];
};

/** Each filter value's count on these rows. */
export function filterFacets(items: readonly ReviewItem[]): FilterFacets {
  const kinds: Record<ItemKind, number> = { story: 0, bug: 0 };
  const checks: Record<CheckFilter, number> = { invest_review: 0, split: 0 };
  const requests = new Map<number, { id: number; title: string | null; n: number }>();
  const batches = new Map<BatchFilter, number>();
  for (const item of items) {
    kinds[item.kind] += 1;
    for (const check of checksOf(item)) checks[check] += 1;
    const request = requests.get(item.row.request_id) ?? { id: item.row.request_id, title: item.row.request_title ?? null, n: 0 };
    request.n += 1;
    requests.set(item.row.request_id, request);
    const batch = batchOf(item);
    batches.set(batch, (batches.get(batch) ?? 0) + 1);
  }
  const batchOrder = (b: BatchFilter) => (b === "alone" ? -1 : b);
  return {
    kinds,
    checks,
    requests: [...requests.values()].sort((a, b) => b.id - a.id),
    batches: [...batches.entries()].map(([batch, n]) => ({ batch, n })).sort((a, b) => batchOrder(b.batch) - batchOrder(a.batch)),
  };
}

export type FilterChip =
  | { field: "kind"; value: ItemKind }
  | { field: "request"; value: number }
  | { field: "check"; value: CheckFilter }
  | { field: "batch"; value: BatchFilter };

/** What is applied, one chip per value (the search has its own box). */
export function filterChips(filters: ReviewFilters): FilterChip[] {
  return [
    ...filters.kinds.map((value): FilterChip => ({ field: "kind", value })),
    ...filters.requests.map((value): FilterChip => ({ field: "request", value })),
    ...filters.checks.map((value): FilterChip => ({ field: "check", value })),
    ...filters.batches.map((value): FilterChip => ({ field: "batch", value })),
  ];
}

export function withoutChip(filters: ReviewFilters, chip: FilterChip): ReviewFilters {
  switch (chip.field) {
    case "kind":
      return { ...filters, kinds: filters.kinds.filter((v) => v !== chip.value) };
    case "request":
      return { ...filters, requests: filters.requests.filter((v) => v !== chip.value) };
    case "check":
      return { ...filters, checks: filters.checks.filter((v) => v !== chip.value) };
    case "batch":
      return { ...filters, batches: filters.batches.filter((v) => v !== chip.value) };
  }
}

/** A value in or out of a filter's list. */
export function toggledValue<T>(values: readonly T[], value: T): T[] {
  return values.includes(value) ? values.filter((v) => v !== value) : [...values, value];
}

// ── A row's facts (line 3, right): code's, neutral; the warning ones in their ink ────────────────────

export type RowFact =
  | { kind: "points"; n: number }
  | { kind: "invest"; passed: boolean }
  | { kind: "batch"; run: number }
  | { kind: "priority"; severity: Severity }
  | { kind: "accounts"; n: number }
  | { kind: "toTell"; n: number }
  | { kind: "newReports"; n: number }
  | { kind: "pushFailed" };

/** The severity that counts on a sheet's row: the PO's when they set one, else code's when drafted. */
export function rowSeverity(row: Pick<SheetListItem, "severity" | "severity_po">): Severity | null {
  return row.severity_po ?? row.severity ?? null;
}

/** The facts of a row, most telling first (where the row is narrow, only the first shows). */
export function rowFacts(item: ReviewItem): RowFact[] {
  const facts: RowFact[] = [];
  if (reviewState(item) === "push_failed") facts.push({ kind: "pushFailed" });
  if (item.kind === "story") {
    const row = item.row;
    if (row.points != null) facts.push({ kind: "points", n: row.points });
    if (row.invest_passed != null && reviewState(item) !== "sent") facts.push({ kind: "invest", passed: row.invest_passed });
    if (row.batch_run_id != null) facts.push({ kind: "batch", run: row.batch_run_id });
    return facts;
  }
  const row = item.row;
  const life = row.life;
  if (life?.stage === "reopened" && life.new_reports > 0) facts.push({ kind: "newReports", n: life.new_reports });
  else if (life?.stage === "fixed" && life.accounts.length > 0) facts.push({ kind: "toTell", n: life.accounts.length });
  const severity = rowSeverity(row);
  if (severity && !life) facts.push({ kind: "priority", severity });
  if (row.accounts > 0 && !life) facts.push({ kind: "accounts", n: row.accounts });
  return facts;
}

// ── The check strip (« Contrôles ») ──────────────────────────────────────────────────────────────────

/** The INVEST criteria that open under the strip (fragile or KO, KO first, in the verdict's order), and those that fold. */
export function checkStrip(criteria: readonly InvestCriterion[]): { open: InvestCriterion[]; ok: InvestCriterion[] } {
  const rank = (c: InvestCriterion) => (c.level === "ko" ? 0 : 1);
  const open = criteria.filter((c) => c.level !== "ok").sort((a, b) => rank(a) - rank(b));
  return { open, ok: criteria.filter((c) => c.level === "ok") };
}

// ── Chat → page ──────────────────────────────────────────────────────────────────────────────────────

/** What René's chat is sent from the page: his Story skill, on an item when one is named (`/story US-30`). */
export function storyCommand(key?: string): string {
  return key ? `/story ${key}` : "/story";
}

/**
 * How far a batch has gone: the requests it has dealt with (drafted or failed) out of the N asked. A skip is not a
 * draft: the batch moves to the next request of the plan. `done` never exceeds `total`.
 */
export function batchProgress(report: Pick<BatchReport, "drafted" | "failed" | "requested">): { done: number; total: number } {
  const done = report.drafted + report.failed;
  return { done: Math.min(done, report.requested), total: report.requested };
}

/** Whether a batch is still running (its report is followed until it is not). */
export function batchRunning(report: Pick<BatchReport, "status"> | null | undefined): boolean {
  return report?.status === "running";
}

/** The editable fields of a story, in the editor's order. */
export const EDITABLE_FIELDS = [
  "title",
  "as_a",
  "i_want",
  "so_that",
  "acceptance_criteria",
  "out_of_scope",
  "dependencies",
  "open_questions",
] as const satisfies readonly (keyof UserStory)[];
export type EditableField = (typeof EDITABLE_FIELDS)[number];

/** The fields whose value differs from the draft: each gets its « modifié » marker. */
export function editedFields(draft: UserStory, edits: UserStory): Set<EditableField> {
  return new Set(EDITABLE_FIELDS.filter((field) => JSON.stringify(draft[field]) !== JSON.stringify(edits[field])));
}
