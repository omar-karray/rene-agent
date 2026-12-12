/**
 * The screens follow a change as it lands (owner, 2026-12-12: « When René proposes a renaming, or when we validate a
 * renaming […] the UI needs to follow, like René writing it »). One memory of the changes of the last few seconds,
 * filled from two sources, and what a text or a row on screen plays from it. Pure and clock-free, like reveal.ts: the
 * caller passes the time. React's side: `lib/live-store.ts` (the memory), `_components/live/` (the text, the rows).
 *
 * The two sources:
 * - a change the page itself applies (a rename, an operation, an undo: `ChangeView`; a decided proposal:
 *   `ProposalView`): the API's own before and after, and who wrote the final words;
 * - the activity stream's `change.applied` / `change.undone` (`Heard`): another tab, the Flux panel, the chat. It
 *   carries keys, codes and counts only, never a title (rule 11, `api/app/activity/heard.py`): such an entry has no
 *   words (`before` / `after` null), and the text on screen plays from what it showed to what the API returns now.
 * The same change heard from both plays once (`remember` folds the second into the first, which keeps its id).
 *
 * Who plays what, the rule: whoever wrote the final words. René's words (his proposal applied as he wrote it) play
 * René's rewrite: the old text erased, the new one typed at the chat's pace, violet, his mark waving. The PO's words
 * (their rename, their edit of René's proposal, then applied) play at once, with a neutral highlight and the PO's mark:
 * typing is René's gesture. An undo brings back the words that were there: they play as whoever wrote them, which the
 * text on screen already says (`shown`: René's mark or the PO's). Less motion asked: a highlight, never typing.
 */
import type { ChangeDetail, ChangeOperation, ChangeView, ProposalView } from "./changes";
import type { Heard } from "./heard";
import { clampRate, commonPrefix, advance, retarget, startReveal, type Reveal } from "./reveal.ts"; // `node --test`

// ── The memory ───────────────────────────────────────────────────────────────────────────────────────

/** What changed in a text: an object's title (or a theme's label), René's summary, a need's sentence, a need's place. */
export type LiveField = "title" | "summary" | "statement" | "placement";
/** `rewrite`: a text changed; `added` / `removed`: a row comes or goes; `moved`: its rank; `touched`: anything else. */
export type LiveKind = "rewrite" | "added" | "removed" | "moved" | "touched";
/**
 * Who wrote the final words: René, the PO, or `shown`, the words' own provenance as the screen shows it (an undo brings
 * back words someone wrote before); null: the source did not say (never shown as René's).
 */
export type LiveWriter = "rene" | "po" | "shown";
export type LiveSource = "page" | "stream";

export type LiveEntry = {
  /** Stable while the entry lives: a component that played it never plays it again. */
  id: string;
  /** The change log's entry, when the source says it (the stream does not). */
  entryId: number | null;
  /** The keys it matches, the object's own first (« REQ-272 »); a need's change also names its feedback (« FB-382 »). */
  keys: readonly string[];
  field: LiveField | null;
  kind: LiveKind;
  /** The API's words, before and after; null: the source carries none (the stream). */
  before: string | null;
  after: string | null;
  writer: LiveWriter | null;
  undo: boolean;
  operation: ChangeOperation;
  /** When it was received (ms, the caller's clock). */
  at: number;
  source: LiveSource;
  /** A page entry the stream confirmed since (the stream's copy was folded into it). */
  heard: boolean;
};

export type LiveMemory = { entries: readonly LiveEntry[]; seq: number };
export const EMPTY_MEMORY: LiveMemory = { entries: [], seq: 0 };

/** How long an entry is kept: a refetch lands well within it, and a rewrite has started by then. */
export const KEEP_MS = 8000;
/** A text mounted this long after an entry does not play it (a panel opened later shows the text as it is). */
export const MOUNT_GRACE_MS = 2500;

/** What a change says, before it is an entry (no id, no time yet). */
export type LiveDraft = Omit<LiveEntry, "id" | "at" | "source" | "heard">;

