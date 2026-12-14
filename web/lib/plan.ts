/**
 * The prioritization plan v2 (TV.1), as copilot-api answers it: the twin of `api/app/prioritization/views.py`.
 *
 * - `GET /prioritize?lens=` → `PlanView`: the horizon, the capacity bar, the features in plan order with the cut
 *   line, the bug lane by severity, what is not ranked and why.
 * - `POST /prioritize/preview` (`PreviewRequest`) → `PreviewView`: what a what-if would move, computed by code,
 *   never saved. A trial horizon is a what-if too.
 * - `POST /prioritize/explain/{request_id}` → `RationaleView`: René's explanation on demand.
 * - Overrides go through the change log (`POST /changes/preview`, `POST /changes`, operation `reprioritize`).
 *
 * Every number is code's; the model's words are the justifications and the rationale (violet on screen, with
 * `generated_by`). The helpers below only group, filter and compare what the API gave: never a score, a rank or a
 * capacity computed here. They import types only, so `node --test` runs them as they are (plan.test.ts).
 */
import type { BugLife, BugStatus } from "./bugs";
import { parseLimit, type ProviderLimitView } from "./provider-limit.ts";
import type { ChangeActor, ChangeVia, ProposalStatus, UndoRefusal } from "./changes";
import type {
  GeneratedBy,
  ImpactLevel,
  Moscow,
  MoscowReason,
  Quadrant,
  Segment,
  Severity,
  StoryStatus,
} from "./product";

// ── Closed vocabularies (rules/factors.py, rules/plan.py, rules/scoring.py) ──────────────────────────

export const EFFORT_SOURCES = ["po", "stories", "rene"] as const;
export type EffortSource = (typeof EFFORT_SOURCES)[number];
export const CONFIDENCE_LEVELS = ["low", "medium", "high"] as const;
export type ConfidenceLevel = (typeof CONFIDENCE_LEVELS)[number];
export const TSHIRTS = ["XS", "S", "M", "L", "XL"] as const;
export type TShirt = (typeof TSHIRTS)[number];
export const PLAN_FLAGS = ["single_account_pressure", "suspicious_evidence_excluded", "weak_signal", "no_evidence"] as const;
export type PlanFlag = (typeof PLAN_FLAGS)[number];
export const NOT_RANKED_REASONS = ["no_scorable_evidence", "not_judged", "judging_failed"] as const;
export type NotRankedReason = (typeof NOT_RANKED_REASONS)[number];
export const STALE_FACTS = [
  "need_ids",
  "account_ids",
  "reach",
  "confidence",
  "rice",
  "rice_rank",
  "position",
  "category",
  "lens",
  "horizon_points",
] as const;
export type StaleFact = (typeof STALE_FACTS)[number];
export const CUT_LINE_CROSSINGS = ["into_next_sprint", "out_of_next_sprint"] as const;
export type CutLineCrossing = (typeof CUT_LINE_CROSSINGS)[number];
/** The PO's pin on the next sprint (ADR-092): « Mettre dans le prochain sprint », « Pas ce sprint ». */
export const SPRINT_PINS = ["in", "out"] as const;
export type SprintPin = (typeof SPRINT_PINS)[number];
/** A pin as the PO changes it: in, out, or `none` to take it away (« Retirer l'épingle »). */
export type SprintChange = SprintPin | "none";
/** The MoSCoW categories that take capacity, in the bar's order. */
export const COMMITTED = ["must", "should", "could"] as const satisfies readonly Moscow[];

/** The bounds of `ChangeInput.effort_points` and `Override.effort_points` (gt 0, le 100), checked again by the API. */
export const MAX_EFFORT = 100;
/** `Override.note`'s bound. */
export const NOTE_MAX = 500;
/** `PreviewRequest.changes`' bound. */
export const MAX_CHANGES = 10;
/** `PreviewRequest.horizon_sprints`' bounds. */
export const HORIZON_MIN = 1;
export const HORIZON_MAX = 12;

// ── The PO's override (overrides/model.py) ──────────────────────────────────────────────────────────

