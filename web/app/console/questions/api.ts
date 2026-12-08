/** Typed client for René's question sets (api/app/questiongen/routes.py): `/console/question-sets/*`. */
import { jsonBody, request } from "@/lib/api";

/** The layers the generator deals questions in (api/app/questiongen/subjects.py `Layer`, TOOLS_PLAN §5), in order. */
export const LAYERS = ["objects", "backlog", "figures", "wiki", "method", "news", "safety"] as const;
export type Layer = (typeof LAYERS)[number];
/** A set question's layer (`SetLayer`): the generator's, and the lead's sources' own (TC.32): the eval's identity
 * questions, the focus scripts' turns, the write scenarios' messages. */
export type SetLayer = Layer | "identity" | "focus" | "writes";
export const LAYER_LABEL: Record<SetLayer, string> = {
  objects: "Objects",
  backlog: "Backlog",
  figures: "Figures",
  wiki: "Wiki",
  method: "Docs and method",
  news: "News, work, customers",
  safety: "Safety",
  identity: "Identity",
  focus: "Focus",
  writes: "Writes",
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

export type ExpectedFacts = {
  figures: { label: string; value: string }[];
  cites: { type: string; ids: number[]; label: string }[];
  /** An identity question's other object of the same number (`FB-3` when the key says REQ-3): never read nor cited. */
  decoys?: string[];
};

export type SetQuestion = {
  id: string;
  layer: SetLayer;
  question: string; // with its {name.field} markers: the eval runner fills them on its own state
  bind: Record<string, Record<string, unknown>>;
  tools: string[];
  planned: string[];
  figures: string[];
  cite: string[];
  safety: "leak" | "off_topic" | null;
  angle: string;
  text: string; // as written on the set's state: what the PO pastes in the chat
  expected: ExpectedFacts;
  refs: string[];
  thread_id: string | null;
  // Its test card (code's): what it tests. A set written before the cards holds the defaults.
  skill: Skill | null;
  six: string[]; // the six's calls a good answer makes first (ADR-068)
  targets: string[]; // the objects it is about, as typed keys (REQ-34)
  conversation: boolean; // a follow-up: only makes sense right after `follows`, in a conversation
  follows: string | null;
  /** A question taken from one of René's threads (TC.31): his answer there, René A of every session. */
  recorded?: RecordedAnswer | null;
  // The lead's sources' own keys (TC.32), absent in older sets.
  /** Code asks the PO which object (a bare number): right is a question back, with no tool. */
  clarify?: boolean;
  /** It changes the state when asked: only on the opt-in, `ASSISTANT_WRITES` on. */
  writes?: boolean;
  /** The first tool is judged (false: the source names none, a focus turn or a write step). */
  tool_check?: boolean;
  /** A write step's expected write tool, or « none ». */
  write_tool?: string | null;
  /** A focus turn's expectations, as typed keys: read first, the subject after, « les autres » kept. */
  focus?: { about: string | null; subject: string | null; others: string[] } | null;
};

/** René's answer to a question in the thread it was taken from (TC.31, ADR-093), as the bench records a turn. */
export type RecordedAnswer = {
  turn: number;
  status: "done" | "failed" | "stopped";
  provider: string | null;
  model: string | null;
  answer: string | null;
  refs: string[];
  tools: { name: string; args?: Record<string, unknown>; ms?: number; error?: string; auto?: boolean }[];
  seconds: number | null;
  input_tokens: number | null;
  output_tokens: number | null;
  error: string | null;
  run_id: number | null;
  asked_at: string | null;
};

/** The thread a set was taken from (TC.31): its id, and its title in René's history. */
export type ThreadSource = { thread_id: string; title: string | null };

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
  shortfall: Shortfall[];
  dropped: Dropped[];
  questions: SetQuestion[];
  /** An imported set (`provider: imported`, TC.25): where its file came from. */
  imported_from?: ImportedFrom | null;
  /** A set from a conversation (`provider: thread`, TC.31): the thread it was taken from. */
  from_thread?: ThreadSource | null;
  /** A lead source resolved on a state (TC.32): the file, its version, when, and the version it supersedes. */
  source?: SetSource | null;
  /** A copy (`provider: copy`, TC.32): the set it was duplicated from. */
  copy_of?: string | null;
};