const sig = (e: Pick<LiveEntry, "kind" | "field" | "keys" | "undo" | "operation">) =>
  `${e.kind}|${e.field ?? ""}|${e.keys[0] ?? ""}|${e.undo ? 1 : 0}|${e.operation}`;

/** The same change from the other source: the same entry id, or (the stream has none) the same shape. */
function sameChange(a: LiveEntry, b: LiveDraft & { source: LiveSource }): boolean {
  if (a.entryId !== null && b.entryId !== null) return a.entryId === b.entryId;
  if (a.source === b.source) return false; // one source never says one change twice
  if (a.source === "page" && a.heard) return false; // its stream copy came already
  return sig(a) === sig(b);
}

/**
 * The memory with `drafts` received at `now` from `source`: expired entries dropped, a change already held folded into
 * it (its id and time kept, so nothing plays twice; its missing words and writer filled in), the rest added.
 */
export function remember(memory: LiveMemory, drafts: readonly LiveDraft[], source: LiveSource, now: number): LiveMemory {
  let entries = memory.entries.filter((e) => now - e.at < KEEP_MS);
  let seq = memory.seq;
  for (const d of drafts) {
    const incoming = { ...d, source };
    const held = entries.find((e) => sameChange(e, incoming));
    if (held) {
      const folded: LiveEntry = {
        ...held,
        entryId: held.entryId ?? d.entryId,
        before: held.before ?? d.before,
        after: held.after ?? d.after,
        writer: held.writer ?? d.writer,
        heard: held.heard || source === "stream",
      };
      entries = entries.map((e) => (e === held ? folded : e));
      continue;
    }
    seq += 1;
    entries = [...entries, { ...d, id: `live-${seq}`, at: now, source, heard: source === "stream" }];
  }
  return entries === memory.entries && seq === memory.seq ? memory : { entries, seq };
}

/** The memory without its expired entries (the same object when nothing expired). */
export function prune(memory: LiveMemory, now: number): LiveMemory {
  const entries = memory.entries.filter((e) => now - e.at < KEEP_MS);
  return entries.length === memory.entries.length ? memory : { ...memory, entries };
}

/** When the next entry expires, or null when the memory is empty. */
export function nextExpiry(memory: LiveMemory): number | null {
  return memory.entries.length === 0 ? null : Math.min(...memory.entries.map((e) => e.at + KEEP_MS));
}

// ── From a change, to drafts ─────────────────────────────────────────────────────────────────────────

/** A change as both sources read it: the page's view, or the stream's keys (words null). */
type ChangeFacts = {
  operation: ChangeOperation;
  target: string;
  undo: boolean;
  before: string | null;
  after: string | null;
  writer: LiveWriter | null;
  entryId: number | null;
  /** The keys the change names besides its target: the merged, the kept, the need's feedback. */
  subject: string | null;
  destination: string | null;
  source: string | null;
  needFeedback: string | null;
  members: readonly string[];
  /** A new request's title (a create's detail); null from the stream. */
  subjectTitle: string | null;
};

const ROW_OPS: Partial<Record<ChangeOperation, "merge" | "delete" | "create">> = {
  merge: "merge",
  merge_theme: "merge",
  delete: "delete",
  delete_theme: "delete",
  create: "create",
  create_theme: "create",
};
const NEED_OPS = new Set<ChangeOperation>([
  "place",
  "release",
  "edit_need",
  "split_need",
  "merge_needs",
  "add_need",
  "delete_need",
  "exclude",
  "include",
]);
const TOUCH_OPS = new Set<ChangeOperation>(["move", "bug_status", "bug_severity", "reclassify", "reanalyse"]);

const draft = (f: ChangeFacts, rest: Pick<LiveDraft, "keys" | "kind" | "field"> & Partial<LiveDraft>): LiveDraft => ({
  entryId: f.entryId,
  before: null,
  after: null,
  writer: f.writer,
  undo: f.undo,
  operation: f.operation,
  ...rest,
});