/**
 * A None field is not overridden; every field None clears the request's override. `sprint` is the PO's pin on the
 * next sprint: absent when she set none (the API leaves it out).
 */
export type Override = {
  impact_level: ImpactLevel | null;
  effort_points: number | null;
  moscow: Moscow | null;
  sprint?: SprintPin | null;
  note: string | null;
};

// ── The plan (`GET /prioritize`) ────────────────────────────────────────────────────────────────────

export type RunRef = { run_id: number; judged_at: string; provider: string | null; model: string | null };

/** « Horizon : 3 sprints · 120 points · 24 réservés aux bugs · 96 pour les fonctionnalités ». */
export type HorizonView = {
  sprints: number;
  /** `strategy.yaml`'s: `sprints` differs while the PO tries another (never saved). */
  default_sprints: number;
  sprint_points: number;
  total_points: number;
  reserve_share: number;
  reserve_points: number;
  feature_points: number;
  /** The cut line's budget. */
  next_sprint_points: number;
};

export type BudgetView = {
  category: Moscow;
  points: number;
  committed_cumulative: number;
  limit: number;
};

export type CapacityView = { budgets: BudgetView[]; committed: number; free: number; reserve_points: number };

/** « thème : N comptes » beside Reach: shown only, never ranked (decision 8). */
export type ThemeRollupView = { theme_id: number; label: string; accounts: number; request_ids: number[] };

export type ReachView = {
  value: number;
  accounts: number;
  by_segment: Partial<Record<Segment, number>>;
  weighted: boolean;
  theme?: ThemeRollupView | null;
};

export type ImpactView = {
  level: ImpactLevel;
  value: number;
  /** The model's, for its own level (an override shows in `override`). */
  justification: string;
  okr?: string | null;
  cited_need_ids: number[];
  cited_feedback_ids: string[];
};

export type ConfidenceView = {
  value: number;
  level: ConfidenceLevel;
  accounts: number;
  channels: string[];
  volume_ok: boolean;
  channels_ok: boolean;
  agreement_ok: boolean;
  grounding_ok: boolean;
  pressure_cap: boolean;
};

export type EffortView = { points: number; source: EffortSource; tshirt?: TShirt | null; story_ids?: number[] };

export type MoscowView = {
  /** The ceiling applied: the PO's when overridden, else the model's after the cap. */
  proposed: Moscow;
  /** The model's own; null: it failed twice (the ceiling is then Must). */
  model_proposed: Moscow | null;
  /** The weak-signal cap lowered the model's (decision 3). */
  capped: boolean;
  /** Where the capacity rule placed it; Won't reads « Pas cet horizon ». */
  category: Moscow;
  reason: MoscowReason;
};

/** « ↑3 depuis RUN-745 »: positive = up; null: new in the plan. */
export type MovementView = { previous_run_id: number; delta: number | null };

export type RationaleView = {
  text: string;
  cited_need_ids: number[];
  cited_feedback_ids: string[];
  stale: boolean;
  changed?: StaleFact[];
  generated_by?: GeneratedBy | null;
};

/** Code's three blocks of « Pourquoi ce rang ? », French, every number formatted by code. */
export type WhyLines = { placement: string[]; carries: string[]; holds_back: string[]; would_move: string[] };

export type FeatureItem = {
  position: number;
  rice_rank: number;
  request_id: number;
  key: string;
  title: string;
  theme_id?: number | null;
  matched_ref?: string | null;
  reach: ReachView;
  impact: ImpactView;
  confidence: ConfidenceView;
  effort: EffortView;
  value: number;
  rice: number;
  quadrant: Quadrant;
  moscow: MoscowView;
  /** Above the cut line: « Prochain sprint ». */
  next_sprint: boolean;
  movement?: MovementView | null;
  flags: PlanFlag[];
  relayed_by_staff?: string[];
  suspicious_excluded?: string[];
  why: WhyLines;
  /** null: out of the horizon and not asked, or it failed. */
  rationale?: RationaleView | null;
  /** false: « évaluation antérieure aux derniers retours » (fingerprint). */
  judged_on_current_needs: boolean;
  override?: Override | null;
  /** René's proposal on it, waiting (the violet dot). */
  waiting_proposal_id?: number | null;
  generated_by?: GeneratedBy | null;
};

