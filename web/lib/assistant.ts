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
import { useQueryClient, type QueryClient } from "@tanstack/react-query";
import { ApiError, jsonBody, request } from "./api";
import { invalidateAfterWrite, type WriteKind } from "./changes";
import { formatKey, parseKey, type KeyType } from "./keys";
import type { ChatChoice } from "./chat-choice";
import type { GuidedButton, GuidedEntry } from "./guided";
import { afterEntryOf, type AfterEntry } from "./heard";
import { skillEntryOf, skillRoutes, type SkillChange, type SkillEntry, type SkillRoute } from "./skill-switch";
import { parseLimit, type ProviderLimitView } from "./provider-limit";
import type { StoryLine, StoryProposal } from "./story-lines";
import type { WhatIfAsked } from "./plan";
import type { Channel, RequestKind, Segment, StoryStatus } from "./product";

// ── Contract (api/app/assistant/routes.py) ──────────────────────────────────────────────────────────

/** René's own rows: what a screen can select (api: `assistant.refs.RecordType`). */
export type RecordType = "feedback" | "request" | "theme" | "story";
/**
 * Every type an answer may cite (api: `assistant.refs.REF_TYPES`, ADR-054), each named by its typed key (lib/keys.ts):
 * René's rows, a backlog item in Plane (CAD-17), an account (ACC-05), a run (RUN-746: an analysis or a prioritization
 * the activity lines name, ADR-072), and a section of the Cadenza wiki or of René's docs (`wiki:123`, `doc:456`), which
 * keeps its scheme.
 */
export type RefType = RecordType | "backlog" | "account" | "run" | SectionType;
export type Ref = { type: RefType; id: number };
/** A section of the knowledge index cited by René: `wiki` (the Cadenza wiki) or `doc` (René's own docs site). */
export type SectionType = "wiki" | "doc";
export function isSection(ref: Ref | null): ref is Ref & { type: SectionType } {
  return ref?.type === "wiki" || ref?.type === "doc";
}
/**
 * One section of the knowledge index (`GET /knowledge/chunks/{id}`, api/app/retrieval/routes.py): what a wiki or docs
 * chip names (its heading, its page) and opens (`url`, the public page at the section, built by the API).
 */
export type KnowledgeSection = {
  id: number;
  source: "wiki" | "docs";
  lang: "fr" | "en";
  page_slug: string;
  page_title: string;
  heading: string;
  anchor: string;
  text: string;
  url_path: string;
  url: string;
  released_on: string | null;
  page_sections: { id: number; heading: string }[];
};
export type Selection = { type: RecordType; id: number };
export type Page = "accueil" | "insights" | "priorisation" | "stories" | "flux" | "reglages" | "etat";
export type PageContext = { page: Page; selection?: Selection | null };

export type Phase = "queued" | "thinking" | "tool" | "answering" | "checking";
export type Status = { phase: Phase; tool?: string; step?: string; feedback_id?: number };
/**
 * `links`: the pages the chips open, by ref key (`backlog:17` → the item in Plane), from the tool's own data. `labels`:
 * the words beside each key on the chips (a request's title, a feedback's account), read by code from the rows, by ref
 * key; absent in threads older than the chips (ADR-061, amended).
 */
export type ToolSummary = {
  count: number;
  ids: Partial<Record<RefType, number[]>>;
  links?: Record<string, string>;
  labels?: Record<string, string>;
  /** The filters a count or a list ran with, by canonical name (`days`, `channel`, `theme`…; lane E3b). */
  filters?: Record<string, string | number | boolean>;
};
/**
 * `clarify`: a question code wrote, not the model (a bare number that names several objects: « FB-382 ou REQ-382 ? »);
 * no provider, no model, its refs the candidates. Shown as code's, as a fallback is, without the fallback's warning.
 * `guided`: a step of « Analyser les retours » code ran (TC.37), drawn from its data, no model either.
 */
