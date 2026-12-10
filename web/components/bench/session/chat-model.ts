/**
 * How the Session page lays out its turns, pure (no DOM, no network): the chat view's exchanges, whether the page
 * still polls, and which turn a question's click opens. A session is one model (ADR-120): in conversation mode its
 * turns are threads read in order (the session's conversations, and the threads a `fresh` question opened); asked
 * alone, each turn is its own short exchange, in the order it was asked.
 */
import type { BenchMode, SessionDetail, Turn } from "../api";

export type Exchange =
  /** A thread of the session's conversation mode: its turns in order; `number` counts the threads from 1. */
  | { kind: "thread"; key: string; number: number; turns: Turn[] }
  /** One question asked alone, in its own fresh thread. */
  | { kind: "alone"; key: string; turns: [Turn] };

const byAsked = (a: Turn, b: Turn) => a.asked_at.localeCompare(b.asked_at) || a.id - b.id;

/** The chat view's exchanges: threads in the order they opened (conversation), or each turn alone. */
export function exchanges(turns: readonly Turn[], mode: BenchMode): Exchange[] {
  const ordered = [...turns].sort(byAsked);
  if (mode === "alone") return ordered.map((t) => ({ kind: "alone", key: `turn-${t.id}`, turns: [t] }));
  const threads = new Map<string, Turn[]>();
  for (const t of ordered) {
    const key = t.thread_id ?? `turn-${t.id}`; // a refused turn reached no thread: on its own
    threads.set(key, [...(threads.get(key) ?? []), t]);
  }
  return [...threads.entries()].map(([key, inThread], i) => ({
    kind: "thread",
    key,
    number: i + 1,
    turns: inThread.sort((a, b) => a.turn - b.turn || a.id - b.id),
  }));
}

/** The page polls while the session runs: a turn queued or running, here or in another tab. */
export function isLive(detail: SessionDetail | undefined): boolean {
  if (!detail) return false;
  return detail.state === "running" || detail.progress.queued > 0 || detail.progress.running > 0;
}

/** The latest turn of a question (a click on it in the list opens it), or null when it was never asked. */
export function latestTurnOf(turns: readonly Turn[], questionId: string): Turn | null {
  const found = turns.filter((t) => t.question_id === questionId).sort(byAsked);
  return found.at(-1) ?? null;
}