/** Where a bug's latest live sheet stands (`views.BugSheetState`). */
export type BugSheetState = {
  id: number;
  status: StoryStatus;
  /** « CAD-214 », once sent and read in the mirror. */
  plane_ref?: string | null;
  /** Once sent, when the mirror has its work item. */
  life?: BugLife | null;
  /** Reports since the fix (`reopened`). */
  new_reports?: number;
};

export type BugItem = {
  position: number;
  request_id: number;
  key: string;
  title: string;
  theme_id?: number | null;
  /** The effective one: the PO's when they set one, else code's. */
  severity: Severity;
  /** Code's triage, before the PO's. Absent from an older API. */
  code_severity?: Severity;
  severity_po?: Severity | null;
  /** The PO's decision before sending; « à trier » when nothing is decided. */
  status?: BugStatus;
  /** null: no live sheet. */
  sheet?: BugSheetState | null;
  /** S1: « à traiter maintenant ». */
  now: boolean;
  blocking: boolean;
  large: boolean;
  account_count: number;
  accounts: Partial<Record<Segment, number>>;
  last?: string | null;
};

export type PlanNotRanked = {
  request_id: number;
  key: string;
  title: string;
  reason: NotRankedReason;
  theme_id?: number | null;
};

export type ValueEffortView = { value_median: number; effort_median: number };

export type PlanView = {
  /** null: no v2 run yet. */
  run: RunRef | null;
  lens: string | null;
  horizon: HorizonView;
  capacity: CapacityView;
  /** Features above the line, from the top of `features`. */
  cut_line: number;
  features: FeatureItem[];
  bugs: BugItem[];
  /** Out of the lane: fixed in Plane (not reopened), or « ne sera pas corrigé ». Absent from an older API. */
  bugs_out?: BugItem[];
  unscored: PlanNotRanked[];
  /** « nouvelles demandes non évaluées : n ». */
  not_judged: number;
  /** Judged on needs that have changed since (fingerprint). */
  stale_judgments: number;
  value_effort?: ValueEffortView | null;
  /** The effort the PO pinned in the next sprint (ADR-092). */
  pinned_points?: number;
  /** It exceeds `horizon.next_sprint_points`: every pinned feature still stays above the line. */
  pinned_over_capacity?: boolean;
};

// ── What-if (`POST /prioritize/preview`) ────────────────────────────────────────────────────────────

/** One hypothetical override; an absent field keeps the current value (`sprint: "none"` takes the pin away). */
export type ChangeInput = {
  request_id: number;
  impact_level?: ImpactLevel;
  effort_points?: number;
  moscow?: Moscow;
  sprint?: SprintChange;
};

export type PreviewRequest = { lens?: string | null; horizon_sprints?: number | null; changes?: ChangeInput[] };

/**
 * A what-if as the API echoes it back (`PreviewView.request`): the request it answers, null where nothing was set.
 * René's simulation in the chat carries it, so « Voir sur le plan » opens the very same one on the screen (TU.12).
 */
export type WhatIfAsked = {
  lens?: string | null;
  horizon_sprints?: number | null;
  changes?: {
    request_id: number;
    impact_level?: ImpactLevel | null;
    effort_points?: number | null;
    moscow?: Moscow | null;
    sprint?: SprintChange | null;
  }[];
};

/** One feature whose place changes (the ghost arrow). */
export type MoveView = {
  request_id: number;
  key: string;
  title: string;
  before_position: number | null;
  after_position: number | null;
  before_category: Moscow | null;
  after_category: Moscow | null;
  crossed?: CutLineCrossing | null;
};

/** One move as the dictionaries say it (« passe de 7 à 1 et entre dans le prochain sprint »): the API's values, categories named. */
export type MoveWords = {
  before: number | null;
  after: number | null;
  beforeCategory: string | null;
  afterCategory: string | null;
  crossed: CutLineCrossing | null;
};

