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
 * The live « after » lines the thread does not hold yet, and none a card already says: once the thread is read again
 * (a reload, another tab, a conversation reopened), a line the stream told is in its entries, at its place, and is not
 * shown twice; a line about what a card of the latest turn shows (its story sent, its sheet rejected, its change
 * applied, from the card itself) is not shown at all: the card says it, in place (`toldByCard`, layer 4b join).
 */
export function unheard(live: readonly Heard[], entries: readonly ChatEntry[]): readonly Heard[] {
  const kept = new Set(entries.flatMap((e) => (e.kind === "after" ? [e.heard.id] : [])));
  const cards = cardsOf(entries, lastTurn(entries));
  const shown = live.filter((h) => !kept.has(h.id) && !toldByCard(h, cards));
  return shown.length === live.length ? live : shown;
}

/** The thread's entries without a kept « after » line that a card of the turn it follows already says (`unheard`). */
export function withoutRepeats(entries: readonly ChatEntry[]): ChatEntry[] {
  const byTurn = new Map<number, CardsShown>();
  return entries.filter((e) => {
    if (e.kind !== "after") return true;
    const cards = byTurn.get(e.turn) ?? cardsOf(entries, e.turn);
    byTurn.set(e.turn, cards);
    return !toldByCard(e.heard, cards);
  });
}

/**
 * What a turn's cards show, each with its own outcome line: René's stories (« US-7 », `story-card.tsx`, and his cards
 * on a story), the bugs' sheets by their request (« REQ-34 », `bug-sheet-card.tsx`), his change cards by proposal.
 */
export type CardsShown = { stories: ReadonlySet<string>; bugs: ReadonlySet<string>; proposals: ReadonlySet<number> };

const lastTurn = (entries: readonly ChatEntry[]) => entries.reduce((last, e) => Math.max(last, e.turn), 0);

/** A tool call's `request` argument as a key: « REQ-34 » from « REQ-34 », « 34 » or 34; null for anything else. */
function requestKey(raw: unknown): string | null {
  if (typeof raw === "number" && Number.isInteger(raw)) return `REQ-${raw}`;
  const found = typeof raw === "string" ? /^(?:REQ-)?(\d+)$/i.exec(raw.trim()) : null;
  return found ? `REQ-${found[1]}` : null;
}

export function cardsOf(entries: readonly ChatEntry[], turn: number): CardsShown {
  const stories = new Set<string>();
  const bugs = new Set<string>();
  const proposals = new Set<number>();
  for (const e of entries) {
    if (e.kind !== "tool" || e.turn !== turn || e.error) continue;
    if (e.story_id !== undefined) stories.add(`US-${e.story_id}`);
    if (e.story_proposal !== undefined) stories.add(`US-${e.story_proposal.story_id}`);
    const bug = e.bug_sheet_id !== undefined ? requestKey(e.args.request) : null;
    if (bug !== null) bugs.add(bug);
    if (e.proposal_id != null) proposals.add(e.proposal_id);
  }
  return { stories, bugs, proposals };
}

/**
 * Whether an « after » line tells what one of these cards already shows: a story's or a bug sheet's event names its
 * object first (« US-7 », or the bug's « REQ-34 »); a change or a decision names the card it answered. Anything else
 * (a page's own change, a run's S1 alarm) is the line's alone.
 */
export function toldByCard(h: Heard, cards: CardsShown): boolean {
  if (h.type.startsWith("story.")) {
    const key = h.refs[0];
    return key !== undefined && (h.kind === "bug" ? cards.bugs : cards.stories).has(key);
  }
  return h.proposalId !== undefined && cards.proposals.has(h.proposalId);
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
