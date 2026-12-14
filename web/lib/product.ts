/**
 * Types of the product read and write endpoints (T7.0), as copilot-api answers them:
 * `/themes`, `/requests` (app/screens/catalog.py), `/triage` (app/screens/triage.py, TT.4), `/feedback`
 * (app/screens/feedback.py) and `/insights/summary` (app/screens/insights.py, T7.1), `/stories` (app/stories/routes.py,
 * `app/stories/views.py`). The plan (`/prioritize`, TV.1) is lib/plan.ts; a request's priority reads its items.
 * The closed vocabularies are listed once here so the dictionaries (lib/i18n) can be typed against them.
 */

import type { BugItem, FeatureItem, NotRankedReason } from "./plan";
import type { ProviderLimitView } from "./provider-limit";
import type { WrittenBy } from "./written-by";

export const CHANNELS = ["email", "intake", "comment", "inapp"] as const;
export type Channel = (typeof CHANNELS)[number];
export const SEGMENTS = ["smb", "mid", "enterprise"] as const;
export type Segment = (typeof SEGMENTS)[number];

export type RequestKind = "feature" | "bug";
export type RequestStatus = "new" | "matched" | "in_backlog";

// ── Provenance (app/screens/provenance.py): who wrote a text, for the « René » chip ─────────────────────────────

/**
 * The run that wrote a text: its provider and model as the run recorded them, when it ended, and the prompt files
 * (`"name_themes"`, or a stored ref such as `"invest_critic v2"`). Null on a view: not knowable, the chip says « René »
 * alone. `run_id` and `at` are null when the model is known but not the exact run (a frozen demo clock).
 */
export type GeneratedBy = {
  provider: string | null;
  model: string | null;
  run_id: number | null;
  at: string | null;
  prompts: string[];
};

// ── Themes and requests ─────────────────────────────────────────────────────────────────────────────

/** A request as a theme lists it (`Theme.requests`). */
export type RequestSummary = {
  id: number;
  title: string;
  kind: RequestKind;
  status: RequestStatus;
  matched_ref: string | null;
  generated_by?: GeneratedBy | null; // title and description
  /** Who wrote the title shown (lib/written-by.ts); null: the analysis's own. */
  title_by?: WrittenBy | null;
};

export type Quote = { feedback_id: number; text: string; channel: Channel; segment: Segment | null };

export type Theme = {
  id: number;
  label: string;
  summary: string;
  /** The first of `user_problems`. */
  user_problem: string;
  /** Every customer problem the analysis named for the theme (1 to 4), in its order. */
  user_problems: string[];
  size: number;
  accounts: number;
  channels: Partial<Record<Channel, number>>;
  /**
   * The last 14 days against the 14 before, on the demo clock (T4.3, ADR-041), and the last 8 weeks oldest first
   * (T7.1): the last two weeks sum to `recent`. All computed by the API.
   */
  trend: { recent: number; previous: number; spike: boolean; weeks: number[] };
  /** Members per side of the scoring's neutral band; the four counts sum to `size`. */
  sentiment: Record<SentimentSide | "unknown", number>;
  /** At most one per kind, the feature request first (TU.8): a theme's asks, and its bug reports from enough accounts. */
  requests: RequestSummary[];
  quotes: Quote[];
  /** Members flagged as instructions to an AI (TT.2, signal #7): whole text, counted in `size`, never scored. */
  flagged: Quote[];
  /** The run that named it: label, summary and user problem (`name_themes`). */
  generated_by?: GeneratedBy | null;
  /** The generated label, when the PO set her own (`label` is then hers, ADR-063); null otherwise. */
  generated_label?: string | null;
  /** Who wrote the label shown (lib/written-by.ts): the PO's column also holds the assistant's accepted rename. */
  title_by?: WrittenBy | null;
};

/** A theme's request of one kind, when it has one (TU.8: at most one feature and one bug request per theme). */
export function themeRequest(theme: Pick<Theme, "requests">, kind: RequestKind): RequestSummary | undefined {
  return theme.requests.find((r) => r.kind === kind);
}