export type PreviewView = {
  /** The what-if this answers, as asked. Absent from an older API. */
  request?: WhatIfAsked;
  lens: string | null;
  horizon: HorizonView;
  cut_line_before: number;
  cut_line_after: number;
  /** Only the features that move; empty: the change moves nothing. */
  moves: MoveView[];
  /** After the what-if: the effort pinned in the next sprint, and whether it exceeds the sprint's points. */
  pinned_points?: number;
  pinned_over_capacity?: boolean;
};

// ── Overrides through the change log ────────────────────────────────────────────────────────────────

/** The `override` of a `reprioritize` operation: the request's whole override after the change. */
export type OverrideInput = {
  impact_level?: ImpactLevel | null;
  effort_points?: number | null;
  moscow?: Moscow | null;
  sprint?: SprintPin | null;
  note?: string | null;
};

/** A `reprioritize` change-log entry, as `views.OverrideEntryView` pins it. */
export type OverrideEntryView = {
  id: number;
  at: string;
  actor: ChangeActor;
  via: ChangeVia;
  request_id: number;
  key: string;
  before: Override;
  after: Override;
  proposal_id: number | null;
  thread_id: string | null;
  undoes_id: number | null;
  undone_by: number | null;
  undo: { possible: boolean; refused: UndoRefusal | null };
};

/** René's proposed override, waiting for the PO, with its code-computed diff (the chat's card). */
export type PriorityProposalView = {
  id: number;
  status: ProposalStatus;
  request_id: number;
  key: string;
  title: string;
  before: Override;
  after: Override;
  note: string;
  moves: MoveView[];
  cut_line_before: number;
  cut_line_after: number;
  entry_id: number | null;
  thread_id: string | null;
  created_at: string;
  decided_at: string | null;
};

/**
 * The prioritize graph's steps in the PO's words (`ranking.progress.steps`), each with the v2 graph's nodes
 * (`api/app/prioritization/graphs/prioritize.py`), in graph order. `score_rice` is code turning the model's Impact into
 * RICE: for the PO, the end of the impact assessment.
 */
export const PLAN_STEPS = [
  { id: "collect", nodes: ["load_requests", "select_evidence"] },
  { id: "impact", nodes: ["assess_impact", "score_rice"] },
  { id: "moscow", nodes: ["propose_moscow"] },
  { id: "ranking", nodes: ["rank_requests"] },
  { id: "explain", nodes: ["explain_ranks"] },
  { id: "save", nodes: ["save_judgments"] },
] as const;
export type PlanStep = (typeof PLAN_STEPS)[number]["id"];

/** What a run did (`views.RunSummary`, the run's report): the counts the outcome line shows, read defensively. */
export type PlanRunReport = {
  judged: number;
  reused: number;
  failed: number;
  stopped: string | null;
  /** The provider's rate limit or quota when that stopped it (rev 3); null otherwise. */
  stopped_limit: ProviderLimitView | null;
};

export function runReport(report: Record<string, unknown> | undefined): PlanRunReport | null {
  if (!report) return null;
  const count = (key: string) => (typeof report[key] === "number" ? (report[key] as number) : null);
  const judged = count("judged");
  const reused = count("reused");
  const failed = count("failed");
  if (judged === null || reused === null || failed === null) return null;
  return {
    judged,
    reused,
    failed,
    stopped: typeof report.stopped === "string" ? report.stopped : null,
    stopped_limit: parseLimit(report.stopped_limit),
  };
}

// ── Helpers: grouping, comparing, never computing a score ───────────────────────────────────────────

/** The features in plan order, cut into consecutive runs of one MoSCoW category (the API's order, never sorted). */
export function featureSections(features: readonly FeatureItem[]): { category: Moscow; items: FeatureItem[] }[] {
  const sections: { category: Moscow; items: FeatureItem[] }[] = [];
  for (const item of features) {
    const last = sections[sections.length - 1];
    if (last && last.category === item.moscow.category) last.items.push(item);
    else sections.push({ category: item.moscow.category, items: [item] });
  }
  return sections;
}

