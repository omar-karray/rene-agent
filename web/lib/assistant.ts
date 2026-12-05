/**
 * The chat assistant's client (T8.1, ADR-044), shared by the product panel and the console bench: its types, its
 * calls, a pure reducer from server events to what a thread shows, and one hook that holds a thread.
 *
 * A turn runs on the API, not in the tab: `POST …/messages` starts it, `GET …/events` (server-sent events) follows it,
 * and the thread is read back from its checkpoint (`GET /assistant/threads/{id}`) after a reload. The reducer is
 * idempotent: an event whose `seq` was seen is ignored, and a `user` event replaces its turn from scratch, so
 * replaying a turn's events over what the checkpoint already showed never doubles a line.
 */
import { useCallback, useEffect, useMemo, useReducer, useRef, useState } from "react";
import { ApiError, jsonBody, request } from "./api";

// ── Contract (api/app/assistant_routes.py) ──────────────────────────────────────────────────────────

/** René's own rows: what a screen can select (api: `assistant_refs.RecordType`). */
export type RecordType = "feedback" | "request" | "theme" | "story";
/**
 * Every type an answer may cite (api: `assistant_refs.REF_TYPES`, ADR-054): René's rows, a backlog item in Plane
 * (`backlog:17` for CAD-17), and the types whose fetchers come with the next lanes (accounts, wiki and docs sections).
 */
export type RefType = RecordType | "backlog" | "account" | "wiki" | "doc";
export type Ref = { type: RefType; id: number };
export type Selection = { type: RecordType; id: number };
export type Page = "accueil" | "insights" | "priorisation" | "stories" | "flux" | "reglages" | "etat";
export type PageContext = { page: Page; selection?: Selection | null };

export type Phase = "queued" | "thinking" | "tool" | "answering" | "checking";
export type Status = { phase: Phase; tool?: string; step?: string };
export type ToolSummary = { count: number; ids: Partial<Record<RefType, number[]>> };
export type AnswerBody = {
  text: string;
  refs: Ref[];
  provider: string | null;
  model: string | null;
  seconds: number | null;
  fallback: boolean;
  at: string;
};
/**
 * A turn's tokens, as the provider reported them and the API summed them over the turn's model calls (`usage` event,
 * then the answer's entry). Null tokens: a call reported none, nothing to show. `context_tokens`: the largest prompt
 * of one call; `context_window`: the model's, null while no provider tells it.
 */
export type TurnUsage = {
  input_tokens: number | null;
  output_tokens: number | null;
  calls: number;
  context_tokens: number | null;
  context_window: number | null;
};
export type DoneReason = "answered" | "stopped" | "failed";

type Sequenced = { seq: number; run_id: number | null };
export type AssistantEvent = Sequenced &
  (
    | { type: "user"; index: number; text: string; at: string }
    | ({ type: "status" } & Status)
    // auto: code fetched it before the model, for an object the PO named (the prefetch, « trouvé par René »)
    | { type: "tool_call"; id: string; name: string; args: Record<string, unknown>; auto?: boolean }
    | {
        type: "tool_result";
        id: string;
        name: string;
        summary: ToolSummary;
        ms: number;
        story_id?: number;
        error?: string;
        auto?: boolean;
      }
    | { type: "token"; text: string }
    | { type: "reset"; reason: "check" | "fallback" }
    | ({ type: "answer" } & AnswerBody)
    | ({ type: "usage" } & TurnUsage)
    | { type: "error"; detail: string; retryable: boolean }
    | { type: "done"; reason: DoneReason }
  );
export const EVENT_TYPES = [
  "user",
  "status",
  "tool_call",
  "tool_result",
  "token",
  "reset",
  "answer",
  "usage",
  "error",
  "done",
] as const satisfies readonly AssistantEvent["type"][];

/** What a thread shows, in order. `tool.summary` is null while the tool runs; `pending` marks a message not sent yet. */
export type ChatEntry =
  | { kind: "user"; turn: number; text: string; at: string | null; pending?: boolean }
  | {
      kind: "tool";
      turn: number;
      id: string;
      name: string;
      args: Record<string, unknown>;
      summary: ToolSummary | null;
      ms?: number;
      story_id?: number;
      error?: string;
      auto?: boolean;
    }
  // run_id: from a live event only; usage: none for a fallback, nor for an answer older than the `usage` event
  | ({ kind: "answer"; turn: number; run_id?: number | null; usage?: TurnUsage | null } & AnswerBody)
  | { kind: "stopped"; turn: number; partial: string }
  | { kind: "error"; turn: number; detail: string; retryable: boolean; question: string | null };

