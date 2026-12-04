/**
 * Types of the product read and write endpoints (T7.0), as copilot-api answers them:
 * `/themes`, `/features` (app/catalog_routes.py), `/triage` (app/triage_routes.py, TT.4), `/prioritize` (T5.3),
 * `/stories` (app/stories_routes.py).
 * The closed vocabularies are listed once here so the dictionaries (lib/i18n) can be typed against them.
 */

export const CHANNELS = ["email", "intake", "comment", "inapp"] as const;
export type Channel = (typeof CHANNELS)[number];
export const SEGMENTS = ["smb", "mid", "enterprise"] as const;
export type Segment = (typeof SEGMENTS)[number];

export type RequestKind = "feature" | "bug";
export type RequestStatus = "new" | "matched" | "in_backlog";

// ── Themes and feature requests ─────────────────────────────────────────────────────────────────────

export type FeatureLink = {
  id: number;
  title: string;
  kind: RequestKind;
  status: RequestStatus;
  matched_ref: string | null;
};

export type Quote = { feedback_id: number; text: string; channel: Channel; segment: Segment | null };

export type Theme = {
  id: number;
  label: string;
  summary: string;
  user_problem: string;
  size: number;
  accounts: number;
  channels: Partial<Record<Channel, number>>;
  /** The last 14 days against the 14 before, on the demo clock (T4.3, ADR-041); computed by the API. */
  trend: { recent: number; previous: number; spike: boolean };
  feature_request: FeatureLink | null;
  quotes: Quote[];
  /** Members flagged as instructions to an AI (TT.2, signal #7): whole text, counted in `size`, never scored. */
  flagged: Quote[];
};

export type Feature = {
  id: number;
  title: string;
  description: string;
  kind: RequestKind;
  status: RequestStatus;
  theme_id: number | null;
  evidence_count: number;
  matched_ref: string | null;
};

// ── Bug triage (TT.4, signal #9, ADR-042) ───────────────────────────────────────────────────────────

export const SEVERITIES = ["S1", "S2", "S3"] as const;
export type Severity = (typeof SEVERITIES)[number];

/**
 * `GET /triage`: one bug request, most severe first. Computed by the API on the demo clock; both screens join it by
 * `feature_request_id` and never compute a severity themselves.
 */
export type BugTriage = {
  feature_request_id: number;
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
/** The strategy lenses of the canon (`seed/world/strategy.yaml`, `lenses`); their names are in the dictionaries. */
export const LENSES = ["croissance_enterprise", "retention_smb"] as const;
export type Lens = (typeof LENSES)[number];

export type Overrides = {
  impact_level: ImpactLevel | null;
  effort_points: number | null;
  moscow: Moscow | null;
  note: string | null;
};

export type RankingItem = {
  rank: number;
  feature_request_id: number;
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
  rationale_stale: boolean;
  overrides: Overrides | null;
};

export type NotRanked = { feature_request_id: number; title: string; reason: string };

export type Ranking = {
  run_id: number | null;
  scored_at: string | null;
  lens: string | null;
  capacity: number;
  items: RankingItem[];
  excluded: NotRanked[];
  unscored: NotRanked[];
};

/**
 * The Priorisation screen's progress steps, in the PO's words (`ranking.progress.steps`), each with the `prioritize`
 * graph nodes it covers (api/app/graphs/prioritize.py), in graph order. `score` turns the model's Impact judgments
 * into RICE in code: for the PO it is the end of the impact assessment, so it shares that step.
 */
export const PRIORITIZE_STEPS = [
  { id: "collect", nodes: ["collect_candidates", "select_evidence"] },
  { id: "impact", nodes: ["llm_assess", "score"] },
  { id: "moscow", nodes: ["propose_moscow"] },
  { id: "ranking", nodes: ["moscow"] },
  { id: "explain", nodes: ["explain"] },
  { id: "save", nodes: ["save_scores"] },
] as const;
export type PrioritizeStep = (typeof PRIORITIZE_STEPS)[number]["id"];

/** `GET /prioritize/run`: the last prioritize run of the API process, so a reloaded page can follow it again. */
export type RunStatus = { run_id: number | null; running: boolean };

/** `PATCH /features/{id}/score`: any subset; `null` clears the PO's value for that field. */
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

export type StoryStatus = "draft" | "approved" | "pushed" | "rejected";

/** `GET /stories/{id}`. */
export type StoryView = {
  story_id: number;
  feature_request_id: number;
  status: StoryStatus;
  waiting: boolean;
  story: UserStory;
  plane_issue_id: string | null;
};

/** `POST /stories/draft` and `/stories/{id}/resume`. */
export type StoryOutcome = StoryView & {
  run_id: number;
  thread_id: string;
  plane_ref: string | null;
  export_key: string | null;
};

export type StoryAction = "approve" | "reject" | "regenerate";