export type AnswerBody = {
  text: string;
  refs: Ref[];
  provider: string | null;
  model: string | null;
  seconds: number | null;
  fallback: boolean;
  clarify?: boolean;
  // René v2.3 (ADR-091): links to objects the turn never read, removed by code before the check (their words kept)
  dropped_links?: string[];
  // A fallback is now a question code asks; what each tool returned is folded under it, one line per call
  tools?: string[];
  guided?: GuidedEntry; // rev 2 layer 4b: the backlog's cleanup too (`flow: "cleanup"`, lib/cleanup.ts)
  // code's own answer after its draft on the PO's « oui » (rev 2 L5.1): the card's line, written in the PO's locale
  story_line?: StoryLine;
  /**
   * René logic 1: the turn's tools made change cards; code wrote their sentence (« Je vous propose de renommer le thème
   * TH-124 « … » en « … ». »), first in `text`; the rest of `text` is the model's why, if its check passed
   * (`answerParts`). Code's sentence is drawn neutral, the why violet.
   */
  proposed_line?: string;
  /** René logic 1: code's confirmation of a card decided since the PO's last message (« ok » after it): no model. */
  noted?: boolean;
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
    // context: the screen the message was sent from (« depuis REQ-12 »), null when none was sent
    | { type: "user"; index: number; text: string; at: string; context?: PageContext | null; button?: GuidedButton }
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
        bug_sheet_id?: number; // a bug's sheet René drafted (rev 2 layer 4b): the chat shows its card
        proposal_id?: number; // a change René proposed (ADR-063): the chat shows its card
        preview?: PreviewView; // a priority proposal's or a simulation's moves, computed by code (René v2.3)
        story_line?: StoryLine; // the line code writes under a story card (rev 2 layer 4b, lib/story-lines.ts)
        story_proposal?: StoryProposal; // René's card on a story: edit, reject, delete (rev 2 layer 4b)
        error?: string;
        auto?: boolean;
      }
    | { type: "token"; text: string }
    // René logic 1: code's sentence for the turn's cards, sent before the model's why streams (`proposed_line`)
    | { type: "line"; text: string }
    | { type: "reset"; reason: "check" | "fallback" }
    | ({ type: "answer" } & AnswerBody)
    | ({ type: "usage" } & TurnUsage)
    // a failed turn (ADR-081): `summary` the short line code wrote, `detail` the technical one; `turn` null when
    // the thread could not be written; `limit` the provider's rate limit or quota (rev 3, lib/provider-limit.ts)
    | { type: "error"; turn?: number | null; detail: string; summary?: string; retryable: boolean; limit?: ProviderLimitView | null }
    // the thread's skill changed in the turn: the chip follows it, no line is said (ADR-127 (1), lib/skill-switch.ts)
    | ({ type: "skill" } & SkillChange)
    | { type: "done"; reason: DoneReason }
  );
export const EVENT_TYPES = [
  "user",
  "status",
  "tool_call",
  "tool_result",
  "token",
  "line",
  "reset",
  "answer",
  "usage",
  "skill",
  "error",
  "done",
] as const satisfies readonly AssistantEvent["type"][];

/**
 * What a thread shows, in order. `tool.summary` is null while the tool runs; `pending` marks a message not sent yet;
 * `context` the screen a message was sent from; `button` the card's button the message is (a guided step's, TC.37):
 * the PO's decision kept as data, drawn as no bubble (ADR-127 (1), `chat-view.isCardClick`).
 */
export type ChatEntry =
  | {
      kind: "user";
      turn: number;
      text: string;
      at: string | null;
      pending?: boolean;
      context?: PageContext | null;
      button?: GuidedButton;
    }
  | {
      kind: "tool";
      turn: number;
      id: string;
      name: string;
      args: Record<string, unknown>;
      summary: ToolSummary | null;
      ms?: number;
      story_id?: number;
      bug_sheet_id?: number;
      proposal_id?: number;
      preview?: PreviewView;
      story_line?: StoryLine;
      story_proposal?: StoryProposal;
      error?: string;
      auto?: boolean;
    }
  // run_id: from a live event only; usage: none for a fallback, nor for an answer older than the `usage` event
  | ({ kind: "answer"; turn: number; run_id?: number | null; usage?: TurnUsage | null } & AnswerBody)
  | { kind: "stopped"; turn: number; partial: string }
  // a failed turn, kept in the thread since ADR-081 (`summary`: none from an older thread, nor for a refused POST);
  // `limit`: the provider's rate limit or quota (rev 3), the notice docked on the composer reads it again after a reload
  | {
      kind: "error";
      turn: number;
      detail: string;
      summary?: string | null;
      retryable: boolean;
      question: string | null;
      limit?: ProviderLimitView | null;
    }
  // René's « after » line, read again from the feed at each read of the thread (rev 2 layer 2, lib/heard.ts)
  | AfterEntry
  // a change of the thread's skill, kept for its record: drawn as nothing (ADR-127 (1), lib/skill-switch.ts)
  | SkillEntry;