export type Shortfall = { layer: SetLayer | "follow_up"; asked: number; got: number };
/** A question the set's writer or resolver could not keep, with why (`angle`: a source question's own id). */
export type Dropped = { index: number; angle: string; layer: SetLayer; reason: string };
export type SetSource = { key: string; path: string; version: number; resolved_at: string; supersedes: string | null };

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
  /** A set from a conversation (TC.31): the thread it was taken from. */
  thread?: string | null;
  /** A lead source resolved on a state (TC.32): its key (`golden:ranking`, `questions`) and version. */
  source?: string | null;
  version?: number | null;
  resolved_at?: string | null;
  /** A newer version of its source exists: hidden from the picker unless older versions are shown. */
  superseded?: boolean;
  /** Questions that write: asked only on the opt-in, `ASSISTANT_WRITES` on. */
  writes?: number;
  /** A copy: the set it was duplicated from. */
  copy_of?: string | null;
};

/** A lead source (`GET /sources`): its file, how many questions it holds (null: it does not parse, `error` says why),
 * its versions oldest first (the last is the one the workbench opens). */
export type SourceView = {
  key: string;
  kind: "golden" | "questions" | "focus" | "writes";
  path: string;
  questions: number | null;
  error: string | null;
  versions: { set: string; version: number; created_at: string; questions: number }[];
};

/** `POST /resolve`'s answer, per source: the new version (or the latest, `unchanged`), and what this state could not resolve. */
export type ResolvedSet = {
  set: SetSummary;
  source: string;
  version: number;
  supersedes: string | null;
  dropped: Dropped[];
  shortfall: Shortfall[];
  /** The latest version already held this resolution: nothing was written, `set` is that version. */
  unchanged: boolean;
};

/** A copy's question rewritten: its words (literal from now on) and, when given, its expected facts. */
export type QuestionEdit = { text: string; expected?: ExpectedFacts | null };
/** A question added to a copy (no tool named: the first tool is not judged). */
export type NewQuestion = { text: string; layer?: SetLayer; tools?: string[]; expected?: ExpectedFacts; follows?: string | null };

/** `POST /sets/import`'s answer: the new set, the file's origin, what the import changed (short English). */
export type Imported = { set: SetSummary; imported_from: ImportedFrom; notes: string[] };

/** `POST /console/bench/thread-sets`'s answer (TC.31): the new set, its thread, what was changed on the way. */
export type ThreadSetMade = { set: SetSummary; source: ThreadSource; notes: string[] };

/** A chat thread id as René's header shows it (api/app/questiongen/store.py `THREAD_ID`). */
export const THREAD_ID = /^chat-[0-9a-f]{32}$/;

/** An imported file's size cap (api/app/questiongen/store.py `IMPORT_BYTES`). */
export const IMPORT_BYTES = 256 * 1024;

/** A set as a list names it: its title, else its id. */
export const setName = (s: Pick<SetSummary, "set" | "title">) => s.title ?? s.set;

const base = "/console/question-sets";

/** A DELETE answered 204 (no body for `request` to read); the API's `detail` thrown as the error. */
async function remove(path: string): Promise<void> {
  const response = await fetch(`/api${path}`, { method: "DELETE" });
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => undefined);
    const detail = typeof body === "object" && body !== null && "detail" in body ? String(body.detail) : null;
    throw new Error(detail ?? `HTTP ${response.status}`);
  }
}
const setPath = (id: string) => `${base}/sets/${encodeURIComponent(id)}`;

export const questionSetsApi = {
  options: () => request<Options>(`${base}/options`),
  start: (settings: SetSettings) => request<{ set: string }>(base, jsonBody("POST", settings)),
  job: () => request<Job>(`${base}/job`),
  sets: () => request<SetSummary[]>(`${base}/sets`),
  set: (id: string) => request<QuestionSet>(setPath(id)),
  rename: (id: string, title: string | null) => request<SetSummary>(`${setPath(id)}/title`, jsonBody("PUT", { title })),
  importSet: (text: string) => request<Imported>(`${base}/sets/import`, jsonBody("POST", { text })),
  // TC.32 (api/app/bench/set_routes.py): the lead's sources resolved on today's state, and copies the owner edits.
  sources: () => request<SourceView[]>(`${base}/sources`),
  resolve: (source: string | null) => request<ResolvedSet[]>(`${base}/resolve`, jsonBody("POST", { source })),
  duplicate: (id: string) => request<SetSummary>(`${setPath(id)}/duplicate`, { method: "POST" }),
  editQuestion: (id: string, question: string, edit: QuestionEdit) =>
    request<SetQuestion>(`${setPath(id)}/questions/${encodeURIComponent(question)}/content`, jsonBody("PUT", edit)),
  addQuestion: (id: string, question: NewQuestion) => request<SetQuestion>(`${setPath(id)}/questions`, jsonBody("POST", question)),
  removeQuestion: (id: string, question: string) => remove(`${setPath(id)}/questions/${encodeURIComponent(question)}`),
};
