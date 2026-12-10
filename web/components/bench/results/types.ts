/**
 * The shapes of Results (ADR-096, ADR-120): `GET /console/bench/results` (api/app/bench/results.py) and
 * `GET /console/bench/results/compare` (api/app/bench/versus.py). Every number in them is the API's, counted by code
 * from the stored answers. What is the target's own (`target`: its figures over a group) stays `Record<string,
 * unknown>`, drawn by its renderer (`../target.tsx`).
 */
import type { GradeStats, NotAnswered, Tally, Verdict } from "../api";

export type TargetFigures = Record<string, unknown> | null;

/** A model that answered in the selection: `provider:model`, its short name, what its answers ran with. */
export type ModelRef = { key: string; provider: string; model: string; name: string; variants: string[] };

/** A session Results reads: its name and description, its model, the area (its set) it answers. */
export type SessionRef = {
  session_id: number;
  set_id: string;
  name: string;
  description: string | null;
  model: string;
  area: string;
  source: string | null;
  version: number | null;
  created_at: string;
};

/** What was read and how it was chosen: the target's pass (`default`) or the sessions given. */
export type Selection = { mode: "default" | "given"; line: string; sessions: SessionRef[]; missing: string[] };

export type Rates = {
  tally: Tally;
  asked: number;
  answered: number;
  judged: number;
  pass_rate: number | null;
  pass_or_partial_rate: number | null;
  grades: GradeStats;
};
export type ModelResult = Rates & { model: string; timeouts: number };
export type AreaRow = {
  session_id: number;
  set_id: string;
  area: string;
  version: number | null;
  models: Record<string, Rates>;
  target?: Record<string, TargetFigures>;
};
export type LayerRow = { layer: string; models: Record<string, Rates> };
export type Missed = { session_id: number; question_id: string; answer_id: number; area: string; verdict: "fail" | "partial" };
export type CheckMisses = { check: string; count: number; questions: Missed[] };
export type Speed = {
  answers: number;
  p50: number | null;
  p95: number | null;
  mean: number | null;
  total: number;
  timeouts: number;
  input_tokens: number | null;
  output_tokens: number | null;
  input_per_answer: number | null;
  output_per_answer: number | null;
};
export type Coverage = {
  questions: number;
  asked: number;
  answered: number;
  not_answered: Partial<Record<NotAnswered, number>>;
  running: number;
  unasked: number;
  complete: boolean;
};
export type SessionCoverage = { session_id: number; area: string; models: Record<string, Coverage> };
/** `missing`: the selected sessions on a set this model has no session on. */
export type ModelCoverage = { sessions: number[]; missing: number[] };
export type AskAgain = { session_id: number; question_id: string; answer_id: number; area: string };
export type Unanswered = { model: string; kind: NotAnswered; cause: string; count: number; questions: AskAgain[] };
export type TrendPoint = {
  version: number;
  pass_rate: number | null;
  passed: number;
  judged: number;
  sessions: number[];
  partial: boolean;
  missing: string[];
};
export type TrendSeries = { model: string; points: TrendPoint[] };

export type Results = {
  selection: Selection;
  models: ModelRef[];
  summary: Record<string, ModelResult>;
  areas: AreaRow[];
  layers: LayerRow[];
  why: Record<string, CheckMisses[]>;
  speed: Record<string, Speed>;
  target?: Record<string, TargetFigures>;
  completeness: SessionCoverage[];
  coverage: Record<string, ModelCoverage>;
  complete: boolean;
  unanswered: Unanswered[];
  trend?: TrendSeries[];
  trend_note?: string | null;
};

// ── The comparison ──────────────────────────────────────────────────────────────────────────────────────────────

export type SideKey = "a" | "b";
export const SIDE_KEYS: readonly SideKey[] = ["a", "b"];

/** A side: a model over the selection, or one session (its name, its description). */
export type Side = {
  key: SideKey;
  label: string;
  description: string | null;
  models: string[];
  provider: string | null;
  variants: string[];
  sessions: number[];
};
export type SideTally = {
  passed: number;
  partial: number;
  failed: number;
  not_answered: number;
  judged: number;
  pass_rate: number | null;
  grades: GradeStats;
};
/** One side's answer to a question: code's verdict and the PO's grade, side by side, never merged. */
export type Cell = {
  session_id: number;
  set_id: string;
  question_id: string;
  answer_id: number;
  model: string;
  verdict: Verdict | null;
  not_answered: NotAnswered | null;
  reasons: string[];
  grade: number | null;
  comment: string | null;
};
export type VersusQuestion = { key: string; label: string; text: string; group: string; a: Cell | null; b: Cell | null; change: string | null };
export type Group = { name: string; a: SideTally; b: SideTally; questions: VersusQuestion[]; changed: string[] };
export type Diff = { passed: number; partial: number; failed: number; not_answered: number };
export type Versus = {
  mode: "pass" | "sessions";
  line: string;
  sides: Side[];
  group_by: "area" | "layer";
  totals: Record<SideKey, SideTally>;
  diff: Diff;
  groups: Group[];
  changed: VersusQuestion[];
  target: Partial<Record<SideKey, TargetFigures>>;
};

/** What the comparison asks: model against model over the selection (null: the default pass), or two sessions. */
export type VersusArgs = { sessions: number[] | null } | { a: number; b: number };
