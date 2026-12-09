/**
 * René's `@` picker, its pure part: the `@query` the caret is in, and the message once an object is picked (its typed
 * key, ADR-060, in place of `@query`). René needs nothing more: code finds keys in the message and reads the object
 * first (api: `domain.keys.find_keys`, the graph's `prefetch`).
 *
 * No runtime import: api/tests/test_mention.py runs it under Node.
 */

/** `start`: the `@`; `end`: the end of the word the caret is in; `query`: what is typed between the `@` and the caret. */
export type Mention = { start: number; end: number; query: string };

export const MAX_MENTION_CHARS = 40; // past this, the PO is writing, not naming an object

/** An `@` at the start of the text or of a line, or after a space, then no space up to the caret. */
const BEFORE_CARET = /(?:^|\s)@([^\s@]*)$/;
const REST_OF_WORD = /^[^\s]*/;

/** The `@query` the caret is in, or null (no `@`, an e-mail address, a space typed since, too long). */
export function mentionAt(text: string, caret: number): Mention | null {
  const match = BEFORE_CARET.exec(text.slice(0, caret));
  if (!match || match[1].length > MAX_MENTION_CHARS) return null;
  const rest = REST_OF_WORD.exec(text.slice(caret))?.[0] ?? "";
  return { start: caret - match[1].length - 1, end: caret + rest.length, query: match[1] };
}

/** The text with the mention's word replaced by `key` and one space (kept if one follows); the caret after it. */
export function insertKey(text: string, mention: Mention, key: string): { text: string; caret: number } {
  const after = text.slice(mention.end);
  const spaced = /^\s/.test(after) ? key : `${key} `;
  return { text: `${text.slice(0, mention.start)}${spaced}${after}`, caret: mention.start + key.length + 1 };
}