/** Whether the cut line is drawn right after this feature: the `cut_line`-th from the top. */
export function cutLineAfter(features: readonly FeatureItem[], index: number, cutLine: number): boolean {
  return cutLine > 0 && cutLine < features.length + 1 && index === cutLine - 1;
}

export type Movement = { kind: "new" } | { kind: "up" | "down"; n: number } | { kind: "same" };

/** A row's movement since the last run, as the API counted it; null: no previous run to compare with. */
export function movementOf(item: Pick<FeatureItem, "movement">): Movement | null {
  const m = item.movement;
  if (!m) return null;
  if (m.delta === null) return { kind: "new" };
  if (m.delta > 0) return { kind: "up", n: m.delta };
  if (m.delta < 0) return { kind: "down", n: -m.delta };
  return { kind: "same" };
}

export type MoveKind = "up" | "down" | "in" | "out" | "category";

/** Which way a ghost move goes: into or out of the plan, up or down, or only its category changes. */
export function moveKind(move: MoveView): MoveKind {
  if (move.before_position === null) return "in";
  if (move.after_position === null) return "out";
  if (move.after_position < move.before_position) return "up";
  if (move.after_position > move.before_position) return "down";
  return "category";
}

/** The moves by request id, for the rows to show their ghost arrow. */
export function movesById(preview: PreviewView | null | undefined): Map<number, MoveView> {
  return new Map((preview?.moves ?? []).map((m) => [m.request_id, m]));
}

/** The values the PO may try on one request (the panel's « Simuler » fields). */
export type DraftValues = { impact_level?: ImpactLevel; effort_points?: number; moscow?: Moscow };

/**
 * What the PO is trying on one request: only the fields they set, before they are compared with the plan. `sprint`: a
 * pin tried by dropping a card on another column of the cards view (« Mettre dans le prochain sprint », « Pas ce
 * sprint »).
 */
export type Draft = DraftValues & { sprint?: SprintChange };

/** The value a field shows now: the PO's override when set, else the plan's. */
export function currentOf(item: FeatureItem): Required<DraftValues> {
  return {
    impact_level: item.override?.impact_level ?? item.impact.level,
    effort_points: item.override?.effort_points ?? item.effort.points,
    moscow: item.override?.moscow ?? item.moscow.proposed,
  };
}

/**
 * The preview's `changes`: each draft with the fields equal to what the plan shows dropped (a pin equal to the PO's
 * pin now, `none` when there is none), and the drafts left empty dropped. Requests no longer in the plan are dropped
 * too. Equality only.
 */
export function changeInputs(drafts: ReadonlyMap<number, Draft>, features: readonly FeatureItem[]): ChangeInput[] {
  const byId = new Map(features.map((f) => [f.request_id, f]));
  const inputs: ChangeInput[] = [];
  for (const [requestId, draft] of drafts) {
    const item = byId.get(requestId);
    if (!item) continue;
    const now = currentOf(item);
    const input: ChangeInput = { request_id: requestId };
    if (draft.impact_level !== undefined && draft.impact_level !== now.impact_level) input.impact_level = draft.impact_level;
    if (draft.effort_points !== undefined && draft.effort_points !== now.effort_points) input.effort_points = draft.effort_points;
    if (draft.moscow !== undefined && draft.moscow !== now.moscow) input.moscow = draft.moscow;
    if (draft.sprint !== undefined && draft.sprint !== (pinOf(item) ?? "none")) input.sprint = draft.sprint;
    if (Object.keys(input).length > 1) inputs.push(input);
  }
  return inputs;
}

/**
 * A what-if's changes as the screen's drafts (René's simulation opened on the plan): only the fields it sets. A pin is
 * left out: the screen's simulation tries values, the pin has its own « Mettre dans le prochain sprint ».
 */
export function draftsOf(asked: WhatIfAsked): Map<number, Draft> {
  const drafts = new Map<number, Draft>();
  for (const change of asked.changes ?? []) {
    const draft: Draft = {};
    if (change.impact_level != null) draft.impact_level = change.impact_level;
    if (change.effort_points != null) draft.effort_points = change.effort_points;
    if (change.moscow != null) draft.moscow = change.moscow;
    if (Object.keys(draft).length > 0) drafts.set(change.request_id, draft);
  }
  return drafts;
}