export type CustomerRequest = {
  id: number;
  title: string;
  description: string;
  kind: RequestKind;
  status: RequestStatus;
  theme_id: number | null;
  evidence_count: number;
  /** Distinct accounts behind its evidence, counted by the API (TU.7). */
  accounts: number;
  /** Bug reports among its evidence and their distinct accounts (TU.8): a feature request's are set aside from RICE. */
  bug_reports: number;
  bug_accounts: number;
  matched_ref: string | null;
  generated_by?: GeneratedBy | null;
  /** The generated title, when the PO set her own (`title` is then hers, ADR-063); null otherwise. */
  generated_title?: string | null;
  /** Who wrote the title shown (lib/written-by.ts): the PO's column also holds the assistant's accepted rename. */
  title_by?: WrittenBy | null;
};

// ── One feedback and lists of them (T7.1, app/screens/feedback.py): the side sheet ──────────────────

export const FEEDBACK_KINDS = ["bug", "feature_request", "ux", "question", "praise", "churn_risk"] as const;
export type FeedbackKind = (typeof FEEDBACK_KINDS)[number];
export type SentimentSide = "negative" | "neutral" | "positive";

/** The customer company: never a person. `arr` is 12 × MRR, computed by the API. */
export type AccountView = { id: string; name: string; segment: Segment; plan: string; arr: number };
export type SentimentView = { value: number; side: SentimentSide };

/** `GET /feedback?theme=&ids=`: a light row, newest first. */
export type FeedbackItem = {
  id: number;
  channel: Channel;
  received_at: string;
  quote: string;
  kind: FeedbackKind | null;
  urgency: number | null;
  sentiment: SentimentView | null;
  suspicious_instruction: boolean;
  internal_author: boolean;
  account: AccountView | null;
};

/** `GET /feedback/{id}`: the whole feedback, its facts and where it came from. No author, ever. */
export type FeedbackDetail = Omit<FeedbackItem, "quote"> & {
  text: string;
  truncated: boolean;
  key_quote: string | null;
  language: string | null;
  themes: { id: number; label: string }[];
  requests: { id: number; title: string; kind: RequestKind }[];
  source: { ref: string; url: string | null };
  /** The needs extraction read in it, as the model worded them; [] when not analysed. */
  needs: string[];
  analysed: boolean;
  /** The extraction run (`read_feedback`): kind, urgency, sentiment, key quote, needs and the flag are its reading. */
  generated_by: GeneratedBy | null;
  /** Its needs one by one (analysis v2, `ReadingView`); null for a feedback read before v2, or not read. */
  reading: ReadingView | null;
};

/** What grounding found of a need against the product's documentation (ADR-059); null while not grounded. */
export type Resolution = "exists" | "known_limit" | "shipped" | "defect" | "new";
export const RESOLUTIONS = ["exists", "known_limit", "shipped", "defect", "new"] as const satisfies readonly Resolution[];

/** One need René read in a feedback (`api/app/analysis/views.py NeedView`). */
export type NeedView = {
  id: number;
  feedback_id: number;
  /** Its place in the reading, from 0. */
  position: number;
  kind: "feature" | "bug";
  /** The sentence shown: René's (AI-written), or the PO's when they corrected it. */
  statement: string;
  /** Who wrote it (lib/written-by.ts); null: the analysis's own. */
  statement_by?: WrittenBy | null;
  /** René's last words for it while the PO's stand: what the marked edit marks the PO's words against. */
  statement_rene?: string | null;
  /** The customer's own words, verbatim (the reading checks they are copies of the text). */
  quotes: string[];
  module: string | null;
  /** The request it backs; null while open, or answered by the documentation. */
  request_id: number | null;
  resolution: Resolution | null;
  /** The knowledge sections the grounding verdict cites. */
  cited: number[];
  /** Grounding's one French sentence: AI-written. */
  reason: string | null;
  /** Its feedback is flagged (`suspicious_instruction`): its words never reach a model. */
  flagged: boolean;
  /**
   * Set aside now (the two-step analysis, ADR-127, board 6): « plus tard » or « sans suite », since when, who chose it
   * (`rene`: his route the PO validated; null: no entry says it), and René's reason when the route was his.
   */
  aside?: NeedAsideView | null;
};

export type NeedAsideView = {
  choice: "later" | "excluded";
  at: string;
  by: "po" | "rene" | "pipeline" | null;
  why: "no_request" | "flagged" | null;
};

/** A feedback's reading, its needs in reading order; `mixed`: open needs of both kinds (code's). */
export type ReadingView = { needs: NeedView[]; mixed: boolean };

