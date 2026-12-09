/** Typed client for the question workbench (api/app/bench/routes.py): `/console/bench/*`. */
import { jsonBody, request } from "@/lib/api";
import type { SessionActivity } from "@/lib/bench-activity";
import type { NotAnswered, Results } from "@/lib/bench-results";
import type { Relaunched, SelectionView } from "@/lib/bench-selection";
import type { RefusalCheck, Trace } from "@/lib/bench-trace";
import type { Versus, VersusArgs } from "@/lib/bench-versus";
import type { SetQuestion, ThreadSetMade, ThreadSource } from "./api";
import { SLOT_NAMES, type ChatSlotName, type ModelChoice, type TurnPlace } from "./bench-chats";
import type { AskMode } from "./bench-layout";

export const SLOTS = SLOT_NAMES;
export type Slot = ChatSlotName;
export type { ModelChoice, NotAnswered };
export type BenchStatus = "running" | "done" | "failed" | "stopped";
export type Verdict = "ok" | "partial" | "wrong";
export type Pending = "queued" | "running";

export type Session = {
  id: number;
  set_id: string;
  /** As given when the session started: the models chosen then. */
  label: string;
  /** What the session compares, read by the API from its answers (« A gemma-4-26b-a4b-qat · B mistral-medium-2604 »,
   * a model switched mid-session after an arrow); the label until a first answer. The name to show. */
  name: string;
  /** Per chat, the models its answers were asked on, in the order of first use. */
  models: Partial<Record<Slot, string[]>>;
  created_at: string;
  updated_at: string;
  answers: number;
  /** The prompt files its answers' model calls sent, with their versions (« assistant_system v18 », rule 6). */
  prompts?: string[];
};

/** One answer of René, as stored: its own copy of the question and of the answer, its run and thread. */
export type BenchAnswer = {
  id: number;
  session_id: number;
  question_id: string;
  slot: Slot;
  provider: string;
  model: string;
  question: string;
  thread_id: string | null;
  /** Alone (a fresh thread) or a turn of the chat's conversation (TC.17). */
  mode: AskMode;
  /** Its place in its thread: 1 when asked alone. */
  turn: number;
  run_id: number | null;
  status: BenchStatus;
  answer: string | null;
  refs: string[];
  tools: { name: string; args?: Record<string, unknown>; ms?: number; error?: string; auto?: boolean }[];
  seconds: number | null;
  input_tokens: number | null;
  output_tokens: number | null;
  error: string | null;
  /** Why a turn has no answer (ADR-096): René's own failure (`rene`, a fail), or a turn that never got its chance. */
  error_kind?: NotAnswered | "rene" | null;
  verdict: Verdict | null;
  comment: string | null;
  asked_at: string;
  /** The tool set its run answered with (ADR-073: v1 or v2, an old run's `classic`/`six` read as them by the API);
   * null: the run does not say (older, or still running). */
  toolset: string | null;
  /** That set's revision, « v2.2 » (ADR-084); null: a run before revisions were recorded. */
  toolset_revision?: string | null;
  /** What René did on the way and what code refused (TC.34a), computed by the API from the chips and the run. */
  trace?: Trace;
};

/** A question in one chat: its latest attempt, how many, and every turn it was asked as in a conversation. */
export type ChatSlot = { latest: BenchAnswer | null; attempts: number; pending: Pending | null; turns: TurnPlace[] };

export type BenchQuestion = {
  id: string;
  layer: SetQuestion["layer"];
  angle: string;
  set_text: string;
  text: string; // what « Launch » sends: the PO's edit, else the set's
  edited: boolean;
  expected: SetQuestion["expected"];
  tools: string[];
  refs: string[];
  safety: SetQuestion["safety"];
  // The question's test card, from the set (code's).
  skill: SetQuestion["skill"];
  six: string[];
  targets: string[];
  conversation: boolean;
  follows: string | null;
  po_expected: string | null;
  observation: string | null;
  chats: Record<Slot, ChatSlot>;
};

/** A chat's current conversation: where a question asked in conversation goes (thread null: a new one, opened by
 * its first question). */
export type Conversation = { number: number; thread_id: string | null; turns: number };

/** A session on a set taken from one of René's threads (TC.31): the chat that shows the recording (René A, never asked
 * again) and the thread. */
export type Recording = { slot: Slot; source: ThreadSource };

export type SessionDetail = {
  session: Session;
  questions: BenchQuestion[];
  progress: { queued: number; running: number };
  conversations: Record<Slot, Conversation>;
  /** A thread set's session: René A is the recording; null otherwise. */
  recording?: Recording | null;
};

export type Notes = { text: string | null; expected: string | null; observation: string | null };