/**
 * The request's whole override once a what-if is applied: its current override, the tried fields over it, and the
 * note (an empty note keeps the current one). The pin stays unless the change sets it (`none` takes it away). What
 * `POST /changes` writes as the entry's `after`.
 */
export function overrideAfter(current: Override | null | undefined, change: ChangeInput, note: string): OverrideInput {
  const trimmed = note.trim();
  const sprint = change.sprint === undefined ? (current?.sprint ?? null) : change.sprint === "none" ? null : change.sprint;
  return {
    impact_level: change.impact_level ?? current?.impact_level ?? null,
    effort_points: change.effort_points ?? current?.effort_points ?? null,
    moscow: change.moscow ?? current?.moscow ?? null,
    sprint,
    note: trimmed || current?.note || null,
  };
}

/** The PO's pin on a feature, or null. */
export function pinOf(item: Pick<FeatureItem, "override">): SprintPin | null {
  return item.override?.sprint ?? null;
}

/** The pin changes the PO may make on a feature now, in the screen's order: never the pin it already holds. */
export function pinChoices(pin: SprintPin | null): SprintChange[] {
  return (["in", "out", "none"] as const).filter((choice) => (pin === null ? choice !== "none" : choice !== pin));
}

/**
 * Whether the PO holds any of René's values overridden, or a note (« Revenir aux valeurs de René » is then offered).
 * Her pin is not one of René's values: it has its own « Retirer l'épingle ».
 */
export function hasOverride(override: Override | null | undefined): boolean {
  return !!override && (override.impact_level !== null || override.effort_points !== null || override.moscow !== null || !!override.note);
}

/** The PO's effort as typed (« 5,5 »), or why not: a number of points in (0, 100]. Empty: no value. */
export function parseEffort(text: string): number | "invalid" | null {
  const trimmed = text.trim();
  if (trimmed === "") return null;
  const points = Number(trimmed.replace(",", "."));
  return Number.isFinite(points) && points > 0 && points <= MAX_EFFORT ? points : "invalid";
}

export type BarSegment = { kind: (typeof COMMITTED)[number] | "free" | "reserve"; points: number; share: number };

/**
 * The capacity bar's segments, left to right: Must, Should, Could, what is free, the bug reserve, each with its share
 * of the horizon (a width, for drawing only), and where the next-sprint line falls on it. Every point is the API's.
 */
export function capacityBar(plan: Pick<PlanView, "horizon" | "capacity">): { segments: BarSegment[]; cutShare: number } {
  const total = plan.horizon.total_points;
  const share = (points: number) => (total > 0 ? Math.min(1, Math.max(0, points / total)) : 0);
  const byCategory = new Map(plan.capacity.budgets.map((b) => [b.category, b.points]));
  const segments: BarSegment[] = [
    ...COMMITTED.map((kind) => ({ kind, points: byCategory.get(kind) ?? 0, share: share(byCategory.get(kind) ?? 0) })),
    { kind: "free" as const, points: plan.capacity.free, share: share(plan.capacity.free) },
    { kind: "reserve" as const, points: plan.capacity.reserve_points, share: share(plan.capacity.reserve_points) },
  ];
  return { segments: segments.filter((s) => s.points > 0), cutShare: share(plan.horizon.next_sprint_points) };
}

/** The plan's row for a request, whichever lane holds it. */
export type PlanPlace =
  | { lane: "feature"; item: FeatureItem }
  | { lane: "bug"; item: BugItem }
  | { lane: "unscored"; item: PlanNotRanked };

export function placeOf(plan: PlanView | undefined, requestId: number): PlanPlace | null {
  if (!plan) return null;
  const feature = plan.features.find((f) => f.request_id === requestId);
  if (feature) return { lane: "feature", item: feature };
  const bug = plan.bugs.find((b) => b.request_id === requestId);
  if (bug) return { lane: "bug", item: bug };
  const unscored = plan.unscored.find((u) => u.request_id === requestId);
  return unscored ? { lane: "unscored", item: unscored } : null;
}