export type ThreadState = {
  thread_id: string;
  running: boolean;
  turn_id: number | null;
  last_seq: number;
  entries: ChatEntry[];
  provider: string;
  can_chat: boolean;
};

export const MAX_QUESTION_CHARS = 2000; // api/app/graphs/assistant.py

/** Which frame started a conversation: René's window in the product, or the console's bench. */
export type ThreadOrigin = "product" | "console";

/** One conversation in the history (`GET /assistant/threads`, api/app/assistant_threads.py). */
export type ThreadSummary = {
  id: string;
  title: string;
  origin: ThreadOrigin | null; // null: started before origins were recorded
  created_at: string;
  updated_at: string;
  turns: number; // exchanges: one per question
};
export const TITLE_MAX = 80; // a renamed title, once trimmed (api/app/assistant_threads.py)

export const assistantApi = {
  createThread: (origin: ThreadOrigin = "product") =>
    request<{ thread_id: string }>("/assistant/threads", jsonBody("POST", { origin })),
  /** Newest activity first; `q`: a substring of the title or the text, case and accents ignored. */
  threads: (q: string, limit = 50) => {
    const params = new URLSearchParams({ limit: String(limit) });
    if (q.trim()) params.set("q", q.trim());
    return request<ThreadSummary[]>(`/assistant/threads?${params}`);
  },
  rename: (id: string, title: string) =>
    request<ThreadSummary>(`/assistant/threads/${encodeURIComponent(id)}`, jsonBody("PATCH", { title })),
  /** 204: the text is erased everywhere (checkpoint, history, the model calls' texts); 409 while a turn runs. */
  remove: async (id: string): Promise<void> => {
    const response = await fetch(`/api/assistant/threads/${encodeURIComponent(id)}`, { method: "DELETE" });
    if (response.ok) return;
    const body: unknown = await response.json().catch(() => undefined);
    const detail = typeof body === "object" && body !== null && "detail" in body ? String(body.detail) : null;
    throw new ApiError(response.status, detail ?? `HTTP ${response.status}`);
  },
  thread: (id: string) => request<ThreadState>(`/assistant/threads/${encodeURIComponent(id)}`),
  /** 202 at once: the turn runs on the API; 409 while one runs or on replay. */
  send: (id: string, text: string, context: PageContext | null) =>
    request<{ turn_id: number }>(
      `/assistant/threads/${encodeURIComponent(id)}/messages`,
      jsonBody("POST", context ? { text, context } : { text }),
    ),
  stop: (id: string) =>
    request<{ stopping: boolean }>(`/assistant/threads/${encodeURIComponent(id)}/turn`, { method: "DELETE" }),
  eventsUrl: (id: string) => `/api/assistant/threads/${encodeURIComponent(id)}/events`,
};

// ── Reducer ─────────────────────────────────────────────────────────────────────────────────────────

/** The running turn: its index (null until its `user` event), its run, its status and the answer streamed so far. */
export type Live = { turn: number | null; runId: number | null; status: Status | null; text: string };
export type ChatState = { entries: ChatEntry[]; live: Live | null; lastSeq: number };
export const EMPTY_CHAT: ChatState = { entries: [], live: null, lastSeq: 0 };

/** What the tab does itself, without a `seq`. */
export type LocalAction =
  | { type: "local:load"; entries: ChatEntry[] }
  | { type: "local:attach" } // a new subscription replays the current turn: its seqs count again
  | { type: "local:sent"; text: string }
  | { type: "local:send_failed"; text: string; detail: string; retryable: boolean }
  | { type: "local:lost" }; // the stream ended without `done` (API restarted): the checkpoint will say what is left

export type ChatAction = AssistantEvent | LocalAction;

function isPending(e: ChatEntry): boolean {
  return e.kind === "user" && e.pending === true;
}

function lastTurn(entries: readonly ChatEntry[]): number {
  return entries.reduce((n, e) => (isPending(e) ? n : Math.max(n, e.turn)), 0);
}

