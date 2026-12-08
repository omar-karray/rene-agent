/**
 * Types of the product read and write endpoints (T7.0), as copilot-api answers them:
 * `/themes`, `/requests` (app/catalog_routes.py), `/triage` (app/triage_routes.py, TT.4), `/feedback`
 * (app/feedback_routes.py) and `/insights/summary` (app/insights_routes.py, T7.1), `/prioritize` (T5.3),
 * `/stories` (app/stories_routes.py).
 * The closed vocabularies are listed once here so the dictionaries (lib/i18n) can be typed against them.
 */

export const CHANNELS = ["email", "intake", "comment", "inapp"] as const;
export type Channel = (typeof CHANNELS)[number];
export const SEGMENTS = ["smb", "mid", "enterprise"] as const;
export type Segment = (typeof SEGMENTS)[number];

export type RequestKind = "feature" | "bug";
export type RequestStatus = "new" | "matched" | "in_backlog";

// ── Provenance (app/provenance.py): who wrote a text, for the « René » chip ─────────────────────────────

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
};

// ── One feedback and lists of them (T7.1, app/feedback_routes.py): the side sheet ──────────────────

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
};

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
export type Overrides = {
  impact_level: ImpactLevel | null;
  effort_points: number | null;
  moscow: Moscow | null;
  note: string | null;
};

export type RankingItem = {
  rank: number;
  request_id: number;
  title: string;
  matched_ref: string | null;
  reach: { value: number; accounts: number; by_segment: Partial<Record<Segment, number>>; weighted: boolean };
  impact: { level: ImpactLevel; value: number; justification: string; cited_feedback_ids: string[] };
  confidence: {
    value: number;
    level: string;
    items: number;
    channels: string[];
    volume_ok: boolean;
    channels_ok: boolean;
    agreement_ok: boolean;
    pressure_cap: boolean;
  };
  effort: { points: number; source: "points" | "tshirt"; tshirt: string | null };
  value: number;
  rice: number;
  quadrant: Quadrant;
  moscow: { proposed: Moscow; category: Moscow; reason: MoscowReason };
  flags: string[];
  relayed_by_staff: string[]; // feedback ids written by Cadenza staff for the account (TT.3, ADR-040)
  suspicious_excluded: string[]; // feedback ids set aside as instructions to an AI (TT.2, signal #7)
  rationale: string | null;
  rationale_cited_ids: string[]; // the feedback the explanation cites
  rationale_stale: boolean;
  overrides: Overrides | null;
  /**
   * The prioritize run whose model judged this item: Impact (level, justification, T-shirt), the MoSCoW proposal and
   * the rationale. Reach, Confidence, points, RICE, rank, quadrant and the MoSCoW category are code's.
   */
  generated_by?: GeneratedBy | null;
};

export type NotRanked = { request_id: number; title: string; reason: string };

// ── One request, as its page reads it (TU.3, app/request_routes.py, app/evidence_routes.py) ─────────

/** A Plane work item: Plane's id, the reference the PO reads (CAD-12) and its page; both null until known. */
export type WorkItemLink = { id: string; ref: string | null; url: string | null };

/** Why a feature has no rank: the ranking's reasons, plus `no_evidence` (not even a candidate). */
export type UnrankedReason = "not_assessed" | "no_scorable_evidence" | "no_evidence";

/**
 * A request's priority, one of three by kind, never two: a feature ranked (its item exactly as `GET /prioritize`
 * shows it under the same lens), a feature not ranked and why, or a bug triaged (exactly as `GET /triage`).
 */
export type RequestPriority =
  | { state: "ranked"; lens: string | null; out_of: number; item: RankingItem }
  | { state: "unranked"; reason: UnrankedReason }
  | { state: "triaged"; triage: BugTriage };

export type StoryLink = { story_id: number; title: string; status: StoryStatus; plane: WorkItemLink | null };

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
  bugs_aside?: { reports: number; accounts: number; min_accounts: number } | null;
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

/** One committed category against its cumulative ceiling (Must ≤ 60 %, Must + Should ≤ 80 %, all ≤ 100 %). */
export type MoscowBudget = { category: Moscow; points: number; committed_cumulative: number; limit: number };

