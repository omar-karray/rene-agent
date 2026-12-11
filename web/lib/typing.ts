/**
 * Everything René says, written as he writes it (owner, 2026-12-11, streaming round 2: « All that René says needs
 * streaming, like René is writing to us »). reveal.ts lets out a free answer's Markdown; this module lets out the rest
 * of a turn: the guided analysis's steps and their lines, the cards (a proposal, a story), the switch lines, the
 * « after » lines, the session's summary. Pure and clock-free, like reveal.ts: the caller passes the time.
 *
 * A turn's entries that arrive live go in one queue (`Queue`), revealed in order, each one starting when the one before
 * it is written, at the chat's measured pace. An entry declares its texts as fields (`Field`), each at a place (`key`,
 * sortable: `fieldKey(3, 1)` is « 003.001 ») so the order is the layout's, whatever order React mounts them in. A field
 * whose data is still loading (a card waiting for its proposal) is `blocking`: the entry waits there, its frame on screen.
 */
import { CHUNK_MS } from "./reveal.ts"; // with its extension: `node --test` loads it

/** A text an entry writes: its place in the entry, its length; `blocking` while its data is still loading. */
export type Field = { key: string; len: number; blocking?: boolean };

/** A field's place from its path in the entry (a section, a line, a part of the line): sortable as a string. */
export function fieldKey(...path: readonly number[]): string {
  return path.map((n) => String(n).padStart(3, "0")).join(".");
}

/** A field's place inside a scope (a card in a step): `scoped("007", "001")` is « 007.001 ». */
export function scoped(scope: string, key: string): string {
  return scope === "" ? key : `${scope}.${key}`;
}

export type Allotment = {
  /** Characters shown per field key. */
  shown: ReadonlyMap<string, number>;
  /** Every field is whole and none is loading: the entry is written. */
  written: boolean;
  /** A field is still loading: nothing after it is shown yet. */
  blocked: boolean;
  /** The characters the entry writes, as far as its loaded fields say. */
  total: number;
};

/**
 * `budget` characters of an entry, given out in its fields' order: each field shows what the budget reaches; a loading
 * field stops it (its frame waits, nothing after it starts).
 */
export function allot(fields: readonly Field[], budget: number): Allotment {
  const sorted = [...fields].sort((a, b) => (a.key < b.key ? -1 : a.key > b.key ? 1 : 0));
  const shown = new Map<string, number>();
  let left = Math.max(0, Math.floor(budget));
  let blocked = false;
  let total = 0;
  for (const f of sorted) {
    total += f.len;
    if (blocked) {
      shown.set(f.key, 0);
      continue;
    }
    if (f.blocking) {
      blocked = true;
      shown.set(f.key, 0);
      continue;
    }
    const n = Math.min(f.len, left);
    shown.set(f.key, n);
    left -= n;
  }
  const written = !blocked && sorted.every((f) => (shown.get(f.key) ?? 0) >= f.len);
  return { shown, written, blocked, total };
}

/** Every field under `scope` (a card) is whole: its answers can be pressed. */
export function scopeWritten(fields: readonly Field[], shown: ReadonlyMap<string, number>, scope: string): boolean {
  return fields.every((f) => !(f.key === scope || f.key.startsWith(`${scope}.`)) || (!f.blocking && (shown.get(f.key) ?? 0) >= f.len));
}

// ── The queue ─────────────────────────────────────────────────────────────────────────────────────────

export type Queue = {
  /** The entries to write, in the order they arrived (never reordered). */
  items: readonly string[];
  /** The entry being written; those before it are written, those after it wait (not on screen yet). */
  cursor: number;
  /** Characters of the current entry let out. */
  budget: number;
  /** The fraction of a character the last step owed. */
  carry: number;
  /** Reduced motion: the time left before the next entry appears. */
  wait: number;
};

export const EMPTY_QUEUE: Queue = { items: [], cursor: 0, budget: 0, carry: 0, wait: 0 };

/** New entries at the end, in their order; one already queued keeps its place. */
export function enqueue(q: Queue, ids: readonly string[]): Queue {
  const known = new Set(q.items);
  const added = ids.filter((id, i) => !known.has(id) && ids.indexOf(id) === i);
  return added.length === 0 ? q : { ...q, items: [...q.items, ...added] };
}

/** The PO moved on (a new message, another thread, another page): every queued entry shows whole, in its order. */
export function flush(q: Queue): Queue {
  return q.cursor >= q.items.length ? q : { ...q, cursor: q.items.length, budget: 0, carry: 0, wait: 0 };
}

export type Phase = "waiting" | "writing" | "written";

/** Where an entry stands: not on screen yet, being written, or whole (as is any entry the queue never held). */
export function phaseOf(q: Queue, id: string): Phase {
  const at = q.items.indexOf(id);
  if (at < 0 || at < q.cursor) return "written";
  return at === q.cursor && q.wait <= 0 ? "writing" : "waiting"; // reduced motion: the next entry waits its chunk
}

/** The entry being written, as its fields stand after its first commit (`mounted`). */
export type Current = { mounted: boolean; fields: readonly Field[] };

/**
 * `ms` later, at `rate` characters a second. The current entry is let out until it is written (a loading field holds
 * it), then the next one starts. Reduced motion: each entry is shown whole, the next one `CHUNK_MS` later.
 */
export function stepQueue(q: Queue, ms: number, rate: number, current: Current | null, reduced = false): Queue {
  if (q.cursor >= q.items.length || ms <= 0) return q;
  if (q.wait > 0) return { ...q, wait: Math.max(0, q.wait - ms) }; // the next entry is not on screen yet
  if (current === null || !current.mounted) return q;
  const now = allot(current.fields, q.budget);
  // Reduced motion: the chunk's pause follows an entry that showed something; one with nothing to write (a skill change
  // that says nothing) costs no blank on screen.
  if (now.written) return { ...q, cursor: q.cursor + 1, budget: 0, carry: 0, wait: reduced && now.total > 0 ? CHUNK_MS : 0 };
  if (reduced) return { ...q, budget: now.total, carry: 0 };
  const budget = (rate * ms) / 1000 + q.carry;
  const whole = Math.floor(budget + 1e-9);
  return { ...q, budget: Math.min(now.total, q.budget + whole), carry: Math.max(0, budget - whole) };
}

/** Nothing left to write. */
export function idle(q: Queue): boolean {
  return q.cursor >= q.items.length;
}
