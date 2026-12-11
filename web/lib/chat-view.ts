/**
 * How René's thread is laid out, its pure part (ADR-061 amended, 2026-12-07): the tool calls of a turn grouped in one
 * row, the words each key's chip shows (read by code from the tools' rows, never the model's), and the keys an answer
 * writes in its text turned into the same chips as its links.
 *
 * No runtime import: `chat-view.test.ts` runs it under Node.
 */
import type { ChatEntry, Ref } from "./assistant";
import type { Heard } from "./heard";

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

/**
 * The live « after » lines the thread does not hold yet: once the thread is read again (a reload, another tab, a
 * conversation reopened), a line the stream told is in its entries, at its place, and is not shown twice.
 */
export function unheard(live: readonly Heard[], entries: readonly ChatEntry[]): readonly Heard[] {
  const kept = new Set(entries.flatMap((e) => (e.kind === "after" ? [e.heard.id] : [])));
  return kept.size === 0 ? live : live.filter((h) => !kept.has(h.id));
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

/** The labels of René's tools, as the dictionary holds them (`chat.tools`). */
export type ToolWords = {
  names: Record<string, string>;
  search: Record<string, string>;
  list: Record<string, string>;
  count: Record<string, string>;
  other: string;
};

/**
 * A tool call's label on its chip (TU.13), never the tool's own name: a search by its corpus (`scope`), a list or a
 * count by its `type`, the plan (`type=request, sort=rank`) and the bug lane (`type=request, kind=bug`) by their own
 * names; any other tool by its name's label; a tool the dictionary does not know, a neutral label.
 */
export function toolLabel(name: string, args: Readonly<Record<string, unknown>>, words: ToolWords): string {
  // Own keys only: an argument is the model's text (`type: "toString"` must not find Object's method).
  const by = (table: Record<string, string>, key: unknown) =>
    typeof key === "string" && Object.hasOwn(table, key) ? table[key] : undefined;
  let precise: string | undefined;
  if (name === "search") precise = by(words.search, args.scope);
  else if (name === "count_items") precise = by(words.count, args.type);
  else if (name === "list_items") {
    const plan = args.type === "request" && (args.sort === "rank" ? "ranking" : args.kind === "bug" ? "bugs" : null);
    precise = by(words.list, plan || args.type);
  }
  return precise ?? by(words.names, name) ?? words.other;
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