function liveTurn(state: ChatState): number {
  return state.live?.turn ?? lastTurn(state.entries);
}

const IDLE: Live = { turn: null, runId: null, status: null, text: "" };

export function reduce(state: ChatState, action: ChatAction): ChatState {
  switch (action.type) {
    case "local:load":
      return { ...state, entries: action.entries };
    case "local:attach":
      return { ...state, lastSeq: 0, live: state.live ?? IDLE };
    case "local:sent":
      return {
        ...state,
        entries: [...state.entries, { kind: "user", turn: lastTurn(state.entries) + 1, text: action.text, at: null, pending: true }],
        live: IDLE,
      };
    case "local:send_failed": {
      const entries = state.entries.filter((e) => !isPending(e));
      const error: ChatEntry = {
        kind: "error",
        turn: lastTurn(entries),
        detail: action.detail,
        retryable: action.retryable,
        question: action.text,
      };
      return { ...state, entries: [...entries, error], live: null };
    }
    case "local:lost":
      return { ...state, live: null };
  }

  if (action.seq <= state.lastSeq) return state; // seen: a replay or a reconnect
  const seen = { ...state, lastSeq: action.seq };
  const live = state.live ?? IDLE;
  const turn = liveTurn(state);

  switch (action.type) {
    case "user": {
      // The turn starts again from its first event: drop what the checkpoint or an earlier replay showed of it.
      const kept = state.entries.filter((e) => e.turn < action.index && !isPending(e));
      const user: ChatEntry = { kind: "user", turn: action.index, text: action.text, at: action.at };
      return { ...seen, entries: [...kept, user], live: { ...IDLE, turn: action.index, runId: action.run_id } };
    }
    case "status": {
      const { phase, tool, step } = action;
      return { ...seen, live: { ...live, status: { phase, tool, step } } };
    }
    case "tool_call": {
      const { id, name, args, auto } = action;
      const chip: ChatEntry = { kind: "tool", turn, id, name, args, summary: null, ...(auto ? { auto } : {}) };
      return { ...seen, entries: [...state.entries, chip] };
    }
    case "tool_result": {
      const { id, summary, ms, story_id, error } = action;
      const entries = state.entries.map((e) =>
        e.kind === "tool" && e.id === id && e.turn === turn ? { ...e, summary, ms, story_id, error } : e,
      );
      return { ...seen, entries };
    }
    case "token":
      return { ...seen, live: { ...live, text: live.text + action.text } };
    case "reset":
      return { ...seen, live: { ...live, text: "" } };
    case "answer": {
      const { text, refs, provider, model, seconds, fallback, at } = action;
      const answer: ChatEntry = {
        kind: "answer",
        turn,
        run_id: action.run_id,
        text,
        refs,
        provider,
        model,
        seconds,
        fallback,
        at,
      };
      return { ...seen, entries: [...state.entries, answer], live: { ...live, text: "", status: null } };
    }
    case "usage": {
      const { input_tokens, output_tokens, calls, context_tokens, context_window } = action;
      const usage: TurnUsage = { input_tokens, output_tokens, calls, context_tokens, context_window };
      const entries = state.entries.map((e) => (e.kind === "answer" && e.turn === turn ? { ...e, usage } : e));
      return { ...seen, entries };
    }
    case "error": {
      const question = [...state.entries].reverse().find((e) => e.kind === "user")?.text ?? null;
      const error: ChatEntry = { kind: "error", turn, detail: action.detail, retryable: action.retryable, question };
      return { ...seen, entries: [...state.entries, error] };
    }
    case "done": {
      const entries =
        action.reason === "stopped" ? [...state.entries, { kind: "stopped" as const, turn, partial: live.text }] : state.entries;
      return { ...seen, entries, live: null };
    }
  }
}

/** A turn whose tokens were all reported. */
export type CountedUsage = TurnUsage & { input_tokens: number; output_tokens: number };

function counted(usage: TurnUsage | null | undefined): usage is CountedUsage {
  return usage != null && usage.input_tokens !== null && usage.output_tokens !== null;
}