/** `GET /insights/summary`: the Tableau de bord tiles (TU.7; `watch` is no longer shown). */
export type WatchItem = {
  kind: "spike" | "bug";
  label: string;
  theme_id: number | null;
  request_id: number | null;
  severity: Severity | null;
  recent: number;
  previous: number;
};

export type InsightsSummary = {
  feedback_total: number;
  by_channel: Partial<Record<Channel, number>>;
  themed: number;
  themes: number;
  spikes: number;
  bugs: number;
  bugs_by_severity: Record<Severity, number>;
  blocking_bugs: number;
  watch: WatchItem[];
  as_of: string;
};

// ── Bug triage (TT.4, signal #9, ADR-042) ───────────────────────────────────────────────────────────

export const SEVERITIES = ["S1", "S2", "S3"] as const;
export type Severity = (typeof SEVERITIES)[number];

/**
 * `GET /triage`: one bug request, most severe first. Computed by the API on the demo clock; both screens join it by
 * `request_id` and never compute a severity themselves.
 */
export type BugTriage = {
  request_id: number;
  title: string;
  theme_id: number | null;
  severity: Severity;
  /** Accounts with a report at urgency 3, against the PO's threshold (strategy.yaml `triage:`). */
  blocking: { met: boolean; accounts: number; threshold: number };
  /** Distinct reporting accounts against the threshold; one enterprise account is enough. */
  large: { met: boolean; accounts: number; enterprise: number; threshold: number };
  accounts: Partial<Record<Segment, number>>;
  reports: number[]; // the bug reports the severity reads (rule 5)
  suspicious_excluded: number[];
  first_report: string | null;
  last_report: string | null;
  trend: { recent: number; previous: number };
};

// ── Ranking (T5.3) ──────────────────────────────────────────────────────────────────────────────────

export const IMPACT_LEVELS = ["minimal", "low", "medium", "high", "massive"] as const;
export type ImpactLevel = (typeof IMPACT_LEVELS)[number];
export const MOSCOW = ["must", "should", "could", "wont"] as const;
export type Moscow = (typeof MOSCOW)[number];
export type Quadrant = "quick_win" | "big_bet" | "fill_in" | "time_sink";
export type MoscowReason = "within_budget" | "demoted_over_budget" | "over_capacity" | "proposed_wont";

// ── One request, as its page reads it (TU.3, app/screens/requests.py, app/screens/evidence.py) ─────────

/** A Plane work item: Plane's id, the reference the PO reads (CAD-12) and its page; both null until known. */
export type WorkItemLink = { id: string; ref: string | null; url: string | null };

/** Why a feature is not in the plan: the plan's reasons, plus `no_evidence` (not even judged). */
export type UnrankedReason = NotRankedReason | "no_evidence";

/**
 * A request's priority, one of three by kind, never two: a feature in the plan (its item exactly as
 * `GET /prioritize` shows it under the same lens), a feature not in the plan and why, or a bug triaged (exactly as
 * `GET /triage`, with its row in the plan's « Bugs » lane).
 */
export type RequestPriority =
  | { state: "ranked"; lens: string | null; out_of: number; item: FeatureItem }
  | { state: "unranked"; reason: UnrankedReason }
  | { state: "triaged"; triage: BugTriage; lane?: BugItem | null };

export type StoryLink = {
  story_id: number;
  title: string;
  status: StoryStatus;
  plane: WorkItemLink | null;
  /** Not pinned by `GET /requests/{id}` yet: read when present. */
  waiting?: boolean;
  push_error?: string | null;
  /** « po » while the PO's edit of the title stands (api/app/stories/written_by.py); null: the assistant's draft. */
  title_by?: WrittenBy | null;
};

/** `GET /requests/{id}[?lens=]`: the request's row in `GET /requests` with its neighbours in the chain. */
export type RequestDetail = CustomerRequest & {
  theme: { id: number; label: string } | null;
  backlog_match: WorkItemLink | null;
  priority: RequestPriority;
  /** Newest first. */
  stories: StoryLink[];
  /**
   * A feature request's bug reports, too few accounts for a bug request of their own (`min_accounts`, the PO's line
   * in strategy.yaml): kept as evidence, set aside from RICE (TU.8). Null for a bug request or when there are none.
   */
  /** The needs it groups (analysis v2), by feedback then position; [] for a request made before. */
  needs?: RequestNeed[];
};

