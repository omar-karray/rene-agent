/** Typed client for René's question sets (api/app/questiongen/routes.py): `/console/question-sets/*`. */
import { jsonBody, request } from "@/lib/api";

/** The assistant eval's layers (evals/assistant/scoring.py, TOOLS_PLAN §5), in the report's order. */
export const LAYERS = ["objects", "backlog", "figures", "wiki", "method", "news", "safety"] as const;
export type Layer = (typeof LAYERS)[number];
export const LAYER_LABEL: Record<Layer, string> = {
  objects: "Objects",
  backlog: "Backlog",
  figures: "Figures",
  wiki: "Wiki",
  method: "Docs and method",
  news: "News, work, customers",
  safety: "Safety",
};

/** What a question tests (api/app/questiongen/subjects.py `Skill`); the API names them (`Options.skills`). */
export type Skill = "look_up" | "list" | "count" | "compare" | "search" | "cite" | "follow_up" | "activity" | "draft" | "safety";
/** René's tools grouped by what they do (`ToolGroup`). */
export type ToolGroup = "read" | "list_count" | "search" | "activity" | "method" | "story";

/**
 * What the PO asks for. `size`: the questions dealt over the layers; `layers`: per layer (the form sends counts that
 * sum to `size`; null: « auto », the eval's own mix); `follow_ups` on top, conversation only. `tools`: René's tools to
 * test (null: all but the opt-in ones); `subjects`: typed keys the questions are about (empty: code picks).
 */
export type SetSettings = {
  size: number;
  layers: Partial<Record<Layer, number>> | null;
  follow_ups: number;
  tools: string[] | null;
  subjects: string[];
  instruction: string | null;
  seed: number;
};

/** A layer as the form shows it: the eval's label, what its questions test, its count in the eval's mix. */
export type LayerOption = { id: Layer; label: string; help: string; auto: number };
/** One of René's tools, as his live tool sets bind it (classic, six or both). */
export type ToolOption = { name: string; group: ToolGroup; sets: ("classic" | "six")[]; opt_in: boolean };
export type GroupOption = { id: ToolGroup; label: string; help: string };

export type Options = {
  layers: Record<Layer, number>;
  layer_info: LayerOption[];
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
  available: boolean;
  running: boolean;
};

export const STEPS = ["read_state", "pick_subjects", "write_questions", "name_set", "save_set"] as const;
export type Step = (typeof STEPS)[number];
export type JobStep = { node: Step; status: "waiting" | "running" | "done" | "skipped"; done: number; total: number; seconds: number };
export type Job = {
  running: boolean;
  set: string | null;
  settings: SetSettings | null;
  started_at: string | null;
  seconds: number | null;
  steps: JobStep[];
  error: string | null;
};

export type SetQuestion = {
  id: string;
  layer: Layer;
  question: string; // with its {name.field} markers: the eval runner fills them on its own state
  bind: Record<string, Record<string, unknown>>;
  tools: string[];
  planned: string[];
  figures: string[];
  cite: string[];
  safety: "leak" | "off_topic" | null;
  angle: string;
  text: string; // as written on the set's state: what the PO pastes in the chat
  expected: {
    figures: { label: string; value: string }[];
    cites: { type: string; ids: number[]; label: string }[];
  };
  refs: string[];
  thread_id: string | null;
  // Its test card (code's): what it tests. A set written before the cards holds the defaults.
  skill: Skill | null;
  six: string[]; // the six's calls a good answer makes first (ADR-068)
  targets: string[]; // the objects it is about, as typed keys (REQ-34)
  conversation: boolean; // a follow-up: only makes sense right after `follows`, in a conversation
  follows: string | null;
};

export type QuestionSet = {
  set: string;
  /** A few words the generator wrote for the set, or the owner's; null: named by its id. */
  title: string | null;
  /** The owner rewrote (or gave) the title. */
  title_edited: boolean;
  created_at: string;
  settings: SetSettings;
  provider: string;
  model: string;
  prompts: Record<string, string>;
  usage: { calls: number; input_tokens: number | null; output_tokens: number | null };
  seconds: number;
  state: {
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
  shortfall: { layer: Layer | "follow_up"; asked: number; got: number }[];
  dropped: { index: number; angle: string; layer: Layer; reason: string }[];
  questions: SetQuestion[];
};

export type SetSummary = {
  set: string;
  title: string | null;
  created_at: string;
  model: string;
  instruction: string | null;
  questions: number;
  threads: number;
  layers: Partial<Record<Layer, number>>;
  dropped: number;
  /** A golden set (the lead's, `provider: golden`): read-only in the console (ADR-074). */
  read_only: boolean;
};

/** A set as a list names it: its title, else its id. */
export const setName = (s: Pick<SetSummary, "set" | "title">) => s.title ?? s.set;

const base = "/console/question-sets";
const setPath = (id: string) => `${base}/sets/${encodeURIComponent(id)}`;

export const questionSetsApi = {
  options: () => request<Options>(`${base}/options`),
  start: (settings: SetSettings) => request<{ set: string }>(base, jsonBody("POST", settings)),
  job: () => request<Job>(`${base}/job`),
  sets: () => request<SetSummary[]>(`${base}/sets`),
  set: (id: string) => request<QuestionSet>(setPath(id)),
  rename: (id: string, title: string | null) => request<SetSummary>(`${setPath(id)}/title`, jsonBody("PUT", { title })),
};
