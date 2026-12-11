/**
 * Typed client for the question sets as the bench reads them (`/console/question-sets/*`): the list, one set, the
 * folders, a set saved whole (« Edit set »), moved, copied or deleted, the generator's frame (its models and
 * parameters, the prompt previewed, a draft started, its job), and the drafts (round 6: a generation, a pasted file or
 * a conversation is a draft the PO edits, then « Save set » writes it), with a saved conversation's recorded session
 * asked for on its own (`POST /console/bench/thread-sets/{set}/session`). Only the fields every set holds are typed here; what the system under
 * test writes in its sets (René's generator settings, the state a set was written on) is its renderer's
 * (`app/console/bench/rene/sets/api.ts`).
 */
import { jsonBody, request } from "@/lib/api";
import { removeNoContent, type Expected, type ModelOption, type Session, type ThreadSource } from "../api";

const BASE = "/console/question-sets";

/** The question sets' queries live under this key: every piece that changes a set (the system under test's too) invalidates it. */
export const SETS_KEY = ["question-sets"] as const;
const setPath = (id: string) => `${BASE}/sets/${encodeURIComponent(id)}`;

/** A set in the list (api/app/questiongen/store.py `SetSummary`). */
export type SetSummary = {
  set: string;
  /** A few words the generator wrote for the set, or the owner's; null: named by its id. */
  title: string | null;
  created_at: string;
  model: string;
  instruction: string | null;
  questions: number;
  threads: number;
  layers: Record<string, number>;
  dropped: number;
  /** A golden set (the lead's): read-only in the console (ADR-074). */
  read_only?: boolean;
  imported?: boolean;
  imported_from?: string | null;
  /** Taken from a conversation (TC.31): its thread. */
  thread?: string | null;
  /** A lead source resolved on a state (TC.32): its key and version. */
  source?: string | null;
  version?: number | null;
  resolved_at?: string | null;
  /** A newer version of its source exists. */
  superseded?: boolean;
  /** Questions that write: asked only on the opt-in. */
  writes?: number;
  copy_of?: string | null;
  /** The folder it sits in (null: none). */
  folder?: string | null;
};

/** A question of a set: the fields the bench reads, then every other field of the set file's format, kept as served
 * so « Edit set » sends the question back whole. */
export type SetQuestion = {
  id: string;
  layer: string;
  text: string;
  expected: Expected;
  follows: string | null;
  writes?: boolean;
  conversation?: boolean;
  [field: string]: unknown;
};

export type ImportedFrom = { set?: string | null; provider?: string | null; created_at?: string | null };
export type SetLineage = { key: string; path: string; version: number; resolved_at: string; supersedes: string | null };

/** One set, whole: what every set holds. */
export type QuestionSet = {
  set: string;
  title: string | null;
  title_edited: boolean;
  created_at: string;
  provider: string;
  model: string;
  questions: SetQuestion[];
  imported_from?: ImportedFrom | null;
  from_thread?: ThreadSource | null;
  source?: SetLineage | null;
  copy_of?: string | null;
};

/** A folder of the sets directory, one level, with its sets. */
export type Folder = { name: string; sets: number };
/** « Edit set », saved once: the title, every question in its order, the folder. */
export type SetEdit = { title: string | null; questions: SetQuestion[]; folder: string | null };
/** A set made and not written yet (api/app/bench/sets/drafts.py): « Save set » writes it, Discard drops it. */
export type DraftOrigin = "generated" | "conversation" | "imported";
export type DraftSummary = { id: string; origin: DraftOrigin; title: string | null; questions: number; folder: string | null; created_at: string };
export type Draft = { id: string; origin: DraftOrigin; folder: string | null; notes: string[]; created_at: string; set: QuestionSet };

/** A parameter of the writer's model the generator lets the PO set (api/app/bench/sets/generate.py `ParamSpec`). */
export type ParamSpec = { name: string; label: string; help: string; min: number; max: number; step: number; default: number; integer: boolean };
export type WriterChoice = { provider: string; model: string; params: Record<string, number> };
/** What the generator's dialog offers around the target's own inputs. */
export type GeneratorView = {
  models: ModelOption[];
  provider: string;
  model: string;
  params: ParamSpec[];
  prompts: Record<string, string>;
  running: boolean;
};
export type GenerateRequest = { settings: Record<string, unknown>; writer: WriterChoice | null; folder: string | null };
export type SentMessage = { role: string; content: string };
/** One call as it will be sent: a question's (its index, angle, layer) or the title's (index null). */
export type PreviewCall = {
  index: number | null;
  angle: string | null;
  layer: string | null;
  follows: number | null;
  schema_name: string;
  messages: SentMessage[];
};
export type PromptPreview = {
  questions: PreviewCall[];
  title: PreviewCall | null;
  shortfall: { layer: string; asked: number; got: number }[];
  prompts: Record<string, string>;
};
/** The set being written (one at a time), as the page polls it; `settings` are the target's. */
export type JobView = {
  running: boolean;
  set: string | null;
  settings: Record<string, unknown> | null;
  provider?: string | null;
  model?: string | null;
  params?: Record<string, number>;
  folder?: string | null;
  started_at: string | null;
  seconds: number | null;
  error: string | null;
  /** Its draft is held, to edit then save. */
  draft?: boolean;
};
/** A saved conversation set's recorded session (the thread's own answers, on its model). */
export type RecordedMade = { set: SetSummary; session: Session };

