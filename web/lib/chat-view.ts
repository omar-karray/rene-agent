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
type AnswerEntry = Extract<ChatEntry, { kind: "answer" }>;
/** The cards a turn's tools brought, in one block right under its answer (René logic 1). */
export type CardsLine = { kind: "cards"; turn: number; tools: ToolEntry[] };
/** A change card the PO decided: its line, at the time they decided it (René logic 1). */
export type DecisionLine = { kind: "decided"; turn: number; proposalId: number; at: string };
/**
 * René's reaction to the PO's click on another card of the thread (a story sent, a sheet rejected…), at the time of the
 * click (René logic 2): the heard event's line, written by code (`lib/i18n/heard-fr.ts`), in the thread, never inside
 * the card.
 */
export type ReactionLine = { kind: "reacted"; turn: number; heard: Heard };
/**
 * A thread as it is drawn, one line each: a run of consecutive tool calls of one turn is one block; every other entry
 * its own, and so are a turn's cards, a decision's line and a reaction (drawn by the thread, not by `Entry`).
 */
export type Segment =
  | { kind: "tools"; turn: number; tools: ToolEntry[] }
  | { kind: "entry"; entry: OtherEntry | CardsLine | DecisionLine | ReactionLine };

/** A chat change card the PO decided (its proposal's `decided_at`), for its line in the thread (`segments`). */
export type Decided = { proposalId: number; at: string };

/** Whether a tool call brought a card the PO reads or acts on (a story, a sheet, a change, a simulation's moves). */
export function bringsCard(e: ToolEntry): boolean {
  return (
    e.story_id !== undefined ||
    e.story_proposal !== undefined ||
    e.bug_sheet_id !== undefined ||
    e.proposal_id != null ||
    (e.preview !== undefined && !e.error)
  );
}

/**
 * A message that is a card's button (« Valider les 3 », « Retour suivant », « Arrêter là », a cleanup's step): the PO's
 * click, kept as data in the thread, drawn as no bubble (ADR-127 (1), the owner's pick: the card compacts and René's
 * line answers it). A typed word is a message.
 */
export function isCardClick(e: ChatEntry): boolean {
  return e.kind === "user" && e.button !== undefined;
}

/** The entry that closes a turn's words: its answer, or what stopped it (stopped, failed). */
const closes = (e: ChatEntry) => e.kind === "answer" || e.kind === "stopped" || e.kind === "error";

/** Whether a turn's words are in the thread (its answer, or what stopped it): its cards may come under them. */
export function turnClosed(entries: readonly ChatEntry[], turn: number): boolean {
  return entries.some((e) => e.turn === turn && closes(e));
}

/**
 * The thread as it is drawn (René logic 1, the owner's picks of 2026-12-12; René logic 2), in order:
 * - the consecutive tool calls of one turn grouped (« René a utilisé 3 outils »);
 * - René's words, then the cards of the turn right under them: the cards a turn's tools brought come after its answer
 *   (or what stopped it), nothing of the turn under them; a turn not closed yet keeps them at the thread's end, where
 *   the live turn shows them once its answer is there (`ChatThread`);
 * - each decided change card's line, and each reaction to another card (`splitHeard`), at the time of the PO's click:
 *   after the turn running, or last ended, then (a turn starts at its message's `at`), by time; live and on a reload.
 *
 * A skill change is drawn as nothing (ADR-127 (1)), nor is a card's click (`isCardClick`: it still starts its turn, for
 * the lines placed by time); a kept « after » line is not drawn here: it is a reaction, or it goes to « Pendant ce
 * temps » at the top (René logic 2).
 */