const present = (...keys: (string | null | undefined)[]): string[] => [
  ...new Set(keys.filter((k): k is string => typeof k === "string" && k !== "")),
];

/** What a change plays, per operation; an undo plays the other way (a merged request comes back). */
function draftsOf(f: ChangeFacts): LiveDraft[] {
  const op = f.operation;
  if (op === "rename") {
    return [draft(f, { keys: [f.target], kind: "rewrite", field: "title", before: f.before, after: f.after })];
  }
  const row = ROW_OPS[op];
  if (row) {
    // merge: the absorbed goes, the kept changes; delete: it goes; create: it comes, its title typed from nothing
    const own = f.subject ?? f.target;
    const out: LiveDraft[] = [];
    const comes = row === "create" ? !f.undo : f.undo;
    out.push(
      draft(f, {
        keys: [own],
        kind: comes ? "added" : "removed",
        field: comes ? "title" : null,
        before: comes ? "" : null,
        after: comes && row === "create" ? f.subjectTitle : null,
      }),
    );
    if (row === "merge" && f.destination) out.push(draft(f, { keys: [f.destination], kind: "touched", field: null }));
    for (const m of f.members) if (m !== own) out.push(draft(f, { keys: [m], kind: "touched", field: null }));
    return out;
  }
  if (NEED_OPS.has(op)) {
    // a need's chip (Flux) knows its feedback, not its key: the change names both
    const keys = present(f.target, f.needFeedback);
    const out: LiveDraft[] = [];
    if (op === "edit_need" && f.before !== null && f.after !== null) {
      out.push(draft(f, { keys, kind: "rewrite", field: "statement", before: f.before, after: f.after }));
    } else if (op === "edit_need") {
      out.push(draft(f, { keys, kind: "rewrite", field: "statement" }));
    }
    out.push(draft(f, { keys, kind: "touched", field: "placement" }));
    for (const k of present(f.source, f.destination)) out.push(draft(f, { keys: [k], kind: "touched", field: null }));
    return out;
  }
  if (op === "reprioritize") return [draft(f, { keys: [f.target], kind: "moved", field: null })];
  if (TOUCH_OPS.has(op)) {
    return present(f.target, f.source, f.destination).map((k) => draft(f, { keys: [k], kind: "touched", field: null }));
  }
  return [];
}

/** The PO acted (`po`), or applied René's proposal (`rene`: whose words, the proposal says); an undo: as shown. */
function writerOfView(view: Pick<ChangeView, "actor" | "undoes_id">): LiveWriter | null {
  if (view.undoes_id !== null) return "shown";
  return view.actor === "po" ? "po" : null;
}

function factsOfDetail(d: ChangeDetail | null): Pick<ChangeFacts, "subject" | "destination" | "source" | "needFeedback" | "members" | "subjectTitle"> {
  return {
    subject: d?.subject?.key ?? null,
    destination: d?.destination?.key ?? null,
    source: d?.source?.key ?? null,
    needFeedback: d?.need?.feedback_key ?? d?.feedback ?? null,
    members: d?.members ?? [],
    subjectTitle: d?.subject?.title ?? null,
  };
}

/** A change the page applied (`POST /changes`, an undo): the API's words; René's applied proposal goes through `draftsOfProposal`. */
export function draftsOfChange(view: ChangeView): LiveDraft[] {
  return draftsOf({
    operation: view.operation,
    target: view.target.key,
    undo: view.undoes_id !== null,
    before: view.before,
    after: view.after,
    writer: writerOfView(view),
    entryId: view.id,
    ...factsOfDetail(view.detail),
  });
}

/**
 * Whose words a decided proposal applied: René's as he wrote them (« Appliquer », « Valider »), or the PO's when they
 * edited them first (`applied` differs from René's `after`).
 */
export function proposalWriter(view: Pick<ProposalView, "applied" | "after">): LiveWriter {
  return view.applied === null || view.applied === view.after ? "rene" : "po";
}

