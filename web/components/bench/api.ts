/**
 * Typed client for the bench core (api/app/bench/routes/, ADR-120): `/console/bench/*`. A session is one model asked
 * a question set; its answers are graded 1 to 5 by the PO beside code's verdict. Nothing here knows the system under
 * test: what is its own (a turn's trace, its summary figures) comes as `Record<string, unknown>` and is drawn by its
 * renderer (`./target.tsx`).
 */
import { jsonBody, request } from "@/lib/api";

const BENCH = "/console/bench";

export type BenchMode = "alone" | "conversation";
export type AnswerStatus = "running" | "done" | "failed" | "stopped";
export type SessionState = "running" | "done" | "stopped";
export type Pending = "queued" | "running";
export type Verdict = "pass" | "partial" | "fail";
/** Why a turn never got its chance (ADR-096): kept out of every count. */
export type NotAnswered = "provider" | "timeout" | "stopped" | "interrupted";
export type ErrorKind = NotAnswered | "rene";

/** A model a session may run on, with why it cannot answer now (a key missing, not allowed). */
export type ModelOption = { provider: string; model: string; default?: boolean; refused?: string | null };

export type Session = {
  id: number;
  set_id: string;
  name: string;
  description: string | null;
  provider: string;
  model: string;
  mode: BenchMode;
  /** A real conversation's turns (a thread set's recording): never asked again. */
  recorded: boolean;
  created_at: string;
  updated_at: string;
  answers?: number;
};

/** Code's verdicts on each question's latest answer; not answered apart, by kind. */
export type Tally = {
  passed?: number;
  partial?: number;
  failed?: number;
  unscored?: number;
  unchecked?: number;
  not_answered?: Partial<Record<NotAnswered, number>>;
};

/** The PO's grades over the answered turns: mean, count per grade, share at 4 or more. */
export type GradeStats = {
  answered: number;
  graded: number;
  mean: number | null;
  counts: Record<string, number>;
  good_share: number | null;
};

/** One step of the PO's scale (served by the API, declared once in api/app/bench/grade.py). The API's emoji per step
 * is for other clients: the web draws a face per value (`grading/grade-icon.tsx`). */
export type Grade = { value: number; label: string };

export type SessionRow = Session & { state: SessionState; totals: Tally; grades: GradeStats; questions: number };

export type NewSessions = {
  set_id: string;
  provider: string;
  model?: string | null;
  mode?: BenchMode;
  questions?: string[] | null;
  limit?: number | null;
  writes?: boolean;
  repeat?: number;
  name?: string | null;
  description?: string | null;
  /** False: the session is made and nothing asked (the PO asks from the workbench). */
  launch?: boolean;
};
export type Launched = { sessions: Session[]; queued: number; skipped: string[] };

export type ExpectedFigure = { label: string; value: string };
export type ExpectedCite = { type: string; ids: number[]; label: string };
export type Expected = { figures?: ExpectedFigure[]; cites?: ExpectedCite[]; decoys?: string[] };

export type Latest = { answer_id: number; status: AnswerStatus; grade: number | null; seconds: number | null };

/** A question of the session's set, merged with the PO's notes and its attempts. */
export type QuestionView = {
  id: string;
  layer: string;
  angle: string;
  set_text: string;
  text: string;
  edited: boolean;
  expected: Expected;
  tools: string[];
  refs: string[];
  safety: string | null;
  skill: string | null;
  targets: string[];
  writes: boolean;
  conversation: boolean;
  follows: string | null;
  fresh: boolean;
  po_expected: string | null;
  observation: string | null;
  attempts: number;
  latest: Latest | null;
  pending: Pending | null;
};

export type ThreadSource = { thread_id: string; title?: string | null };

export type SessionDetail = {
  session: Session;
  state: SessionState;
  set_title: string | null;
  questions: QuestionView[];
  progress: { queued: number; running: number };
  /** The current conversation's thread (conversation mode); null: a new one. */
  conversation: string | null;
  recording: ThreadSource | null;
};

export type CheckView = { name: string; ok: boolean | null; short: string; detail: string };

export type AnswerScore = {
  answer_id: number;
  question_id: string;
  layer: string;
  verdict: Verdict | null;
  reasons: string[];
  checks: CheckView[];
  facts?: Record<string, unknown>;
  unchecked?: boolean;
  not_answered?: NotAnswered | null;
  grade?: number | null;
  comment?: string | null;
};

export type Answer = {
  id: number;
  session_id: number;
  question_id: string;
  provider: string;
  model: string;
  question: string;
  thread_id: string | null;
  turn: number;
  run_id: number | null;
  status: AnswerStatus;
  answer: string | null;
  refs: string[];
  tools: Record<string, unknown>[];
  seconds: number | null;
  input_tokens: number | null;
  output_tokens: number | null;
  error: string | null;
  error_kind?: ErrorKind | null;
  grade?: number | null;
  comment?: string | null;
  asked_at: string;
  /** What the target ran with (René: its tool set's revision), as the target says it. */
  variant?: string | null;
  tool_count: number;
};

/** An answer as the chat view draws it: its row and code's verdict (null: its question left the set). */
export type Turn = Answer & { score: AnswerScore | null };
export type Turns = { session: Session; turns: Turn[] };

export type CallRecord = {
  seq: number;
  node: string;
  model: string | null;
  system_sha: string | null;
  messages: Record<string, string>[];
  response: string | null;
  error: string | null;
  input_tokens: number | null;
  output_tokens: number | null;
  seconds: number;
};
export type RunCalls = { run_id: number; erased: boolean; calls: CallRecord[] };

