/**
 * Typed client for the question sets as the bench reads them (`/console/question-sets/*`): the list, one set, a
 * rename, an import, a copy and its questions edited, and a real conversation taken as a set with its recorded session
 * (`POST /console/bench/thread-sets`, ADR-120). Only the fields every set holds are typed here; what the system under
 * test writes in its sets (René's generator settings, the state a set was written on) is its renderer's
 * (`app/console/bench/rene/sets/api.ts`).
 */
import { jsonBody, request } from "@/lib/api";
import { removeNoContent, type Expected, type Session, type ThreadSource } from "../api";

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
};

/** A question of a set, the fields the Sets page edits and shows. */
export type SetQuestion = {
  id: string;
  layer: string;
  text: string;
  expected: Expected;
  follows: string | null;
  writes?: boolean;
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

export type Imported = { set: SetSummary; imported_from: ImportedFrom; notes: string[] };
/** A conversation taken as a set, and its recorded session (the thread's own answers, on its model). */
export type ThreadSetMade = { set: SetSummary; source: ThreadSource; notes: string[]; session: Session };

export type QuestionEdit = { text: string; expected?: Expected | null };
export type NewQuestion = { text: string; follows?: string | null };

/** A chat thread id as René's header shows it (api/app/questiongen/store.py `THREAD_ID`). */
export const THREAD_ID = /^chat-[0-9a-f]{32}$/;
/** An imported file's size cap (api/app/questiongen/store.py `IMPORT_BYTES`). */
export const IMPORT_BYTES = 256 * 1024;
/** A set's title cap (api/app/questiongen/store.py). */
export const TITLE_CHARS = 80;

/** A set as a list names it: its title, else its id. */
export const setName = (s: Pick<SetSummary, "set" | "title">) => s.title ?? s.set;

export const setsApi = {
  sets: () => request<SetSummary[]>(`${BASE}/sets`),
  set: (id: string) => request<QuestionSet>(setPath(id)),
  rename: (id: string, title: string | null) => request<SetSummary>(`${setPath(id)}/title`, jsonBody("PUT", { title })),
  importSet: (text: string) => request<Imported>(`${BASE}/sets/import`, jsonBody("POST", { text })),
  duplicate: (id: string) => request<SetSummary>(`${setPath(id)}/duplicate`, { method: "POST" }),
  editQuestion: (id: string, question: string, edit: QuestionEdit) =>
    request<SetQuestion>(`${setPath(id)}/questions/${encodeURIComponent(question)}/content`, jsonBody("PUT", edit)),
  addQuestion: (id: string, question: NewQuestion) => request<SetQuestion>(`${setPath(id)}/questions`, jsonBody("POST", question)),
  removeQuestion: (id: string, question: string) => removeNoContent(`${setPath(id)}/questions/${encodeURIComponent(question)}`),
  fromThread: (threadId: string) =>
    request<ThreadSetMade>("/console/bench/thread-sets", jsonBody("POST", { thread_id: threadId })),
};