/** A need a request groups: René's statement (AI-written) read in one feedback (`analysis/views.NeedView`). */
export type RequestNeed = {
  id: number;
  feedback_id: number;
  position: number;
  statement: string;
  /** Who wrote the sentence shown, René or the PO (lib/written-by.ts). */
  statement_by?: WrittenBy | null;
  /** René's last words for it while the PO's stand (lib/written-by.ts `statementBase`). */
  statement_rene?: string | null;
  /** The feedback is flagged as an instruction to an AI: its words are never shown here. */
  flagged: boolean;
};

/** One evidence row: the quote stored when the feedback became evidence; null when flagged (read it in the sheet). */
export type EvidenceItem = {
  feedback_id: number;
  quote: string | null;
  channel: Channel;
  received_at: string;
  kind: FeedbackKind | null;
  account: { id: string; name: string; segment: Segment } | null;
  internal_author: boolean;
  suspicious_instruction: boolean;
};

/** `GET /requests/{id}/evidence?offset=&limit=`: one page, newest first, with the total. */
export type EvidencePage = {
  request_id: number;
  items: EvidenceItem[];
  total: number;
  offset: number;
  limit: number;
};

/** `GET /prioritize/run`: the last prioritize run of the API process, so a reloaded page can follow it again. */
export type RunStatus = { run_id: number | null; running: boolean };

// ── Stories (T6.4) ──────────────────────────────────────────────────────────────────────────────────

/** Bounds of `api/app/stories/model.py`, checked again by the API. */
export const MIN_CRITERIA = 2;
export const MAX_CRITERIA = 6;
export const MAX_LIST = 5;

export type Criterion = { given: string; when: string; then: string };

export type UserStory = {
  title: string;
  persona_id: string;
  as_a: string;
  i_want: string;
  so_that: string;
  acceptance_criteria: Criterion[];
  out_of_scope: string[];
  dependencies: string[];
  open_questions: string[];
  evidence_ids: string[];
  /** The cited needs (TV.1), by their stable key; their feedback is `evidence_ids`. Sent back as read. */
  evidence_needs?: NeedRef[];
  /** The theme problem it solves, as stored by code (TV.1). */
  problem?: string | null;
  /** The cited needs' majority module, by code (TV.1). */
  module?: string | null;
};

/** A need by its stable key: its feedback and its position in that feedback's reading. */
export type NeedRef = { feedback_id: number; position: number };

/** `set_aside`: « De côté » (ADR-127, was `rejected`): kept, editable, taken back with « Reprendre ». */
export const STORY_STATUSES = ["draft", "approved", "pushed", "set_aside"] as const;
export type StoryStatus = (typeof STORY_STATUSES)[number];

/** INVEST, as the critic judged it (api/app/stories/review/invest.py, T6.2): always the six criteria, in this order. */
export const INVEST_KEYS = ["independent", "negotiable", "valuable", "estimable", "small", "testable"] as const;
export type InvestKey = (typeof INVEST_KEYS)[number];
export type InvestLevel = "ok" | "fragile" | "ko";
export type InvestCriterion = { key: InvestKey; level: InvestLevel; reason: string; fix: string | null };

/**
 * `passed`: no criterion is `ko` (code's rule). `revisions`: how many times the agent revised the story before this
 * verdict. `stale`: the PO edited the story after it was critiqued. `revise_failure`: the last revision failed.
 */
export type InvestVerdict = {
  passed: boolean;
  revisions: number;
  max_revisions: number;
  stale: boolean;
  prompt: string;
  criteria: InvestCriterion[];
  revise_failure: string | null;
};

/** Relative estimation (api/app/stories/estimation/scale.py, T6.3): against the team's reference stories. */
export const RELATIONS = ["plus_petite", "comparable", "plus_grosse"] as const;
export type Relation = (typeof RELATIONS)[number];
export const COST_AREAS = ["interface", "serveur", "donnees", "integration", "inconnues"] as const;
export type CostArea = (typeof COST_AREAS)[number];

export type ReferenceShown = { reference_id: string; title: string; points: number; similarity: number };
export type Comparison = { reference_id: string; title: string; points: number; relation: Relation; why: string };
export type Driver = { area: CostArea; why: string };