/** A turn followed: its row, code's verdict, the target's own trace, the run's model calls and their prompts. */
export type Followed = {
  answer: Answer;
  score: AnswerScore | null;
  trace: Record<string, unknown> | null;
  run: RunCalls | null;
  prompts: Record<string, string>;
};

export type SessionScore = {
  session_id: number;
  set_id: string;
  answers: AnswerScore[];
  totals: Tally;
  layers: Record<string, Tally>;
  grades: GradeStats;
  /** The target's own figures over the scored answers (René: metrics, gates, tools). */
  target?: Record<string, unknown> | null;
};

export type Preset = "all" | "not_asked" | "not_answered" | "fail" | "partial" | "not_pass";
export type Skip = { question: string; why: string };
export type SelectionView = {
  presets: { name: Preset; label: string; questions: string[]; pending: number }[];
  layers: string[];
  resolved?: { questions: string[]; skipped: Skip[] } | null;
};
export type Relaunch = {
  only?: string;
  layer?: string | null;
  replay?: boolean;
  new_session?: boolean;
  name?: string | null;
  description?: string | null;
  writes?: boolean;
};
export type Relaunched = { session: Session; queued: number; questions: string[]; followed: string[]; skipped: Skip[] };

export type Notes = { text?: string | null; expected?: string | null; observation?: string | null };
export type NoteView = Notes & { question_id: string; updated_at: string };
export type Grading = { grade?: number | null; comment?: string | null };

export type SessionActivity = { session_id: number; set_id: string; queued?: number; running?: number };

export type SessionFilter = { set_id?: string; provider?: string; model?: string; text?: string };

/** A DELETE answered 204 (`request` reads a JSON body, so it would throw on the empty one); the API's `detail`
 * thrown as the error otherwise. */
export async function removeNoContent(path: string): Promise<void> {
  const response = await fetch(`/api${path}`, { method: "DELETE" });
  if (response.ok) return;
  const body: unknown = await response.json().catch(() => undefined);
  const detail = typeof body === "object" && body !== null && "detail" in body ? String(body.detail) : null;
  throw new Error(detail ?? `HTTP ${response.status}`);
}

function query(params: Record<string, string | undefined>): string {
  const kept = Object.entries(params).filter((e): e is [string, string] => e[1] !== undefined && e[1] !== "");
  return kept.length ? `?${new URLSearchParams(kept).toString()}` : "";
}

export const benchApi = {
  models: () => request<ModelOption[]>(`${BENCH}/models`),
  grades: () => request<Grade[]>(`${BENCH}/grades`),
  activity: () => request<SessionActivity[]>(`${BENCH}/activity`),
  sessions: (filter: SessionFilter = {}) => request<SessionRow[]>(`${BENCH}/sessions${query(filter)}`),
  create: (body: NewSessions) => request<Launched>(`${BENCH}/sessions`, jsonBody("POST", body)),
  session: (id: number) => request<SessionDetail>(`${BENCH}/sessions/${id}`),
  describe: (id: number, body: { name?: string | null; description?: string | null }) =>
    request<Session>(`${BENCH}/sessions/${id}`, jsonBody("PATCH", body)),
  remove: (id: number) => removeNoContent(`${BENCH}/sessions/${id}`),
  ask: (id: number, questionId: string) =>
    request<{ queued: number; skipped?: string[] }>(`${BENCH}/sessions/${id}/ask`, jsonBody("POST", { question_id: questionId })),
  askAll: (id: number, body: { limit?: number | null; writes?: boolean } = {}) =>
    request<{ queued: number; skipped?: string[] }>(`${BENCH}/sessions/${id}/ask-all`, jsonBody("POST", body)),
  selection: (id: number, only?: string, layer?: string) =>
    request<SelectionView>(`${BENCH}/sessions/${id}/selection${query({ only, layer })}`),
  relaunch: (id: number, body: Relaunch) => request<Relaunched>(`${BENCH}/sessions/${id}/relaunch`, jsonBody("POST", body)),
  stop: (id: number) => request<{ stopped: number }>(`${BENCH}/sessions/${id}/stop`, { method: "POST" }),
  /** A question's notes, all three together; `keepalive`: sent as the page closes (the request outlives it). */
  notes: (id: number, questionId: string, body: Notes, init: { keepalive?: boolean } = {}) =>
    request<NoteView>(`${BENCH}/sessions/${id}/questions/${encodeURIComponent(questionId)}`, {
      ...jsonBody("PUT", body),
      ...init,
    }),
  /** An answer's grade and comment, both together (null clears); `keepalive` as for the notes. */
  grade: (id: number, answerId: number, body: Grading, init: { keepalive?: boolean } = {}) =>
    request<Answer>(`${BENCH}/sessions/${id}/answers/${answerId}`, { ...jsonBody("PUT", body), ...init }),
  score: (id: number) => request<SessionScore>(`${BENCH}/sessions/${id}/score`),
  turns: (id: number) => request<Turns>(`${BENCH}/sessions/${id}/turns`),
  trace: (answerId: number) => request<Followed>(`${BENCH}/answers/${answerId}/trace`),
  /** The export's URL, for a download link (`md` or `json`). */
  exportUrl: (id: number, format: "md" | "json") => `/api${BENCH}/sessions/${id}/export?format=${format}`,
};
