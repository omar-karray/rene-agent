/**
 * How René's thread is laid out, its pure part (ADR-061 amended, 2026-12-07): the tool calls of a turn grouped in one
 * row, the words each key's chip shows (read by code from the tools' rows, never the model's), and the keys an answer
 * writes in its text turned into the same chips as its links.
 *
 * No runtime import: api/tests/test_chat_view.py runs it under Node.
 */
import type { ChatEntry, Ref } from "./assistant";

export type ToolEntry = Extract<ChatEntry, { kind: "tool" }>;
export type OtherEntry = Exclude<ChatEntry, { kind: "tool" }>;
/** A thread as it is drawn: each run of consecutive tool calls of one turn is one block, every other entry its own. */
export type Segment = { kind: "tools"; turn: number; tools: ToolEntry[] } | { kind: "entry"; entry: OtherEntry };

/** The entries, the consecutive tool calls of one turn grouped (« René a utilisé 3 outils »), in order. */
export function segments(entries: readonly ChatEntry[]): Segment[] {
  const out: Segment[] = [];
  for (const entry of entries) {
    const last = out.at(-1);
    if (entry.kind !== "tool") out.push({ kind: "entry", entry });
    else if (last?.kind === "tools" && last.turn === entry.turn) last.tools.push(entry);
    else out.push({ kind: "tools", turn: entry.turn, tools: [entry] });
  }
  return out;
}

/** `{type, id}` → `type:id`, the key of the tools' `links` and `labels` (lib/assistant.ts `refKey`). */
function keyOf(ref: Ref): string {
  return `${ref.type}:${ref.id}`;
}

/**
 * The words beside each key on the thread's chips, by `type:id`: every tool result's `labels` (a request's title, a
 * theme's name, a feedback's account, read by code from the rows), the latest result winning.
 */
export function threadLabels(entries: readonly ChatEntry[]): ReadonlyMap<string, string> {
  const labels = new Map<string, string>();
  for (const e of entries) {
    if (e.kind !== "tool" || !e.summary?.labels) continue;
    for (const [key, label] of Object.entries(e.summary.labels)) labels.set(key, label);
  }
  return labels;
}

/** The label of one ref among the thread's, or null. */
export function labelOf(labels: ReadonlyMap<string, string>, ref: Ref): string | null {
  return labels.get(keyOf(ref)) ?? null;
}

// A Markdown link or an inline code span (left as written), or a key as an answer writes it (REQ-34, CAD-17, ACC-05).
const TOKENS = /\[[^\]]*\]\([^)]*\)|`[^`]*`|\b[A-Z]{2,4}-\d{1,9}\b/g;

/**
 * An answer's text with each key it writes outside a link (« REQ-34 est en tête ») made a link to itself
 * (`[REQ-34](REQ-34)`), when it is one of `keys`: the answer's own refs, checked by the API. The panel then draws it as
 * the same chip as a link. Links and code spans are kept as written.
 */
export function linkKeys(text: string, keys: ReadonlySet<string>): string {
  return text.replace(TOKENS, (token) => (keys.has(token) ? `[${token}](${token})` : token));
}
