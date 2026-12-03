/**
 * Types of the product read and write endpoints (T7.0), as copilot-api answers them:
 * `/themes`, `/features` (app/catalog_routes.py), `/prioritize` (T5.3), `/stories` (app/stories_routes.py).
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
  feature_request: FeatureLink | null;
  quotes: Quote[];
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