/** A proposal the PO just applied (its card's answer): René's words, or theirs. Nothing for a proposal not applied. */
export function draftsOfProposal(view: ProposalView): LiveDraft[] {
  if (view.status !== "applied") return [];
  const words = proposalWriter(view);
  const facts = factsOfDetail(view.detail);
  return draftsOf({
    operation: view.operation,
    target: view.target.key,
    undo: false,
    before: view.before,
    after: view.applied ?? view.after,
    writer: words,
    entryId: view.entry_id,
    ...facts,
    subjectTitle: view.operation === "create" ? (view.applied ?? facts.subjectTitle ?? view.after) : facts.subjectTitle,
  });
}

/**
 * A change heard on the stream: keys only, no words. Its writer: the PO's own change (`proposed` false); for René's
 * proposal they accepted, `proposal` (read by the caller from `GET /proposals/{id}`) says whose words, else unknown.
 */
/**
 * A story heard on the stream (the Stories lane's rows): drafted or restored, its row comes in, its title typed (René
 * drafted it); deleted, its row goes; edited, its title is the PO's. `refs` starts with its key (« US-7 »). A bug's
 * sheet has no key of its own: its event names its request first, and its title plays under `sheetKey` (the sheet
 * pane's title), never as the request's.
 */
const STORY_KINDS: Partial<Record<Heard["type"], Pick<LiveDraft, "kind" | "field" | "writer">>> = {
  "story.drafted": { kind: "added", field: "title", writer: "rene" },
  "story.restored": { kind: "added", field: "title", writer: "shown" },
  "story.deleted": { kind: "removed", field: null, writer: null },
  "story.edited": { kind: "rewrite", field: "title", writer: "po" },
};

function draftsOfStory(heard: Heard): LiveDraft[] {
  const shape = STORY_KINDS[heard.type];
  const first = heard.refs[0];
  if (!shape || first === undefined) return [];
  const key = heard.kind === "bug" ? (first.startsWith("REQ-") ? sheetKey(first) : null) : first.startsWith("US-") ? first : null;
  if (key === null) return [];
  return [{ ...shape, keys: [key], entryId: null, before: shape.kind === "added" ? "" : null, after: null, undo: false, operation: "create" }];
}

/** The live key of a bug's sheet, from its request's (« REQ-263 » → « REQ-263/sheet »): its pane's title plays it. */
export function sheetKey(requestKey: string): string {
  return `${requestKey}/sheet`;
}

export function draftsOfHeard(heard: Heard, proposal?: Pick<ProposalView, "applied" | "after"> | null): LiveDraft[] {
  if (heard.type.startsWith("story.")) return draftsOfStory(heard);
  if ((heard.type !== "change.applied" && heard.type !== "change.undone") || heard.operation === null) return [];
  const undo = heard.type === "change.undone";
  const writer: LiveWriter | null = undo ? "shown" : !heard.proposed ? "po" : proposal ? proposalWriter(proposal) : null;
  const d = heard.detail;
  return draftsOf({
    operation: heard.operation,
    target: heard.refs[0] ?? "",
    undo,
    before: null,
    after: null,
    writer,
    entryId: null,
    subject: d?.subject ?? null,
    destination: d?.destination ?? null,
    source: d?.source ?? null,
    needFeedback: d?.need_feedback ?? d?.feedback ?? null,
    members: d?.members ?? [],
    subjectTitle: null,
  }).filter((e) => e.keys.length > 0 && e.keys[0] !== "");
}

// ── What a text plays ────────────────────────────────────────────────────────────────────────────────

/** A text on screen asks: is there a change of mine to play now? */
export type TextQuery = {
  key: string;
  field: LiveField;
  /** The text the API gives now. */
  text: string;
  /** What this text showed before (null: just mounted). */
  prev: string | null;
  /** The entries it played already. */
  played: ReadonlySet<string>;
  /** When it mounted: entries older than that by `MOUNT_GRACE_MS` are not its to play. */
  mountedAt: number;
};