export function segments(
  all: readonly ChatEntry[],
  decided: readonly Decided[] = [],
  reactions: readonly Heard[] = [],
): Segment[] {
  const entries = all.filter((e) => e.kind !== "after" && e.kind !== "skill");
  const closed = new Set(entries.filter(closes).map((e) => e.turn));
  const cards = new Map<number, ToolEntry[]>();
  for (const e of entries) {
    if (e.kind === "tool" && bringsCard(e)) cards.set(e.turn, [...(cards.get(e.turn) ?? []), e]);
  }
  const starts = entries.flatMap((e) => (e.kind === "user" && !e.pending && e.at ? [{ turn: e.turn, at: Date.parse(e.at) }] : []));
  const follows = (at: number) => starts.reduce((turn, s) => (s.at <= at ? Math.max(turn, s.turn) : turn), 0);
  const timed: { time: number; line: (turn: number) => DecisionLine | ReactionLine }[] = [
    ...decided.map((d) => ({
      time: Date.parse(d.at),
      line: (turn: number): DecisionLine => ({ kind: "decided", turn, proposalId: d.proposalId, at: d.at }),
    })),
    ...reactions.map((h) => ({ time: Date.parse(h.at), line: (turn: number): ReactionLine => ({ kind: "reacted", turn, heard: h }) })),
  ];
  let waiting = timed
    .filter((d) => !Number.isNaN(d.time))
    .sort((a, b) => a.time - b.time)
    .map((d) => ({ turn: follows(d.time), line: d.line(follows(d.time)) }));

  const out: Segment[] = [];
  const flush = (keep: (d: (typeof waiting)[number]) => boolean) => {
    for (const d of waiting) if (!keep(d)) out.push({ kind: "entry", entry: d.line });
    waiting = waiting.filter(keep);
  };
  for (const entry of entries) {
    if (entry.kind === "user") flush((d) => d.turn >= entry.turn); // a message still on its way comes after them too
    const last = out.at(-1);
    if (isCardClick(entry)) continue; // the PO's click: no bubble (its turn's start still placed the lines above)
    if (entry.kind !== "tool") out.push({ kind: "entry", entry });
    else if (last?.kind === "tools" && last.turn === entry.turn) last.tools.push(entry);
    else out.push({ kind: "tools", turn: entry.turn, tools: [entry] });
    const brought = cards.get(entry.turn);
    if (closes(entry) && brought) {
      out.push({ kind: "entry", entry: { kind: "cards", turn: entry.turn, tools: brought } });
      cards.delete(entry.turn);
    }
  }
  for (const [turn, tools] of cards) if (!closed.has(turn)) out.push({ kind: "entry", entry: { kind: "cards", turn, tools } });
  flush(() => false);
  return out;
}

/**
 * The change cards of the thread the PO decides on their own (René's cards under a tool call), by proposal: not a card
 * a typed « oui » decided (`decide_proposal`: code's answer says it), nor a guided step's (inside its entry).
 */
export function chatProposals(entries: readonly ChatEntry[]): number[] {
  const typed = new Set(
    entries.flatMap((e) => (e.kind === "tool" && e.name === DECIDE_TOOL && e.proposal_id != null ? [e.proposal_id] : [])),
  );
  const ids = entries.flatMap((e) =>
    e.kind === "tool" && e.name !== DECIDE_TOOL && e.proposal_id != null && !e.error && !typed.has(e.proposal_id)
      ? [e.proposal_id]
      : [],
  );
  return [...new Set(ids)];
}

const DECIDE_TOOL = "decide_proposal"; // api/app/assistant/graph/proposals.py: the PO's typed « oui » / « non »

/** The proposal statuses whose decision gets its line in the thread: the others say themselves on the card. */
export const LINED = new Set(["applied", "rejected"]);

/**
 * An answer's two voices (René logic 1): code's sentence for the turn's cards (`proposed_line`, first in the text), then
 * the model's why; `why` empty when the model's text was refused and dropped. An answer without cards: its text alone.
 */