/** `split`: sub-story titles, only when `split_suggested` (points above `split_threshold`, code's rule). */
export type Estimate = {
  points: number;
  scale: number[];
  rationale: string;
  stale: boolean;
  prompt: string;
  references_shown: ReferenceShown[];
  comparisons: Comparison[];
  drivers: Driver[];
  split_suggested: boolean;
  split_threshold: number;
  split: string[];
};

/**
 * `GET /stories?status=`: a light row, newest first. `invest_passed` null: no verdict. An `approved` row with a
 * `push_error` is « Validée, envoi à reprendre ».
 */
export type StoryListItem = {
  story_id: number;
  request_id: number;
  title: string;
  status: StoryStatus;
  waiting: boolean;
  points: number | null;
  invest_passed: boolean | null;
  push_error?: string | null;
  /** The batch that drafted it (« lot RUN-412 », a fact of the row and a filter); null: drafted alone. */
  batch_run_id?: number | null;
  /** When its current text was drafted (the drafting run's start): the row's time. */
  drafted_at?: string | null;
  /** Its request's shown title (the PO's when they set one). */
  request_title?: string | null;
  /** « po » while the PO's edit of the title stands (api/app/stories/written_by.py); null: the assistant's draft. */
  title_by?: WrittenBy | null;
  /** Once sent: Plane's id, and the work item's reference from the backlog snapshot (null while Plane is unread). */
  plane_issue_id?: string | null;
  plane_ref?: string | null;
  /** Code's rule on the points (api/app/stories/estimation/scale.py `split_suggested`). */
  split_suggested?: boolean;
};

/** A need the story rests on, as the evidence block shows it (`stories/views.NeedCited`). */
export type NeedCited = {
  ref: NeedRef;
  need_id: number;
  /** « FB-412 »: opens the feedback panel. */
  feedback_key: string;
  /** René's words (violet). */
  statement: string;
  /** The customer's, verbatim (neutral, quoted). */
  quotes: string[];
  module?: string | null;
  channel?: Channel | null;
  /** The account it came from; null: the sender matched no account. */
  account_id?: string | null;
  account_name?: string | null;
  segment?: Segment | null;
};

/** « Problème traité » : « problème 2 sur 3 du thème ». */
export type ProblemView = { index: number; of: number; text: string };

/** Code's counts beside the story. */
export type EvidenceCounts = { feedback: number; accounts: number; segments: Record<string, number> };

/** Exactly what Plane will receive, shown before « Valider et envoyer dans Plane ». */
export type PlanePreview = {
  name: string;
  /** Built and escaped by code (`stories/delivery/render.py`); shown through an allow-list (plane-preview.tsx). */
  description_html: string;
  labels: string[];
  priority: string;
  /** « CAD-7 » when drafted as a child of a matched work item. */
  parent_ref?: string | null;
  external_id: string;
};

/**
 * `GET /stories/{id}`. `invest` / `estimate` null with a `…_failure`: the step failed and the story reached the PO
 * without it; null with no failure: a story drafted before the step existed. The TV.1 fields are optional: a decision's
 * answer (`StoryOutcome`) does not carry them, and the screen reads the whole view again after it.
 */
export type StoryView = {
  story_id: number;
  /** « po » while the PO's edit of the title stands (api/app/stories/written_by.py); null: the assistant's draft. */
  title_by?: WrittenBy | null;
  /** Null only on a deleted story whose request was deleted after it: « Sans demande » (rev 2, ADR-114). */
  request_id: number | null;
  status: StoryStatus;
  waiting: boolean;
  story: UserStory;
  /**
   * The assistant's last text while the PO's words stand (ADR-127 rule 5, read from the story's own thread): what the
   * marked edit marks each field against. Null while the text shown is the assistant's.
   */
  story_rene?: UserStory | null;
  /** The points now: the PO's when they set them (ADR-127); the assistant's stay in `estimate.points`. */
  points?: number | null;
  /** The cited needs; [] for a story drafted before TV.1. */
  needs?: NeedCited[];
  problem?: ProblemView | null;
  counts?: EvidenceCounts | null;
  /** « N nouveaux retours depuis la rédaction »; null: not computed. */
  new_since_draft?: number | null;
  /** Those retours, by feedback id. */
  new_feedback_ids?: number[];
  invest: InvestVerdict | null;
  invest_failure: string | null;
  estimate: Estimate | null;
  estimate_failure: string | null;
  /** While it waits for the PO. */
  plane_preview?: PlanePreview | null;
  plane_issue_id: string | null;
  /** Its work item's reference (CAD-185) and page; null when not pushed, or Plane cannot be read now. */
  plane_ref?: string | null;
  plane_url?: string | null;
  /** Approved, the push failed: retry with `POST /stories/{id}/push`. */
  push_error?: string | null;
  batch_run_id?: number | null;
  parent_story_id?: number | null;
  /** The plan the request's rank was read from (`story.basis`), and that rank. */
  ranking_run_id?: number | null;
  rank?: number | null;
  /** The run that drafted the current text, with the draft, revise, INVEST and estimate prompts. */
  generated_by?: GeneratedBy | null;
  /** Set once the PO deleted it (a soft delete, rev 2, ADR-114): it waits for nothing and leaves every list. */
  deleted_at?: string | null;
};