export type Play = { entry: LiveEntry; before: string; after: string };

/**
 * The newest fresh entry for this text that matches it: its `after` is the text shown now (the refetch landed), or, for
 * an entry with no words (the stream), the text just changed (or a new row's title just came): from what it showed to
 * what it shows. An entry whose `after` is not shown yet waits for the refetch; it never invents a text.
 */
export function pickPlay(entries: readonly LiveEntry[], q: TextQuery): Play | null {
  for (let i = entries.length - 1; i >= 0; i--) {
    const e = entries[i];
    if (e.field !== q.field || !e.keys.includes(q.key) || q.played.has(e.id)) continue;
    if (e.kind !== "rewrite" && e.kind !== "added") continue;
    if (e.at < q.mountedAt - MOUNT_GRACE_MS) continue;
    if (e.after !== null) {
      if (e.after !== q.text) continue;
      const before = e.before ?? q.prev ?? "";
      if (before === q.text) continue;
      return { entry: e, before, after: q.text };
    }
    if (q.prev !== null && q.prev !== q.text) return { entry: e, before: q.prev, after: q.text };
    if (q.prev === null && e.kind === "added") return { entry: e, before: "", after: q.text };
  }
  return null;
}

/** A row asks: did something happen to me just now (`kind`), not yet shown here? */
export function rowEntry(
  entries: readonly LiveEntry[],
  key: string,
  kinds: readonly LiveKind[],
  played: ReadonlySet<string>,
  mountedAt: number,
): LiveEntry | null {
  for (let i = entries.length - 1; i >= 0; i--) {
    const e = entries[i];
    if (!kinds.includes(e.kind) || !e.keys.includes(key) || played.has(e.id)) continue;
    if (e.at < mountedAt - MOUNT_GRACE_MS) continue;
    return e;
  }
  return null;
}

/**
 * How a change plays: `type` (René's rewrite), `flash-ai` (René's words, less motion asked), `flash-po` (the PO's words:
 * at once, a neutral highlight, the PO's mark), `flash` (the writer not known: neutral, no one's mark).
 * `shownAsRene`: the text on screen carries René's mark now (for `shown`).
 */
export type PlayMode = "type" | "flash-ai" | "flash-po" | "flash";

export function playMode(writer: LiveWriter | null, shownAsRene: boolean, reduced: boolean): PlayMode {
  const rene = writer === "rene" || (writer === "shown" && shownAsRene);
  if (rene) return reduced ? "flash-ai" : "type";
  if (writer === "po" || writer === "shown") return "flash-po";
  return "flash";
}

// ── René's rewrite ───────────────────────────────────────────────────────────────────────────────────

/** The old text is erased at this multiple of the typing pace, and never over more than `ERASE_MAX_MS`. */
const ERASE_PACE = 3;
const ERASE_MAX_MS = 450;
/** Once typed, the violet stays this long, then the text settles to its own ink. */
export const SETTLE_MS = 900;
/** A flash (a highlight, no typing) lasts this long. */
export const FLASH_MS = 1400;

export type Rewrite = {
  before: string;
  after: string;
  /** What both say alike, kept on screen throughout. */
  prefix: number;
  phase: "erase" | "type" | "settle" | "done";
  /** Characters of `before` past the prefix still on screen (erase). */
  left: number;
  /** The fraction of a character the last erase step owed. */
  carry: number;
  /** The typing, reveal.ts's: `after` from the prefix, at the chat's pace, its tail within `MAX_TAIL_S`. */
  reveal: Reveal;
  /** Time spent settling. */
  settled: number;
};

export function startRewrite(before: string, after: string, rate: number): Rewrite {
  const prefix = commonPrefix(before, after);
  const base: Reveal = { ...startReveal(rate), target: after.slice(0, prefix), shown: prefix };
  const left = before.length - prefix;
  return {
    before,
    after,
    prefix,
    phase: left > 0 ? "erase" : "type",
    left,
    carry: 0,
    reveal: retarget(base, after, true),
    settled: 0,
  };
}