export type Ranking = {
  run_id: number | null;
  scored_at: string | null;
  lens: string | null;
  /** The capacity this ranking was computed with; `default_capacity` is the sprint's (strategy.yaml). */
  capacity: number;
  default_capacity: number;
  /** What the MoSCoW and value/effort views draw, computed by the API. */
  frameworks: {
    value_effort: { value_median: number; effort_median: number } | null;
    moscow: MoscowBudget[];
  };
  items: RankingItem[];
  excluded: NotRanked[];
  unscored: NotRanked[];
};

/**
 * The Priorisation page's progress steps, in the PO's words (`ranking.progress.steps`), each with the `prioritize`
 * graph nodes it covers (api/app/graphs/prioritize.py), in graph order. `score_rice` turns the model's Impact judgments
 * into RICE in code: for the PO it is the end of the impact assessment, so it shares that step.
 */
export const PRIORITIZE_STEPS = [
  { id: "collect", nodes: ["load_requests", "select_evidence"] },
  { id: "impact", nodes: ["assess_impact", "score_rice"] },
  { id: "moscow", nodes: ["propose_moscow"] },
  { id: "ranking", nodes: ["rank_requests"] },
  { id: "explain", nodes: ["explain_ranks"] },
  { id: "save", nodes: ["save_scores"] },
] as const;
export type PrioritizeStep = (typeof PRIORITIZE_STEPS)[number]["id"];

/** `GET /prioritize/run`: the last prioritize run of the API process, so a reloaded page can follow it again. */
export type RunStatus = { run_id: number | null; running: boolean };

/** `PATCH /requests/{id}/score`: any subset; `null` clears the PO's value for that field. */
export type ScorePatch = Partial<Overrides>;

// ── Stories (T6.4) ──────────────────────────────────────────────────────────────────────────────────

/** Bounds of `api/app/domain/story.py`, checked again by the API. */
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
};

export const STORY_STATUSES = ["draft", "approved", "pushed", "rejected"] as const;
export type StoryStatus = (typeof STORY_STATUSES)[number];

/** INVEST, as the critic judged it (api/app/domain/invest.py, T6.2): always the six criteria, in this order. */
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

/** Relative estimation (api/app/domain/estimation.py, T6.3): against the team's reference stories. */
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

/** `GET /stories?status=`: a light row, newest first. `invest_passed` null: no verdict. */
export type StoryListItem = {
  story_id: number;
  request_id: number;
  title: string;
  status: StoryStatus;
  waiting: boolean;
  points: number | null;
  invest_passed: boolean | null;
};

/**
 * `GET /stories/{id}`. `invest` / `estimate` null with a `…_failure`: the step failed and the story reached the PO
 * without it; null with no failure: a story drafted before the step existed.
 */
export type StoryView = {
  story_id: number;
  request_id: number;
  status: StoryStatus;
  waiting: boolean;
  story: UserStory;
  invest: InvestVerdict | null;
  invest_failure: string | null;
  estimate: Estimate | null;
  estimate_failure: string | null;
  plane_issue_id: string | null;
  /** Its work item's reference (CAD-185) and page; null when not pushed, or Plane cannot be read now. */
  plane_ref?: string | null;
  plane_url?: string | null;
  /** The run that drafted the current text, with the draft, revise, INVEST and estimate prompts. */
  generated_by?: GeneratedBy | null;
};

/**
 * `POST /stories/draft` and `/stories/{id}/resume`: the view without the request id (the caller knows it), with the
 * run, and Plane's readable ref and the export key after an approval (`GET /stories/{id}` has neither).
 */
export type StoryOutcome = Omit<StoryView, "request_id"> & {
  run_id: number;
  thread_id: string;
  plane_ref: string | null;
  export_key: string | null;
};

/** The view an outcome stands for, once the request id it was drafted for is known. */
export function outcomeView(outcome: StoryOutcome, requestId: number): StoryView {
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
    plane_url: outcome.plane_url ?? null,
    generated_by: outcome.generated_by ?? null,
  };
}

export type StoryAction = "approve" | "reject" | "regenerate";