/**
 * `POST /stories/draft`, `/stories/{id}/resume` and `/stories/{id}/push`: where the story stands after the call, with
 * the run, and Plane's readable ref and the export key after an approval.
 */
export type StoryOutcome = Pick<
  StoryView,
  | "story_id"
  | "status"
  | "waiting"
  | "story"
  | "invest"
  | "invest_failure"
  | "estimate"
  | "estimate_failure"
  | "plane_issue_id"
  | "push_error"
  | "generated_by"
> & {
  run_id: number;
  thread_id: string;
  plane_ref: string | null;
  export_key: string | null;
};

/** The view an outcome stands for, once the request id it was drafted for is known (its TV.1 fields left out). */
export function outcomeView(outcome: StoryOutcome, requestId: number | null): StoryView {
  return {
    story_id: outcome.story_id,
    request_id: requestId,
    status: outcome.status,
    waiting: outcome.waiting,
    story: outcome.story,
    invest: outcome.invest ?? null,
    invest_failure: outcome.invest_failure ?? null,
    estimate: outcome.estimate ?? null,
    estimate_failure: outcome.estimate_failure ?? null,
    plane_issue_id: outcome.plane_issue_id,
    plane_ref: outcome.plane_ref,
    push_error: outcome.push_error ?? null,
    generated_by: outcome.generated_by ?? null,
  };
}

// ── A batch of stories (`draft_stories`, TV.1 S3) ───────────────────────────────────────────────────

export const SKIP_REASONS = ["bug", "has_story", "in_backlog", "set_aside", "in_flight"] as const;
export type SkipReason = (typeof SKIP_REASONS)[number];
export type BatchItemOutcome = "drafted" | "skipped" | "failed";
export type BatchStatus = "running" | "done" | "failed" | "stopped";

/** `POST /stories/batch`: the top N of the plan (decision 12: N = 5 by default). */
export type BatchRequest = { n: number; lens?: string | null; include_set_aside?: boolean };
export const BATCH_DEFAULT = 5;
export const BATCH_MAX = 20;

export type BatchItem = {
  request_id: number;
  key: string;
  title: string;
  /** Its plan position; null: outside the plan. */
  position: number | null;
  outcome: BatchItemOutcome;
  skip_reason?: SkipReason | null;
  /** With `in_backlog`: « déjà dans le backlog : CAD-x ». */
  backlog_ref?: string | null;
  /** Drafted, or the existing one it was skipped for. */
  story_id?: number | null;
  /** With `failed`. */
  error?: string | null;
};

/** `GET /stories/batch/{run_id}` and `GET /stories/batch` (the latest): the batch's report, items in plan order. */
export type BatchReport = {
  run_id: number;
  status: BatchStatus;
  started_at: string;
  requested: number;
  lens?: string | null;
  drafted: number;
  skipped: number;
  failed: number;
  items: BatchItem[];
  /** `stopped` on the provider's rate limit or quota (rev 3); absent from an older API. */
  stopped_limit?: ProviderLimitView | null;
};

/**
 * The PO's decision at the review (ADR-127): a draft is approved, set aside (« Laisser de côté ») or regenerated; a
 * set-aside story is taken back (« Reprendre »). Editing is `api.editStory`.
 */
export type StoryAction = "approve" | "set_aside" | "take_back" | "regenerate";

/** `DELETE /stories/{id}` and `POST /stories/{id}/restore`: where the story stands after the call (ADR-114). */
export type StoryDeletion = {
  story_id: number;
  request_id: number | null;
  status: StoryStatus;
  deleted_at: string | null;
};