/** `ms` later. */
export function stepRewrite(r: Rewrite, ms: number): Rewrite {
  if (ms <= 0 || r.phase === "done") return r;
  if (r.phase === "erase") {
    const total = r.before.length - r.prefix;
    const pace = Math.max(clampRate(r.reveal.rate) * ERASE_PACE, (total * 1000) / ERASE_MAX_MS);
    const budget = (pace * ms) / 1000 + r.carry;
    const whole = Math.floor(budget + 1e-9);
    const left = Math.max(0, r.left - whole);
    return left === 0 ? { ...r, left, carry: 0, phase: "type" } : { ...r, left, carry: budget - whole };
  }
  if (r.phase === "type") {
    const reveal = advance(r.reveal, ms);
    return reveal.shown >= r.after.length ? { ...r, reveal, phase: "settle" } : { ...r, reveal };
  }
  const settled = r.settled + ms;
  return settled >= SETTLE_MS ? { ...r, settled, phase: "done" } : { ...r, settled };
}

/**
 * What the text shows: `written` in ink, then `rest` in its place under the shimmer (the box keeps the size of the
 * longer of the two while the old text is erased, the new one's while it is typed). `writing`: René's mark waves.
 */
export function rewriteView(r: Rewrite): { written: string; rest: string; writing: boolean } {
  if (r.phase === "erase") {
    const end = r.prefix + r.left;
    // the erased words keep their place, and a longer new text its own already: the box never grows mid-way
    const room = r.after.length > r.before.length ? r.after.slice(r.before.length) : "";
    return { written: r.before.slice(0, end), rest: r.before.slice(end) + room, writing: true };
  }
  if (r.phase === "type") {
    return { written: r.after.slice(0, r.reveal.shown), rest: r.after.slice(r.reveal.shown), writing: true };
  }
  return { written: r.after, rest: "", writing: false };
}

// ── Rows ─────────────────────────────────────────────────────────────────────────────────────────────

/** A list's rows by key, with the ones that just left kept a moment (`leaving`) to fade out, at their last place. */
export type RowPhase = "steady" | "entering" | "leaving";

/**
 * The rows to draw: the new list, with each row a live change just removed kept at its last place to fade out, and
 * each row a live change just added marked `entering`. Rows that come or go for any other reason (a filter, a page)
 * simply show or not.
 */
export function listPhases(
  prevKeys: readonly string[],
  nextKeys: readonly string[],
  entries: readonly LiveEntry[],
): { keys: string[]; phase: Map<string, RowPhase> } {
  const next = new Set(nextKeys);
  const prev = new Set(prevKeys);
  const removed = new Set(entries.filter((e) => e.kind === "removed").flatMap((e) => e.keys));
  const added = new Set(entries.filter((e) => e.kind === "added").flatMap((e) => e.keys));
  const phase = new Map<string, RowPhase>();
  const keys = [...nextKeys];
  for (const k of nextKeys) phase.set(k, !prev.has(k) && added.has(k) ? "entering" : "steady");
  // a row that left: at the place it had among the rows before it that stay
  prevKeys.forEach((k, i) => {
    if (next.has(k) || !removed.has(k)) return;
    const anchor = prevKeys.slice(0, i).reverse().find((p) => next.has(p));
    const at = anchor === undefined ? 0 : keys.indexOf(anchor) + 1;
    keys.splice(at, 0, k);
    phase.set(k, "leaving");
  });
  return { keys, phase };
}

/** How far each row moved (px, new top minus old), for a FLIP slide; rows that did not move, or are new, are left out. */
export function flipShifts(prev: ReadonlyMap<string, number>, next: ReadonlyMap<string, number>): Map<string, number> {
  const shifts = new Map<string, number>();
  for (const [key, top] of next) {
    const was = prev.get(key);
    if (was === undefined) continue;
    const dy = was - top;
    if (Math.abs(dy) >= 1) shifts.set(key, dy);
  }
  return shifts;
}
