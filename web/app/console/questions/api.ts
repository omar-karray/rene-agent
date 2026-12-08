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
/** The golden sets' areas, one file each (`subjects.Category`, TC.26); the API lists them (`Options.categories`). */
export type Category =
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
 * What the PO asks for. `size`: the questions dealt over the layers; `layers`: per layer (the form sends counts that
 * sum to `size`; null: « auto », the eval's own mix); `follow_ups` on top, conversation only. `categories`: the golden
 * areas to deal from (null: all; a layer none of them serves stays at 0; « conversation » needs follow-ups). `tools`:
 * René's tools to test (null: all but the opt-in ones); `subjects`: typed keys the questions are about (empty: code
 * picks).
 */
export type SetSettings = {
  size: number;
  layers: Partial<Record<Layer, number>> | null;
  follow_ups: number;
  /** Absent in a set written before TC.26: all. */
  categories?: Category[] | null;
  tools: string[] | null;
  subjects: string[];
  instruction: string | null;
  seed: number;
};

/** A layer as the form shows it: the eval's label, what its questions test, its count in the eval's mix. */
export type LayerOption = { id: Layer; label: string; help: string; auto: number };
/** One of René's tools, as his live tool sets bind it (v1, the classic tools; v2, the six; or both). */
export type ToolOption = { name: string; group: ToolGroup; sets: ("v1" | "v2")[]; opt_in: boolean };
export type GroupOption = { id: ToolGroup; label: string; help: string };
/** A golden area as the form's chips show it: the layers its own questions are dealt in, what it leaves out. */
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
  /** An imported set (`provider: imported`, TC.25): where its file came from. */
  imported_from?: ImportedFrom | null;
};

/** Where an imported set came from, as its file said: its id (null: none, or not a set id), writer and date. */
export type ImportedFrom = { set: string | null; provider: string | null; created_at: string | null };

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
  /** Pasted or picked in the workbench (`provider: imported`, TC.25). */
  imported: boolean;
  /** The imported file's set id, when it held one. */
  imported_from: string | null;
};

/** `POST /sets/import`'s answer: the new set, the file's origin, what the import changed (short English). */
export type Imported = { set: SetSummary; imported_from: ImportedFrom; notes: string[] };

/** An imported file's size cap (api/app/questiongen/store.py `IMPORT_BYTES`). */
export const IMPORT_BYTES = 256 * 1024;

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
  importSet: (text: string) => request<Imported>(`${base}/sets/import`, jsonBody("POST", { text })),
};