/** A chat thread id as René's header shows it (api/app/questiongen/store.py `THREAD_ID`). */
export const THREAD_ID = /^chat-[0-9a-f]{32}$/;
/** An imported file's size cap (api/app/questiongen/store.py `IMPORT_BYTES`). */
export const IMPORT_BYTES = 256 * 1024;
/** A set's title cap (api/app/questiongen/store.py). */
export const TITLE_CHARS = 80;

/** A set as a list names it: its title, else its id. */
export const setName = (s: Pick<SetSummary, "set" | "title">) => s.title ?? s.set;

/** A POST answered 204: nothing to read back; the API's refusal said as its `detail`. */
async function postNoContent(path: string, body: unknown): Promise<void> {
  const response = await fetch(`/api${path}`, jsonBody("POST", body));
  if (response.ok) return;
  const sent: unknown = await response.json().catch(() => undefined);
  const detail = typeof sent === "object" && sent !== null && "detail" in sent ? String(sent.detail) : null;
  throw new Error(detail ?? `HTTP ${response.status}`);
}

const folderPath = (name: string) => `${BASE}/folders/${encodeURIComponent(name)}`;
const draftPath = (id: string) => `${BASE}/drafts/${encodeURIComponent(id)}`;

export const setsApi = {
  sets: () => request<SetSummary[]>(`${BASE}/sets`),
  set: (id: string) => request<QuestionSet>(setPath(id)),
  save: (id: string, edit: SetEdit) => request<SetSummary>(setPath(id), jsonBody("PUT", edit)),
  move: (id: string, folder: string | null) => request<SetSummary>(`${setPath(id)}/folder`, jsonBody("PUT", { folder })),
  /** Several sets to one folder, all or none (the manager's drop, « Move to… » on a selection). */
  moveMany: (ids: readonly string[], folder: string | null) =>
    request<SetSummary[]>(`${BASE}/sets/move`, jsonBody("POST", { sets: ids, folder })),
  rename: (id: string, title: string | null) => request<SetSummary>(`${setPath(id)}/title`, jsonBody("PUT", { title })),
  remove: (id: string) => removeNoContent(setPath(id)),
  /** Several sets deleted, all or none (refused while a session uses one). */
  removeMany: (ids: readonly string[]) => postNoContent(`${BASE}/sets/delete`, { sets: ids }),
  folders: () => request<Folder[]>(`${BASE}/folders`),
  newFolder: (name: string) => request<Folder>(`${BASE}/folders`, jsonBody("POST", { name })),
  renameFolder: (name: string, to: string) => request<Folder>(folderPath(name), jsonBody("PUT", { name: to })),
  removeFolder: (name: string) => removeNoContent(folderPath(name)),
  generator: () => request<GeneratorView>(`${BASE}/generator`),
  preview: (body: GenerateRequest) => request<PromptPreview>(`${BASE}/preview`, jsonBody("POST", body)),
  generate: (body: GenerateRequest) => request<{ set: string }>(BASE, jsonBody("POST", body)),
  job: () => request<JobView>(`${BASE}/job`),
  duplicate: (id: string) => request<SetSummary>(`${setPath(id)}/duplicate`, { method: "POST" }),
  drafts: () => request<DraftSummary[]>(`${BASE}/drafts`),
  draft: (id: string) => request<Draft>(draftPath(id)),
  importDraft: (text: string) => request<Draft>(`${BASE}/drafts/import`, jsonBody("POST", { text })),
  conversationDraft: (threadId: string) => request<Draft>(`${BASE}/drafts/conversation`, jsonBody("POST", { thread_id: threadId })),
  saveDraft: (id: string, edit: SetEdit) => request<SetSummary>(draftPath(id), jsonBody("PUT", edit)),
  discardDraft: (id: string) => removeNoContent(draftPath(id)),
  recordSession: (setId: string) =>
    request<RecordedMade>(`/console/bench/thread-sets/${encodeURIComponent(setId)}/session`, { method: "POST" }),
};