/**
 * What the composer bar shows: the last answer's tokens, and the thread's total over the answers whose tokens were
 * reported (how many is said beside it). Null when the last answer has none to show: not answered yet, a fallback
 * (code's, no model), or a provider that reported nothing. Sums only: the API's numbers, never an estimate.
 */
export function tokenUsage(entries: readonly ChatEntry[]): { last: CountedUsage; total: number; answers: number } | null {
  const answers = entries.filter((e): e is Extract<ChatEntry, { kind: "answer" }> => e.kind === "answer");
  const last = answers.at(-1);
  if (!last || last.fallback || !counted(last.usage)) return null;
  const reported = answers.map((a) => a.usage).filter(counted);
  const total = reported.reduce((sum, u) => sum + u.input_tokens + u.output_tokens, 0);
  return { last: last.usage, total, answers: reported.length };
}

/** The refs an answer may link to: its own (the API checked them against what the tools returned). */
export function refKey(ref: Ref): string {
  return `${ref.type}:${ref.id}`;
}

/** A link's scheme → its type: the reference grammar's (api: `assistant_refs.LINK_TYPE`). */
const LINK_TYPE: Readonly<Record<string, RefType>> = {
  fb: "feedback",
  request: "request",
  theme: "theme",
  story: "story",
  backlog: "backlog",
  account: "account",
  wiki: "wiki",
  doc: "doc",
};
/** The only link targets an answer may hold: `fb:12`, `request:34`, `backlog:17`… */
export const REF_HREF = new RegExp(`^(${Object.keys(LINK_TYPE).join("|")}):(\\d+)$`);

/** `[label](fb:12)` → the ref; any other target → null (the panel draws no link for it). */
export function parseRefHref(href: string | undefined): Ref | null {
  const match = REF_HREF.exec(href ?? "");
  if (!match) return null;
  return { type: LINK_TYPE[match[1]], id: Number(match[2]) };
}

// ── The hook ────────────────────────────────────────────────────────────────────────────────────────

export type Assistant = {
  threadId: string | null;
  chat: ChatState;
  running: boolean;
  /** The active provider can chat (replay cannot); null until the API said. */
  canChat: boolean | null;
  provider: string | null;
  send: (text: string, context: PageContext | null) => Promise<void>;
  stop: () => Promise<void>;
  /** Forgets the thread (the checkpoint stays on the API); the next message opens a new one. */
  reset: () => void;
  /** Makes another thread of the history the current one: its entries read back, its running turn followed.
   * False when the API no longer has it. */
  open: (threadId: string) => Promise<boolean>;
};

function readKey(key: string): string | null {
  try {
    return window.localStorage.getItem(key);
  } catch {
    return null;
  }
}

function writeKey(key: string, value: string | null): void {
  try {
    if (value === null) window.localStorage.removeItem(key);
    else window.localStorage.setItem(key, value);
  } catch {
    // storage disabled: the thread lasts for the page
  }
}

function detailOf(e: unknown): { detail: string; retryable: boolean } {
  if (e instanceof ApiError) return { detail: e.message, retryable: e.status !== 409 && e.status !== 422 };
  return { detail: e instanceof Error ? e.message : String(e), retryable: true };
}

/**
 * One thread, kept under `storageKey` in localStorage so a reload finds it again; its running turn is followed
 * wherever the tab goes while the component that holds the hook stays mounted (the product layout). `onEvent` sees
 * every server event as received (the console bench lists them). `origin` is recorded with each thread it creates.
 */
