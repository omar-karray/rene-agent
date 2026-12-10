/**
 * Where a question's turn sits among the lines of René's thread as it is drawn (`lib/chat-view.ts` `segments`): pure,
 * no runtime import, so `node --test` runs it (app/console/bench/rene/thread-lines.test.ts).
 */

/** A line of René's thread as it is drawn: a turn's grouped tool calls, or one entry. */
export type ThreadLine = { kind: "tools" } | { kind: "entry"; entry: { kind: string; turn: number } };

/**
 * The index of the turn's first line (the PO's message) among the thread's lines as drawn; null when not there. Lines,
 * not entries: a turn's consecutive tool calls are one line, so counting entries lands further down the thread for
 * each turn that chained tools.
 */
export function lineOfTurn(lines: readonly ThreadLine[], turn: number): number | null {
  const index = lines.findIndex((l) => l.kind === "entry" && l.entry.kind === "user" && l.entry.turn === turn);
  return index === -1 ? null : index;
}