export type ThreadState = {
  thread_id: string;
  running: boolean;
  turn_id: number | null;
  last_seq: number;
  entries: ChatEntry[];
  provider: string;
};

export const MAX_QUESTION_CHARS = 2000; // api/app/assistant/graph/state.py

/** Which frame started a conversation: René's window in the product, or the console's bench. */
export type ThreadOrigin = "product" | "console";

/** One conversation in the history (`GET /assistant/threads`, api/app/assistant/threads.py). */
export type ThreadSummary = {
  id: string;
  title: string;
  origin: ThreadOrigin | null; // null: started before origins were recorded
  created_at: string;
  updated_at: string;
  turns: number; // exchanges: one per question
};
export const TITLE_MAX = 80; // a renamed title, once trimmed (api/app/assistant/threads.py)

/** What `get_object` reads: every citable type, and a product module (its id a key, not a number). */
export type FocusType = RefType | "module";
export type FocusRef = { type: FocusType; id: number | string };
/**
 * An object of the focus, with its card: its key as René reads it (`REQ-34`; `wiki:12` for a page with no key,
 * ADR-060), a label and a few facts read by code from a tool's data.
 */
export type FocusItem = FocusRef & { ref: string; label: string | null; facts: Record<string, string | number | boolean> };
/**
 * What the conversation is about (`GET /assistant/threads/{id}/focus`, René v2 P1, ADR-061 amended): the subject is
 * the PO's: the object open in the panel, or one they named in a message (ADR-127 (2): no lock, a skill never pins it);
 * the working set is René's last list, kept for « les autres » and never shown. An edit sends the working set back as
 * it was read.
 */
export type ThreadFocus = {
  primary: FocusItem | null;
  working_set: FocusItem[];
  skill: SkillView | null;
};

/**
 * A skill René can work in (`GET /assistant/skills`, ADR-091): a method and a narrower set of tools that the PO starts
 * herself, with its command (`/organiser`) in the composer or the skill API. René never starts one.
 */
export type SkillView = {
  name: string;
  title: string;
  description: string;
  command: string;
  version: number;
};

/** Where a request goes when a hypothetical change is applied to the plan, computed by code (`ranking.preview`). */
export type MoveView = {
  request_id: number;
  key: string;
  title: string;
  before_position: number | null;
  after_position: number | null;
  before_category: string | null;
  after_category: string | null;
  crossed: "into_next_sprint" | "out_of_next_sprint" | null;
};

/** What a priority change would do to the plan: the cut line before and after, and the requests that move. */
export type PreviewView = {
  /** The what-if it answers, as René asked it: « Voir sur le plan » opens it on the screen. Absent from older threads. */
  request?: WhatIfAsked;
  lens: string;
  horizon: Record<string, unknown>;
  cut_line_before: number;
  cut_line_after: number;
  moves: MoveView[];
  /** After the change: the effort the PO pinned in the next sprint, and whether it exceeds the sprint (ADR-092). */
  pinned_points?: number;
  pinned_over_capacity?: boolean;
};
export const MAX_WORKING_SET = 20; // api/app/assistant/memory/focus.py

/** What the `@` picker offers (api/app/screens/picker.py), in its tie order. */
export type PickType = "request" | "theme" | "feedback" | "story" | "account";
/** A row's second line, read by code: each type fills its own fields, the others are null. */
export type RefHint = {
  kind: RequestKind | null; // a request's
  feedback: number | null; // a request's evidence
  requests: number | null; // a theme's requests
  channel: Channel | null; // a feedback's
  status: StoryStatus | null; // a story's
  segment: Segment | null; // an account's
};
/** One object the picker offers: its typed key (what picking it writes), its type, its label as the screens show it. */
export type RefOption = { ref: string; type: PickType; label: string | null; hint: RefHint };