export function useAssistant(
  storageKey: string,
  onEvent?: (event: AssistantEvent) => void,
  origin: ThreadOrigin = "product",
): Assistant {
  const [chat, dispatch] = useReducer(reduce, EMPTY_CHAT);
  const [threadId, setThreadId] = useState<string | null>(null);
  const [server, setServer] = useState<{ canChat: boolean; provider: string } | null>(null);
  const source = useRef<EventSource | null>(null);
  const onEventRef = useRef(onEvent);
  useEffect(() => {
    onEventRef.current = onEvent;
  });

  const refresh = useCallback(async (id: string): Promise<ThreadState | null> => {
    try {
      const thread = await assistantApi.thread(id);
      setServer({ canChat: thread.can_chat, provider: thread.provider });
      return thread;
    } catch (e) {
      if (e instanceof ApiError && e.status === 404) return null;
      throw e;
    }
  }, []);

  const attach = useCallback(
    (id: string) => {
      source.current?.close();
      dispatch({ type: "local:attach" });
      const es = new EventSource(assistantApi.eventsUrl(id));
      source.current = es;
      const receive = (message: Event) => {
        if (!(message instanceof MessageEvent) || typeof message.data !== "string") {
          // The connection failed. CLOSED: refused for good (204, no turn here: the API restarted); else it retries.
          if (es.readyState === EventSource.CLOSED) {
            dispatch({ type: "local:lost" });
            void refresh(id)
              .then((t) => t && dispatch({ type: "local:load", entries: t.entries }))
              .catch(() => undefined); // the API is down too: the thread stays as shown until the next message
          }
          return;
        }
        const event = JSON.parse(message.data) as AssistantEvent;
        dispatch(event);
        onEventRef.current?.(event);
        if (event.type === "done") es.close();
      };
      // `error` is also the name of a server event: one listener sees both it and a failed connection.
      EVENT_TYPES.forEach((type) => es.addEventListener(type, receive));
    },
    [refresh],
  );

  // A reload: the stored thread, read back from its checkpoint, and its turn followed if one runs.
  useEffect(() => {
    const stored = readKey(storageKey);
    let cancelled = false;
    void (async () => {
      if (stored === null) {
        // No thread yet: still ask whether the provider can chat, through a thread that does not exist.
        const health = await request<{ active: string }>("/health/llm").catch(() => null);
        if (!cancelled && health) setServer({ canChat: health.active !== "replay", provider: health.active });
        return;
      }
      const thread = await refresh(stored).catch(() => null);
      if (cancelled) return;
      if (thread === null) {
        writeKey(storageKey, null);
        return;
      }
      setThreadId(stored);
      dispatch({ type: "local:load", entries: thread.entries });
      if (thread.running) attach(stored);
    })();
    return () => {
      cancelled = true;
      source.current?.close();
    };
  }, [storageKey, refresh, attach]);

  const send = useCallback(
    async (text: string, context: PageContext | null) => {
      dispatch({ type: "local:sent", text });
      let id = threadId;
      try {
        if (id === null) {
          id = (await assistantApi.createThread(origin)).thread_id;
          writeKey(storageKey, id);
          setThreadId(id);
        }
        await assistantApi.send(id, text, context);
        attach(id);
      } catch (e) {
        const { detail, retryable } = detailOf(e);
        dispatch({ type: "local:send_failed", text, detail, retryable });
        // 409: a turn of this thread runs (another tab, a lost stream) or the provider is replay. Show what the
        // API holds: the running turn, followed, rather than an error that hides it.
        if (id !== null && e instanceof ApiError && e.status === 409) {
          const thread = await refresh(id).catch(() => null);
          if (thread?.running) {
            dispatch({ type: "local:load", entries: thread.entries });
            attach(id);
          }
        }
      }
    },
    [threadId, storageKey, attach, refresh, origin],
  );

  const stop = useCallback(async () => {
    if (threadId === null) return;
    await assistantApi.stop(threadId).catch(() => undefined); // 409: it ended meanwhile; `done` says how
  }, [threadId]);

  const reset = useCallback(() => {
    source.current?.close();
    source.current = null;
    writeKey(storageKey, null);
    setThreadId(null);
    dispatch({ type: "local:load", entries: [] });
    dispatch({ type: "local:lost" });
  }, [storageKey]);

  const open = useCallback(
    async (id: string): Promise<boolean> => {
      if (id === threadId) return true;
      const thread = await refresh(id).catch(() => null);
      if (thread === null) return false;
      // The current turn, if any, goes on on the API: this tab only stops following it.
      source.current?.close();
      source.current = null;
      dispatch({ type: "local:lost" });
      writeKey(storageKey, id);
      setThreadId(id);
      dispatch({ type: "local:load", entries: thread.entries });
      if (thread.running) attach(id);
      return true;
    },
    [threadId, storageKey, refresh, attach],
  );

  return useMemo(
    () => ({
      threadId,
      chat,
      running: chat.live !== null,
      canChat: server?.canChat ?? null,
      provider: server?.provider ?? null,
      send,
      stop,
      reset,
      open,
    }),
    [threadId, chat, server, send, stop, reset, open],
  );
}
