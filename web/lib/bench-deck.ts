/**
 * What a deck of the question workbench shows when the conversation switch and the session disagree (owner,
 * 2026-12-09: a session run by `make eval-assistant`, its questions asked alone, read « René A 12/12 » with both decks
 * empty, the switch being a browser preference left on « conversation »). Two rules, pure, so `node --test` runs
 * lib/bench-deck.test.ts without React:
 *
 * - `openingMode`: a session whose answers were all asked alone opens in « alone », unless the PO switched the mode
 *   for this session; any other keeps the browser's preference.
 * - `outside`: in conversation, a question whose latest answer in a chat is not a turn of that chat's current
 *   conversation is still shown in the deck, alone-style, with `outsideCaption` saying where it was asked.
 */

export type DeckMode = "alone" | "conversation";
export type DeckAnswer = { thread_id: string | null; mode: DeckMode };

/** The mode a session opens in: « alone » when it holds answers and none of them is a turn of a conversation. */
export function openingMode(stored: DeckMode, answers: readonly DeckAnswer[]): DeckMode {
  if (stored === "alone" || answers.length === 0) return stored;
  return answers.some((a) => a.mode === "conversation" && a.thread_id !== null) ? stored : "alone";
}

/** The answer sits outside the chat's current conversation thread (asked alone, or in an earlier conversation). */
export function outside(answer: DeckAnswer | null, conversationThread: string | null): boolean {
  return answer !== null && answer.thread_id !== null && answer.thread_id !== conversationThread;
}

/** « q03 · asked alone », « q03 · an earlier conversation »: the deck's caption for an answer shown from outside. */
export function outsideCaption(questionId: string, answer: DeckAnswer): string {
  return `${questionId} · ${answer.mode === "alone" ? "asked alone" : "an earlier conversation"}`;
}
