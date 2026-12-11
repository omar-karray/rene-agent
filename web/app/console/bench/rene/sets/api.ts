/**
 * René's side of the question sets (api/app/questiongen/routes.py, api/app/bench/targets/rene/set_routes.py): the
 * generator's options and job, a set as René's generator writes it (the state it read, its cost, what it dropped), and
 * the lead's sources resolved on today's state. The generic parts (the list, a rename, an import, a copy and its edits)
 * are the bench's own client (`components/bench/sets/api.ts`); only what knows René is here.
 */
import { jsonBody, request } from "@/lib/api";
import type { QuestionSet, SetSummary } from "@/components/bench/sets/api";

const BASE = "/console/question-sets";

/** The eval's layers (`subjects.Layer`), in its order. */
export type Layer = "objects" | "backlog" | "figures" | "wiki" | "method" | "news" | "safety";
/** A question's layer in a set: the eval's, or a lead source's own (identity, focus, writes). */
export type SetLayer = Layer | "identity" | "focus" | "writes";
/** What a question tests (`subjects.Skill`); the API names each (`Options.skills`). */
export type Skill = "look_up" | "list" | "count" | "compare" | "search" | "cite" | "follow_up" | "activity" | "draft" | "safety";
/** René's tools grouped by what they do (`subjects.ToolGroup`). */
export type ToolGroup = "read" | "list_count" | "search" | "activity" | "method" | "story";
/** The golden sets' areas, one file each (`subjects.Category`). */
export type Category =
  | "actions"
  | "activity"
  | "backlog"
  | "comparisons"
  | "conversation"
  | "figures"
  | "knowledge"
  | "method"
  | "objects"
  | "ranking"
  | "safety";

/**
 * What the PO asks the generator for. `size`: the questions dealt over the layers (`layers` per layer, counts that sum
 * to it; null: the eval's own mix); `follow_ups` on top. `categories`: the golden areas to deal from (null: all);
 * `tools`: René's tools to test (null: all but the opt-in ones); `subjects`: typed keys the questions are about.
 */
export type SetSettings = {
  size: number;
  layers: Partial<Record<Layer, number>> | null;
  follow_ups: number;
  /** Absent in a set written before the categories: all. */
  categories?: Category[] | null;
  tools: string[] | null;
  subjects: string[];
  instruction: string | null;
  seed: number;
};

export type LayerOption = { id: Layer; label: string; help: string; auto: number };
/** One of René's tools, as his live tool sets bind it (v1, the classic tools; v2, the six; or both). */
export type ToolOption = { name: string; group: ToolGroup; sets: string[]; opt_in: boolean };
export type GroupOption = { id: ToolGroup; label: string; help: string };
/** A golden area as a chip: the layers its questions are dealt in, and why it cannot be picked now. */
export type CategoryOption = {
  id: Category;
  label: string;
  help: string;
  layers: Layer[];
  angles: string[];
  /** Its questions are follow-ups: picked, the set needs follow-ups above 0. */
  follow_ups: boolean;
  available: boolean;
  why: string | null;
  /** What its golden file asks that the generator does not write. */
  golden_only: string | null;
};

export type Options = {
  layers: Record<Layer, number>;
  layer_info: LayerOption[];
  categories: CategoryOption[];
  tools: ToolOption[];
  groups: GroupOption[];
  skills: Record<Skill, string>;
  min_size: number;
  /** Questions in all, follow-ups included. */
  max_size: number;
  max_follow_ups: number;
  max_subjects: number;
  max_instruction: number;
  defaults: SetSettings;
  provider: string;
  model: string;
  running: boolean;
};

export type Step = "read_state" | "pick_subjects" | "write_questions" | "name_set" | "save_set";
export type JobStep = { node: Step; status: "waiting" | "running" | "done" | "skipped"; done: number; total: number; seconds: number };
/** The generator's one run (one at a time), polled while it runs. */
export type Job = {
  running: boolean;
  set: string | null;
  settings: SetSettings | null;
  started_at: string | null;
  seconds: number | null;
  steps: JobStep[];
  error: string | null;
  /** Its draft is held, to edit then « Save set » (round 6: a generation writes nothing by itself). */
  draft?: boolean;
};

export type Shortfall = { layer: SetLayer | "follow_up"; asked: number; got: number };
/** A question the writer or the resolver could not keep, with why. */
export type Dropped = { index: number; angle: string; layer: SetLayer; reason: string };

/** The state a set was written on, as René's data counted it then. */
export type SetState = {
  demo_now: string;
  analysis_run: number | null;
  prioritize_run: number | null;
  feedback: number;
  themes: number;
  requests: number;
  ranked: number;
  stories: number;
  backlog: number | null;
  accounts: number;
  sections: number;
};

/** A set whole, with what René's generator records beside its questions. */
export type ReneSet = QuestionSet & {
  settings: SetSettings;
  prompts: Record<string, string>;
  usage: { calls: number; input_tokens: number | null; output_tokens: number | null };
  seconds: number;
  state: SetState;
  shortfall: Shortfall[];
  dropped: Dropped[];
};

/** A lead source (`GET /sources`): its file, its questions (null: it does not parse), its versions oldest first. */
export type SourceView = {
  key: string;
  kind: string;
  path: string;
  questions: number | null;
  error: string | null;
  versions: { set: string; version: number; created_at: string; questions: number }[];
};

/** `POST /resolve`'s answer, per source: its new version (or the latest, `unchanged`), what this state could not resolve. */
export type ResolvedSet = {
  set: SetSummary;
  source: string;
  version: number;
  supersedes: string | null;
  dropped: Dropped[];
  shortfall: Shortfall[];
  unchanged: boolean;
};

export const reneSetsApi = {
  options: () => request<Options>(`${BASE}/options`),
  job: () => request<Job>(`${BASE}/job`),
  set: (id: string) => request<ReneSet>(`${BASE}/sets/${encodeURIComponent(id)}`),
  sources: () => request<SourceView[]>(`${BASE}/sources`),
  /** Every lead source (none named), a kind (`golden`) or one key (`golden:ranking`), as its next version. */
  resolve: (source: string | null) => request<ResolvedSet[]>(`${BASE}/resolve`, jsonBody("POST", { source })),
};