/** A call to the skill API (`lib/skill-switch.ts` holds the routes): each answers the thread's focus. */
function skillCall(route: SkillRoute): Promise<ThreadFocus> {
  return request<ThreadFocus>(route.path, route.method === "DELETE" ? { method: "DELETE" } : jsonBody(route.method, route.body));
}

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
  /** The thread as the API keeps it, René's « after » lines read into the web's shape (a malformed one dropped). */
  thread: async (id: string): Promise<ThreadState> => {
    const thread = await request<ThreadState>(`/assistant/threads/${encodeURIComponent(id)}`);
    const entries = thread.entries.flatMap((e): ChatEntry[] => {
      if (e.kind === "skill") {
        const skill = skillEntryOf(e);
        return skill === null ? [] : [skill];
      }
      if (e.kind !== "after") return [e];
      const after = afterEntryOf(e);
      return after === null ? [] : [after];
    });
    return { ...thread, entries };
  },
  /**
   * 202 at once: the turn runs on the API; 409 while one runs, or when the chosen model cannot answer.
   * `choice`: the PO's own provider and model for the chat (`chat-model.ts`); none, the console's (ADR-062, TC.14).
   * `guided`: the button of a guided entry the PO pressed (TC.37); `text` is what her message shows.
   */
  send: (
    id: string,
    text: string,
    context: PageContext | null,
    choice: ChatChoice | null = null,
    guided: GuidedButton | null = null,
  ) =>
    request<{ turn_id: number }>(
      `/assistant/threads/${encodeURIComponent(id)}/messages`,
      jsonBody("POST", {
        text,
        ...(context ? { context } : {}),
        ...(choice ? { provider: choice.provider, ...(choice.model ? { model: choice.model } : {}) } : {}),
        ...(guided ? { guided } : {}),
      }),
    ),
  stop: (id: string) =>
    request<{ stopping: boolean }>(`/assistant/threads/${encodeURIComponent(id)}/turn`, { method: "DELETE" }),
  eventsUrl: (id: string) => `/api/assistant/threads/${encodeURIComponent(id)}/events`,
  focus: (id: string) => request<ThreadFocus>(`/assistant/threads/${encodeURIComponent(id)}/focus`),
  /** The next turn reads it; 422 (in French) when an object does not exist, 409 while a turn runs. */
  setFocus: (id: string, primary: FocusRef | null, workingSet: FocusRef[]) =>
    request<ThreadFocus>(
      `/assistant/threads/${encodeURIComponent(id)}/focus`,
      jsonBody("PUT", { primary, working_set: workingSet.slice(0, MAX_WORKING_SET) }),
    ),
  /** The skills the composer's `/` menu offers (ADR-091). */
  skills: () => request<SkillView[]>("/assistant/skills"),
  /** Starts a skill in the thread (`target`: a key, REQ-12 or TH-3), unpinned unless `pinned`; 404 unknown skill, 409
   * while a turn runs, 422 a bad target. */
  startSkill: (id: string, name: string, options?: { target?: string }) =>
    skillCall(skillRoutes.start(id, name, options)),
  /** « Quitter »: the thread leaves its skill; 409 while a turn runs. */
  leaveSkill: (id: string) => skillCall(skillRoutes.leave(id)),
  /** The `@` picker: an exact key or number first, then by words; `q` empty, the first few of each type. */
  refs: (q: string) => request<RefOption[]>(`/assistant/refs?${new URLSearchParams({ q })}`),
  /** A wiki or docs section René cited; 404 once a re-index removed it. */
  section: (id: number) => request<KnowledgeSection>(`/knowledge/chunks/${id}`),
};

// ── Reducer ─────────────────────────────────────────────────────────────────────────────────────────

/**
 * The running turn: its index (null until its `user` event), its run, its status and the answer streamed so far. The
 * text is a draft: code checks it once it is whole, and only the `answer` event is the message (the one the thread
 * keeps). `retried`: code refused a first draft, this one is its correction.
 */
export type Live = {
  turn: number | null;
  runId: number | null;
  status: Status | null;
  text: string;
  retried: boolean;
  /** Code's sentence for the turn's cards, before the model's why (`line` event); null: none (yet). */
  line?: string | null;
};
export type ChatState = { entries: ChatEntry[]; live: Live | null; lastSeq: number };
export const EMPTY_CHAT: ChatState = { entries: [], live: null, lastSeq: 0 };

