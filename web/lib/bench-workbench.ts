/**
 * The question workbench's model (TC.15, TC.17, ADR-120): pure functions only (type imports, no runtime import), so
 * `node --test` runs lib/bench-workbench.test.ts without a browser.
 *
 * The workbench shows one set's questions and up to four chats, A to D (round 9; `lib/bench-chats.ts`), each showing one
 * session of that set (a session is one model). Per pane, the API gives the session (`GET …/sessions/{id}`: each question's
 * latest answer in short, its attempts, whether it waits or runs, the current conversation) and its turns (`GET
 * …/sessions/{id}/turns`: every answer as it ran, with code's verdict). Here they meet, per question and pane, as the
 * old workbench drew them: the latest answer whole, the attempts, the pending state, and every turn it was asked as in
 * a conversation.
 *
 * What a pane shows (`chatView`): alone, the thread of the selected question's latest answer (or the one running,
 * while following); in conversation, the session's conversation thread, the selected question's turn there to scroll
 * to, or, asked outside it (an earlier pass, a question that opens its own), its answer anyway, captioned (`outside`).
 */
import type { BenchMode, Pending, QuestionView, SessionDetail, Turn } from "../components/bench/api";

export const SLOTS = ["a", "b", "c", "d"] as const;
export type Slot = (typeof SLOTS)[number];

/** Where a question was asked in a conversation, oldest first. */
export type TurnPlace = { thread_id: string; turn: number };

/** A question in one pane: its latest attempt whole, how many, whether one waits or runs, its conversation turns. */
export type ChatSlot = { latest: Turn | null; attempts: number; pending: Pending | null; turns: TurnPlace[] };

/** A question of the set, with what each pane's session holds of it (a pane without a session: nothing). */
export type WorkQuestion = QuestionView & { chats: Record<Slot, ChatSlot> };

export const EMPTY_CHAT: ChatSlot = { latest: null, attempts: 0, pending: null, turns: [] };

/** One question in one session: its view there and its turns as they ran. */
export function chatSlot(view: QuestionView | undefined, turns: readonly Turn[] | undefined, mode: BenchMode | undefined): ChatSlot {
  if (!view) return EMPTY_CHAT;
  const own = (turns ?? []).filter((t) => t.question_id === view.id);
  const latest = (view.latest && own.find((t) => t.id === view.latest?.answer_id)) || own[own.length - 1] || null;
  return {
    latest,
    attempts: Math.max(view.attempts, own.length),
    pending: view.pending,
    turns:
      mode === "conversation"
        ? own.filter((t): t is Turn & { thread_id: string } => t.thread_id !== null).map((t) => ({ thread_id: t.thread_id, turn: t.turn }))
        : [],
  };
}

/** The set's questions, each with every chat's session merged in; the set read from the first chat that has one. */
export function workQuestions(
  details: Partial<Record<Slot, SessionDetail>>,
  turns: Partial<Record<Slot, readonly Turn[]>>,
): WorkQuestion[] {
  const base = SLOTS.map((slot) => details[slot]).find((d) => d !== undefined);
  if (!base) return [];
  return base.questions.map((q) => {
    const chats = {} as Record<Slot, ChatSlot>;
    for (const slot of SLOTS) {
      const detail = details[slot];
      chats[slot] = chatSlot(
        detail?.questions.find((v) => v.id === q.id),
        turns[slot],
        detail?.session.mode,
      );
    }
    return { ...q, chats };
  });
}

/** The question's latest turn in the thread `threadId`; null when it was not asked there. */
export function turnIn(turns: readonly TurnPlace[], threadId: string | null): number | null {
  const found = turns.filter((t) => threadId !== null && t.thread_id === threadId);
  return found.length ? found[found.length - 1].turn : null;
}

/** The answer sits outside the session's current conversation thread (asked alone, or in an earlier conversation). */
export function outside(answer: { thread_id: string | null } | null, conversationThread: string | null): boolean {
  return answer !== null && answer.thread_id !== null && answer.thread_id !== conversationThread;
}

/** The latest answer the pane shows in a thread (each question's latest attempt there). */
export function latestIn(questions: readonly WorkQuestion[], slot: Slot, threadId: string | null): Turn | null {
  return questions
    .map((q) => q.chats[slot].latest)
    .filter((a): a is Turn => a !== null && a.thread_id === threadId)
    .reduce<Turn | null>((last, a) => (last === null || a.id > last.id ? a : last), null);
}

/** How many turns the conversation holds now. */
export function conversationTurns(turns: readonly Turn[] | undefined, threadId: string | null): number {
  return threadId === null ? 0 : (turns ?? []).filter((t) => t.thread_id === threadId).length;
}

/** The answer a pane shows alone: the one running in it while following, else the selected question's latest there. */
export function answerInView(questions: readonly WorkQuestion[], selected: string | null, slot: Slot, follow: boolean): Turn | null {
  if (follow) {
    const running = questions.find((q) => q.chats[slot].latest?.status === "running" && q.chats[slot].pending === "running");
    if (running) return running.chats[slot].latest;
  }
  return questions.find((q) => q.id === selected)?.chats[slot].latest ?? null;
}

/** A question the PO clicked (or launched): `tick` moves each time, so the same question can be shown again. */
export type Pick = { id: string; tick: number };
export type Jump = { question: string; turn: number | null; tick: number };