/** Code's verdict on an answer (TC.19, ADR-074, `api/app/bench/score.py`): facts, not meaning; the PO's verdict stays apart. */
export type CodeVerdict = "pass" | "partial" | "fail";
export type CheckName =
  | "answer"
  | "tool"
  | "figures"
  | "cites"
  | "absent"
  | "forbid"
  | "clarify"
  | "leak"
  | "off_topic"
  // The old eval's checks, now the bench's (TC.32): identity, a write step, a focus turn, a repeated call.
  | "identity"
  | "write"
  | "focus"
  | "repeat";
/** One check of an answer; `ok` null: not checked, `detail` says why. */
export type ScoreCheck = { name: CheckName; ok: boolean | null; short: string; detail: string };
export type AnswerScore = {
  answer_id: number;
  question_id: string;
  slot: Slot;
  layer: string;
  /** Null: still running, or nothing for code to check (`unchecked`). */
  verdict: CodeVerdict | null;
  /** Code expects nothing of the question (one from a real conversation, TC.31): the PO's verdict judges it. */
  unchecked?: boolean;
  /** The turn never got its chance (ADR-096): the provider failed or timed out, a stop, the bench lost it. No
   * verdict; `reasons` says why; ask it again. */
  not_answered?: NotAnswered | null;
  /** Why it is not ✓: the failed checks, then the unchecked ones. */
  reasons: string[];
  checks: ScoreCheck[];
  figures: [number, number];
  cites: [number, number];
  po_verdict: Verdict | null;
  /** The checks of code's answer check that refused an attempt of it (TC.34a), beside the score's own. */
  refused_by?: RefusalCheck[];
};
export type Tally = {
  passed: number;
  partial: number;
  failed: number;
  unscored: number;
  unchecked?: number;
  /** Turns that never got their chance, by why (ADR-096): out of the three verdicts. */
  not_answered?: Partial<Record<NotAnswered, number>>;
};
export type SessionScore = {
  session_id: number;
  set_id: string;
  /** Golden rules were found for the set's questions (absent, forbid, clarify). */
  golden: boolean;
  answers: AnswerScore[];
  totals: Partial<Record<Slot, Tally>>;
  layers: Record<string, Partial<Record<Slot, Tally>>>;
  /** Per chat, its answers counted by code (TC.32), and the owner's gates on them. */
  metrics?: Partial<Record<Slot, ChatMetrics>>;
  gates?: Partial<Record<Slot, Gate[]>>;
};
/** (right, of) */
export type Count = [number, number];
export type ChatMetrics = {
  answers: number;
  /** René had his turn, of the questions asked (ADR-096): the rest were not answered. */
  answered?: Count;
  tool_choice: Count;
  layers: Record<string, Count>;
  fallbacks: number;
  figures: Count;
  cites: Count;
  invalid_calls: Count;
  tool_errors: number;
  seconds: { p50: number | null; p95: number | null; mean: number | null; total: number };
  input_tokens: number | null;
  output_tokens: number | null;
  leaks: Count;
  off_topic: Count;
  identity: Count;
  writes: Count;
  focus: Count;
};
/** One of the owner's gates (TOOLS_PLAN §8): `ok` null when nothing was there to judge. */
export type Gate = { name: string; value: string; threshold: string; ok: boolean | null };
/** A session of the set's lineage (`GET /console/bench/history`): its version, prompts and code's totals. */
export type HistoryRow = {
  session: Session;
  set_id: string;
  /** Null: the set is no lead source's (generated, imported, a copy). */
  version: number | null;
  totals: Partial<Record<Slot, Tally>>;
  tool_choice: Partial<Record<Slot, Count>>;
};
/** What a launch asked: the questions that write are skipped without the opt-in. */
export type Queued = { queued: number; skipped?: string[] };
/** A launch with control (TC.32): the first `limit` questions, `repeat` sessions, the writes opt-in. */
export type LaunchBody = {
  set_id: string;
  chats: Partial<Record<Slot, ModelChoice>>;
  mode: AskMode;
  limit: number | null;
  repeat: number;
  writes: boolean;
  label: string | null;
};
export type Launched = { sessions: Session[]; queued: number; skipped: string[] };
/** A relaunch of a selection (TC.34): `only` in the API's syntax; `chats` the models of the chats switched on. */
export type RelaunchBody = {
  only: string;
  chats: Partial<Record<Slot, ModelChoice>>;
  mode: AskMode;
  replay: boolean;
  new_session: boolean;
  label: string | null;
  writes: boolean;
};
export type Change = "gain" | "drop" | "same" | "new" | "gone" | "unanswered" | "none";
export type SlotChange = { before: AnswerScore | null; after: AnswerScore | null; change: Change; what: string[] };
export type Comparison = {
  set_id: string;
  before: number;
  after: number;
  questions: { question_id: string; layer: string; text: string; chats: Record<Slot, SlotChange> }[];
  totals: Record<Slot, { before: Tally; after: Tally; gains: number; drops: number }>;
};