export function answerParts(entry: Pick<AnswerEntry, "text" | "proposed_line">): { line: string | null; why: string } {
  const line = entry.proposed_line ?? null;
  if (line === null || !entry.text.startsWith(line)) return { line: null, why: entry.text };
  return { line, why: entry.text.slice(line.length).trimStart() };
}

/**
 * What the thread heard of the PO's clicks elsewhere (rev 2 layer 2, L7.2), split once (René logic 2), the live lines
 * and the kept ones (`after` entries, read again from the feed) merged by id:
 * - `reactions`: a click on a story's card or a bug sheet's card of this thread (any turn): René's reaction, in the
 *   thread at its time (`segments`); the card itself only compacts;
 * - nothing for a change card of the thread: its own decision line tells it (`DecisionLine`, René logic 1);
 * - `during`: everything else (a page's change, the Stories page, a run's S1 alarm), each once, newest first, for the
 *   « Pendant ce temps » block at the top of the thread; a line the PO dismissed (`dismissed`) is not.
 */
export function splitHeard(
  entries: readonly ChatEntry[],
  live: readonly Heard[],
  dismissed: ReadonlySet<number> = new Set(),
): { reactions: Heard[]; during: Heard[] } {
  const all = new Map<number, Heard>();
  for (const e of entries) if (e.kind === "after") all.set(e.heard.id, e.heard);
  for (const h of live) if (!all.has(h.id)) all.set(h.id, h);
  const cards = cardsOf(entries);
  const proposals = new Set(chatProposals(entries));
  const reactions: Heard[] = [];
  const during: Heard[] = [];
  for (const h of all.values()) {
    if (h.proposalId !== undefined && proposals.has(h.proposalId)) continue;
    if (toldByCard(h, cards)) reactions.push(h);
    else if (!dismissed.has(h.id)) during.push(h);
  }
  const time = (h: Heard) => Date.parse(h.at) || 0;
  reactions.sort((a, b) => time(a) - time(b) || a.id - b.id);
  during.sort((a, b) => time(b) - time(a) || b.id - a.id);
  return { reactions, during };
}

/**
 * What the thread's cards show, each acted on by the PO: René's stories (« US-7 », `story-card.tsx`, and his cards on a
 * story), the bugs' sheets by their request (« REQ-34 », `bug-sheet-card.tsx`), his change cards by proposal.
 */
export type CardsShown = { stories: ReadonlySet<string>; bugs: ReadonlySet<string>; proposals: ReadonlySet<number> };

/** A tool call's `request` argument as a key: « REQ-34 » from « REQ-34 », « 34 » or 34; null for anything else. */
function requestKey(raw: unknown): string | null {
  if (typeof raw === "number" && Number.isInteger(raw)) return `REQ-${raw}`;
  const found = typeof raw === "string" ? /^(?:REQ-)?(\d+)$/i.exec(raw.trim()) : null;
  return found ? `REQ-${found[1]}` : null;
}

/** The cards of a turn, or of the whole thread (`turn` absent). */
export function cardsOf(entries: readonly ChatEntry[], turn?: number): CardsShown {
  const stories = new Set<string>();
  const bugs = new Set<string>();
  const proposals = new Set<number>();
  for (const e of entries) {
    if (e.kind !== "tool" || (turn !== undefined && e.turn !== turn) || e.error) continue;
    if (e.story_id !== undefined) stories.add(`US-${e.story_id}`);
    if (e.story_proposal !== undefined) stories.add(`US-${e.story_proposal.story_id}`);
    const bug = e.bug_sheet_id !== undefined ? requestKey(e.args.request) : null;
    if (bug !== null) bugs.add(bug);
    if (e.proposal_id != null) proposals.add(e.proposal_id);
  }
  return { stories, bugs, proposals };
}

/**
 * Whether a heard event is about one of these cards: a story's or a bug sheet's event names its object first
 * (« US-7 », or the bug's « REQ-34 »); a change or a decision names the card it answered. Anything else (a page's own
 * change, a run's S1 alarm) is not a card's.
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