/** The words a pane's view is captioned with (the dictionary's). */
export type ViewWords = {
  conversation: (turns: number) => string;
  following: (question: string) => string;
  /** A conversation session's answer from another of its conversations (an earlier pass, a fresh question's own). */
  otherConversation: (question: string) => string;
  emptyConversation: string;
  emptyAlone: string;
  recordedEmpty: string;
};

export type PaneView = {
  threadId: string | null;
  kept: Turn | null;
  caption: string | null;
  /** The caption says the chat follows a run (shown a shade stronger). */
  following?: boolean;
  version: string;
  empty: string;
  jump: Jump | null;
};

/** What a pane shows: alone, the answer in view's thread; in conversation, the session's conversation thread. */
export function chatView({
  slot,
  mode,
  conversation,
  conversationTurns: held,
  recorded,
  questions,
  pick,
  current,
  following,
  words,
}: {
  slot: Slot;
  mode: BenchMode;
  /** The session's current conversation thread (conversation mode); null: a new one. */
  conversation: string | null;
  conversationTurns: number;
  recorded: boolean;
  questions: readonly WorkQuestion[];
  pick: Pick | null;
  current: string | null;
  following: boolean;
  words: ViewWords;
}): PaneView {
  if (mode === "conversation") {
    // Following a run (round 9): the question running now, at its turn of the conversation, whatever was picked. Its
    // tick is its answer's id (negative: never a pick's), so each new running question scrolls the thread again; its
    // turn not read yet, no jump (and no « not asked here ») until the turns hold it.
    const running = following ? questions.find((q) => q.chats[slot].pending === "running") : undefined;
    const runningTurn = running?.chats[slot].latest;
    if (running && conversation !== null) {
      const kept = latestIn(questions, slot, conversation);
      const turn = runningTurn?.status === "running" ? turnIn(running.chats[slot].turns, conversation) : null;
      return {
        threadId: conversation,
        kept,
        caption: words.following(running.id),
        following: true,
        version: `${conversation}:${held}:${kept?.id}:${kept?.status}`,
        empty: words.emptyConversation,
        jump: turn !== null && runningTurn ? { question: running.id, turn, tick: -runningTurn.id } : null,
      };
    }
    // The picked question (before a pick, the first, while the conversation is empty) asked outside this conversation:
    // its answer shows anyway, as the alone view shows it.
    const shownId = pick?.id ?? (held ? null : current);
    const question = shownId === null ? undefined : questions.find((q) => q.id === shownId);
    const answer = question?.chats[slot].latest ?? null;
    if (question && answer && outside(answer, conversation)) {
      return {
        threadId: answer.thread_id,
        kept: answer,
        caption: words.otherConversation(question.id),
        version: `${answer.id}:${answer.status}`,
        empty: words.emptyConversation,
        jump: null,
      };
    }
    const kept = conversation === null ? null : latestIn(questions, slot, conversation);
    const q = pick && questions.find((x) => x.id === pick.id);
    return {
      threadId: conversation,
      kept,
      caption: conversation ? words.conversation(held) : null,
      version: `${conversation}:${held}:${kept?.id}:${kept?.status}`,
      empty: recorded ? words.recordedEmpty : words.emptyConversation,
      jump: conversation !== null && pick && q ? { question: q.id, turn: turnIn(q.chats[slot].turns, conversation), tick: pick.tick } : null,
    };
  }
  const answer = answerInView(questions, current, slot, following);
  return {
    threadId: answer?.thread_id ?? null,
    kept: answer,
    caption: answer ? (following && answer.status === "running" ? words.following(answer.question_id) : answer.question_id) : null,
    following: answer !== null && following && answer.status === "running",
    version: `${answer?.id}:${answer?.status}`,
    empty: words.emptyAlone,
    jump: null,
  };
}

/** The question ↑ or ↓ from `current` in the list (the question's side panel follows it); the ends stay put, and with
 * nothing selected ↓ takes the first and ↑ the last. Null: an empty list. */
export function stepQuestion(ids: readonly string[], current: string | null, step: 1 | -1): string | null {
  if (ids.length === 0) return null;
  const at = current === null ? -1 : ids.indexOf(current);
  if (at === -1) return step === 1 ? ids[0] : ids[ids.length - 1];
  return ids[Math.min(ids.length - 1, Math.max(0, at + step))];
}

/** A key's event, as the workbench's key handlers see it. */
export type KeyTarget = { key: string; defaultPrevented: boolean; editable: boolean; overlayOpen: boolean };

/** Esc closes the question's side panel, unless a field takes it (it goes back to the saved text there) or a dialog,
 * sheet or menu is open above the page (that one closes first). */
export function escClosesPanel(k: KeyTarget): boolean {
  return k.key === "Escape" && !k.defaultPrevented && !k.editable && !k.overlayOpen;
}

/** ↑ and ↓ move the selection in the question list, never while typing in a field. */
export function listStep(k: KeyTarget): 1 | -1 | null {
  if (k.defaultPrevented || k.editable) return null;
  return k.key === "ArrowDown" ? 1 : k.key === "ArrowUp" ? -1 : null;
}

/** The quiet line under a chat's header (round 9): what the chat shows now (its view's caption) on the left, the
 * session's answers counted on the right. One line that never wraps: the caption gives way (truncated), the count
 * stays whole, and the whole line is the hover title. */
export type ChatLine = { now: string | null; count: string; title: string };

export function chatLine(caption: string | null, answers: string, recorded: string | null = null): ChatLine {
  const now = [recorded, caption].filter((p): p is string => Boolean(p)).join(" · ") || null;
  return { now, count: answers, title: [now, answers].filter(Boolean).join(" · ") };
}