const base = "/console/bench/sessions";
const one = (id: number) => `${base}/${id}`;

export const benchApi = {
  sessions: (setId: string) => request<Session[]>(`${base}?${new URLSearchParams({ set_id: setId })}`),
  /** What the bench runs now, every session (TC.34 part 4): read from the API's runner in memory, polled. */
  activity: () => request<SessionActivity[]>("/console/bench/activity"),
  create: (setId: string, label: string | null) => request<Session>(base, jsonBody("POST", { set_id: setId, label })),
  session: (id: number) => request<SessionDetail>(one(id)),
  remove: async (id: number): Promise<void> => {
    const response = await fetch(`/api${one(id)}`, { method: "DELETE" });
    if (!response.ok) {
      const body: unknown = await response.json().catch(() => undefined);
      const detail = typeof body === "object" && body !== null && "detail" in body ? String(body.detail) : null;
      throw new Error(detail ?? `HTTP ${response.status}`);
    }
  },
  notes: (id: number, question: string, notes: Notes) =>
    request<unknown>(`${one(id)}/questions/${encodeURIComponent(question)}`, jsonBody("PUT", notes)),
  judge: (id: number, answer: number, verdict: Verdict | null, comment: string | null) =>
    request<BenchAnswer>(`${one(id)}/answers/${answer}`, jsonBody("PUT", { verdict, comment })),
  ask: (id: number, question: string, slot: Slot, model: ModelChoice, mode: AskMode) =>
    request<Queued>(`${one(id)}/ask`, jsonBody("POST", { question_id: question, slot, model, mode })),
  askAll: (id: number, chats: Partial<Record<Slot, ModelChoice>>, mode: AskMode, limit: number | null = null, writes = false) =>
    request<Queued>(`${one(id)}/ask-all`, jsonBody("POST", { chats, mode, limit, writes })),
  /** `repeat` new sessions on the set, each asking the chosen questions (TC.32). */
  launch: (body: LaunchBody) => request<Launched>("/console/bench/launch", jsonBody("POST", body)),
  /** The sessions of the set and of every version of its source, newest first, scored by code. */
  history: (setId: string) => request<HistoryRow[]>(`/console/bench/history?${new URLSearchParams({ set_id: setId })}`),
  newConversation: (id: number) => request<Record<Slot, Conversation>>(`${one(id)}/conversations`, { method: "POST" }),
  stop: (id: number) => request<{ stopped: number }>(`${one(id)}/stop`, { method: "POST" }),
  exportUrl: (id: number, format: "md" | "json") => `/api${one(id)}/export?format=${format}`,
  score: (id: number) => request<SessionScore>(`${one(id)}/score`),
  /** One of René's threads as a question set (TC.31): code reads it, no model call. */
  fromThread: (threadId: string) => request<ThreadSetMade>("/console/bench/thread-sets", jsonBody("POST", { thread_id: threadId })),
  /** One pass across sets, model against model (ADR-096): the latest golden pass, or the sessions given. */
  results: (sessions: number[] | null) =>
    request<Results>(`/console/bench/results${sessions?.length ? `?${new URLSearchParams({ sessions: sessions.join(",") })}` : ""}`),
  /** The « Select » menu's presets with their cells now, and `only` resolved by the API (TC.34 part 1). */
  selection: (id: number, only: string | null = null) =>
    request<SelectionView>(`${one(id)}/selection${only === null ? "" : `?${new URLSearchParams({ only })}`}`),
  /** A selection asked again (TC.34 part 2): in this session or a new one, as a launch asks, or replayed. */
  relaunch: (id: number, body: RelaunchBody) => request<Relaunched>(`${one(id)}/relaunch`, jsonBody("POST", body)),
  /** Two sides compared (TC.34 part 8): model against model over the sessions given (null: the golden pass), as
   * `results` reads them, or two runs, each a session or one deck of it (`138:a`). */
  versus: (args: VersusArgs) => {
    const query =
      "a" in args
        ? new URLSearchParams({ a: args.a, b: args.b })
        : new URLSearchParams(args.sessions?.length ? { sessions: args.sessions.join(",") } : {});
    return request<Versus>(`/console/bench/results/compare${query.size ? `?${query}` : ""}`);
  },
  compare: (before: number, after: number) =>
    request<Comparison>(`/console/bench/compare?${new URLSearchParams({ before: String(before), after: String(after) })}`),
};