/** What the tab does itself, without a `seq`. */
export type LocalAction =
  | { type: "local:load"; entries: ChatEntry[] }
  | { type: "local:attach" } // a new subscription replays the current turn: its seqs count again
  | { type: "local:sent"; text: string; context: PageContext | null; button?: GuidedButton | null }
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

const IDLE: Live = { turn: null, runId: null, status: null, text: "", retried: false };

export function reduce(state: ChatState, action: ChatAction): ChatState {
  switch (action.type) {
    case "local:load":
      return { ...state, entries: action.entries };
    case "local:attach":
      return { ...state, lastSeq: 0, live: state.live ?? IDLE };
    case "local:sent":
      return {
        ...state,
        entries: [
          ...state.entries,
          {
            kind: "user",
            turn: lastTurn(state.entries) + 1,
            text: action.text,
            at: null,
            pending: true,
            context: action.context,
            ...(action.button ? { button: action.button } : {}),
          },
        ],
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
      const { index, text, at, context, button } = action;
      const user: ChatEntry = { kind: "user", turn: index, text, at, context, ...(button ? { button } : {}) };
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
      const { id, summary, ms, story_id, bug_sheet_id, proposal_id, preview, story_line, story_proposal, error } =
        action;
      const entries = state.entries.map((e) =>
        e.kind === "tool" && e.id === id && e.turn === turn
          ? { ...e, summary, ms, story_id, bug_sheet_id, proposal_id, preview, story_line, story_proposal, error }
          : e,
      );
      return { ...seen, entries };
    }
    case "token":
      return { ...seen, live: { ...live, text: live.text + action.text } };
    case "line":
      return { ...seen, live: { ...live, line: action.text } };
    case "reset":
      // The draft is cleared, never kept beside its correction: the PO reads one text at a time.
      return { ...seen, live: { ...live, text: "", retried: live.retried || action.reason === "check" } };
    case "answer": {
      const { text, refs, provider, model, seconds, fallback, clarify, dropped_links, tools, guided, proposed_line, noted, at } =
        action;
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
        ...(clarify ? { clarify } : {}),
        ...(dropped_links?.length ? { dropped_links } : {}),
        ...(tools ? { tools } : {}),
        ...(guided ? { guided } : {}),
        ...(proposed_line ? { proposed_line } : {}),
        ...(noted ? { noted } : {}),
        at,
      };
      return {
        ...seen,
        entries: [...state.entries, answer],
        live: { ...live, text: "", status: null, retried: false, line: null },
      };
    }
    case "usage": {
      const { input_tokens, output_tokens, calls, context_tokens, context_window } = action;
      const usage: TurnUsage = { input_tokens, output_tokens, calls, context_tokens, context_window };
      const entries = state.entries.map((e) => (e.kind === "answer" && e.turn === turn ? { ...e, usage } : e));
      return { ...seen, entries };
    }
    case "error": {
      // One error per turn: the thread read back may already hold this one (the API records it before the event).
      const failed = action.turn ?? turn;
      const kept = state.entries.filter((e) => !(e.kind === "error" && e.turn === failed));
      const question = [...kept].reverse().find((e) => e.kind === "user")?.text ?? null;
      const { detail, summary, retryable } = action;
      const limit = parseLimit(action.limit);
      const error: ChatEntry = {
        kind: "error",
        turn: failed,
        detail,
        summary: summary ?? null,
        retryable,
        question,
        ...(limit ? { limit } : {}),
      };
      return { ...seen, entries: [...kept, error] };
    }
    case "skill": {
      // At its place among the turn's events, as a reload reads it from the thread (`at`: the thread's, not the event's).
      const { name, by, reason, left, ended_on } = action;
      const change: ChatEntry = { kind: "skill", turn, at: null, name, by, reason, left, ...(ended_on ? { ended_on } : {}) };
      return { ...seen, entries: [...state.entries, change] };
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

/**
 * Where the thread's refs open, as the tools gave it (a backlog item's page in Plane, built by the API from the one
 * URL template it holds): every tool result's `links`, the latest first to win. Pure: the chips read it from context.
 */
export function refLinks(entries: readonly ChatEntry[]): ReadonlyMap<string, string> {
  const links = new Map<string, string>();
  for (const e of entries) {
    if (e.kind !== "tool" || !e.summary?.links) continue;
    for (const [key, url] of Object.entries(e.summary.links)) links.set(key, url);
  }
  return links;
}

/**
 * A ref's name on a chip: its typed key (FB-382, REQ-34, CAD-17, ACC-05, RUN-746: lib/keys.ts), or `wiki:123` /
 * `doc:456` for a section of the knowledge index, which has no key of its own.
 */
export function refLabel(ref: Ref): string {
  const type = keyTypeOf(ref.type);
  return type === null ? `${ref.type}:${ref.id}` : formatKey(type, ref.id);
}

/** A ref type's key type; null for a wiki or docs section, which has none. */
export function keyTypeOf(type: RefType): KeyType | null {
  return type === "wiki" || type === "doc" ? null : type;
}

/**
 * The link schemes before typed keys (api: `assistant.refs.LINK_TYPE`, ADR-054): answers stored in threads still hold
 * `fb:12` or `request:34`; a section is still `wiki:123` / `doc:456`.
 */
const LINK_TYPE: Readonly<Record<string, RefType>> = {
  fb: "feedback",
  request: "request",
  theme: "theme",
  story: "story",
  backlog: "backlog",
  account: "account",
  run: "run",
  wiki: "wiki",
  doc: "doc",
};
const SCHEME_HREF = new RegExp(`^(${Object.keys(LINK_TYPE).join("|")}):(\\d+)$`);

/**
 * An answer's link target → the ref: a typed key (`[SSO SAML](REQ-12)`, a run's `[RUN-746](RUN-746)` since ADR-072),
 * an older answer's `scheme:id` (`fb:12`), or a section (`wiki:123`); any other target → null, and the panel draws no
 * link for it.
 */
export function parseRefHref(href: string | undefined): Ref | null {
  const key = parseKey(href);
  if (key) return { type: key.type, id: key.id };
  const match = SCHEME_HREF.exec(href ?? "");
  return match ? { type: LINK_TYPE[match[1]], id: Number(match[2]) } : null;
}

/** The only link targets an answer may keep (react-markdown's URL filter): the ones `parseRefHref` reads. */
export function isRefHref(href: string | undefined): boolean {
  return parseRefHref(href) !== null;
}

// ── The hook ────────────────────────────────────────────────────────────────────────────────────────

export type Assistant = {
  threadId: string | null;
  chat: ChatState;
  running: boolean;
  provider: string | null;
  /** `choice`: the PO's own model for the chat, when it can answer (`usableChoice`); null: the console's. */
  /** `guided`: the button of a guided entry the PO pressed (TC.37), `text` what her message shows. */
  send: (text: string, context: PageContext | null, choice?: ChatChoice | null, guided?: GuidedButton | null) => Promise<void>;
  /** The current thread's id, created first when there is none (a subject chosen before the first message). */
  ensureThread: () => Promise<string>;
  stop: () => Promise<void>;
  /** Forgets the thread (the checkpoint stays on the API); the next message opens a new one. */
  reset: () => void;
  /** Makes another thread of the history the current one: its entries read back, its running turn followed.
   * False when the API no longer has it. `reload`: read the current thread back too (a turn started in it on the
   * API, as the question workbench's conversations do). */
  open: (threadId: string, options?: { reload?: boolean }) => Promise<boolean>;
};

function readKey(key: string | null): string | null {
  if (key === null) return null;
  try {
    return window.localStorage.getItem(key);
  } catch {
    return null;
  }
}

function writeKey(key: string | null, value: string | null): void {
  if (key === null) return;
  try {
    if (value === null) window.localStorage.removeItem(key);
    else window.localStorage.setItem(key, value);
  } catch {
    // storage disabled: the thread lasts for the page
  }
}

/**
 * What a live event wrote, for the screens to refresh (`invalidateAfterWrite`): a story René drafted, or a proposal
 * code applied on a typed « oui » / « non » (`decide_proposal`). A proposal written (waiting) changes nothing yet: its
 * card's decision refreshes the screens. A refused call wrote nothing. A replayed event refreshes again: harmless.
 */
function writeOf(event: AssistantEvent): WriteKind | null {
  if (event.type !== "tool_result" || event.error) return null;
  if (event.story_id !== undefined || event.bug_sheet_id !== undefined) return "story"; // a bug's sheet is a story row
  if (event.name === "decide_proposal" && event.proposal_id !== undefined) return "proposal";
  return null;
}

/**
 * A guided step (TC.37) may have read feedback, written proposals and applied the PO's answer: the session, the cards
 * and the feed go stale, as after a step from the Flux panel, which shows the same session.
 */
function refreshAfterGuided(queryClient: QueryClient): void {
  void invalidateAfterWrite(queryClient, "proposal"); // the guided view (`GUIDED_KEY`) and the feed among them
}

function detailOf(e: unknown): { detail: string; retryable: boolean } {
  if (e instanceof ApiError) return { detail: e.message, retryable: e.status !== 409 && e.status !== 422 };
  return { detail: e instanceof Error ? e.message : String(e), retryable: true };
}

/**
 * One thread, kept under `storageKey` in localStorage so a reload finds it again; its running turn is followed
 * wherever the tab goes while the component that holds the hook stays mounted (the product layout). `onEvent` sees
 * every server event as received (the console bench lists them). `origin` is recorded with each thread it creates.
 * `storageKey` null: nothing is kept, the caller shows the threads it chooses with `open` (the bench).
 */
export function useAssistant(
  storageKey: string | null,
  onEvent?: (event: AssistantEvent) => void,
  origin: ThreadOrigin = "product",
): Assistant {
  const [chat, dispatch] = useReducer(reduce, EMPTY_CHAT);
  const [threadId, setThreadId] = useState<string | null>(null);
  const [provider, setProvider] = useState<string | null>(null);
  const source = useRef<EventSource | null>(null);
  const queryClient = useQueryClient();
  const onEventRef = useRef(onEvent);
  useEffect(() => {
    onEventRef.current = onEvent;
  });

  const refresh = useCallback(async (id: string): Promise<ThreadState | null> => {
    try {
      const thread = await assistantApi.thread(id);
      setProvider(thread.provider);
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
        const written = writeOf(event);
        if (written !== null) void invalidateAfterWrite(queryClient, written);
        if (event.type === "answer" && event.guided) refreshAfterGuided(queryClient);
        onEventRef.current?.(event);
        if (event.type === "done") es.close();
      };
      // `error` is also the name of a server event: one listener sees both it and a failed connection.
      EVENT_TYPES.forEach((type) => es.addEventListener(type, receive));
    },
    [refresh, queryClient],
  );

  // A reload: the stored thread, read back from its checkpoint, and its turn followed if one runs.
  useEffect(() => {
    const stored = readKey(storageKey);
    let cancelled = false;
    void (async () => {
      if (stored === null) {
        // No thread yet: the provider still comes from the API, without a thread.
        const health = await request<{ active: string }>("/health/llm").catch(() => null);
        if (!cancelled && health) setProvider(health.active);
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

  const ensureThread = useCallback(async (): Promise<string> => {
    if (threadId !== null) return threadId;
    const id = (await assistantApi.createThread(origin)).thread_id;
    writeKey(storageKey, id);
    setThreadId(id);
    return id;
  }, [threadId, storageKey, origin]);

  const send = useCallback(
    async (text: string, context: PageContext | null, choice: ChatChoice | null = null, guided: GuidedButton | null = null) => {
      dispatch({ type: "local:sent", text, context, button: guided });
      let id = threadId;
      try {
        id = await ensureThread();
        await assistantApi.send(id, text, context, choice, guided);
        attach(id);
      } catch (e) {
        const { detail, retryable } = detailOf(e);
        dispatch({ type: "local:send_failed", text, detail, retryable });
        // 409: a turn of this thread runs (another tab, a lost stream), or the chosen model cannot answer. Show what
        // the API holds: the running turn, followed, rather than an error that hides it.
        if (id !== null && e instanceof ApiError && e.status === 409) {
          const thread = await refresh(id).catch(() => null);
          if (thread?.running) {
            dispatch({ type: "local:load", entries: thread.entries });
            attach(id);
          }
        }
      }
    },
    [threadId, ensureThread, attach, refresh],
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
    async (id: string, options?: { reload?: boolean }): Promise<boolean> => {
      if (id === threadId && !options?.reload) return true;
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
      provider,
      send,
      ensureThread,
      stop,
      reset,
      open,
    }),
    [threadId, chat, provider, send, ensureThread, stop, reset, open],
  );
}
