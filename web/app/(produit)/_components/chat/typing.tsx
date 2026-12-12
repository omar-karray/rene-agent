"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { usePathname } from "next/navigation";
import type { ChatEntry, ChatState } from "@/lib/assistant";
import { turnClosed, withoutRepeats } from "@/lib/chat-view";
import type { Heard } from "@/lib/heard";
import {
  EMPTY_QUEUE,
  allot,
  enqueue,
  flush,
  idle,
  phaseOf,
  scopeWritten,
  scoped,
  stepQueue,
  type Field,
  type Phase,
  type Queue,
} from "@/lib/typing";
import { cn } from "@/lib/utils";
import { RefChip } from "./refs";
import { useReducedMotion } from "./use-reveal";

/*
 * René writing everything he says (lib/typing.ts): the thread's queue (`useTypingQueue`, `TypingQueue`), an entry of it
 * (`TypingItem`: not on screen while it waits its turn), a card or a part inside an entry (`TypingScope`), and the
 * texts that are written (`Typed`, `TypedKeys`, `TypedChip`). A text not yet reached keeps its place, hidden under the
 * shimmer (`.typing-rest`): the entry has its final size from its first frame, nothing moves as it fills.
 */

/** An entry stays unmounted this long while it is its turn (its frame not drawn: the console's panel, a closed list): it is passed. */
const STALL_MS = 1500;

type QueueApi = {
  phase: (id: string) => Phase;
  view: (id: string) => { shown: ReadonlyMap<string, number>; fields: readonly Field[] };
  register: (id: string, key: string, field: Field | null) => void;
  mount: (id: string) => void;
};

const QueueContext = createContext<QueueApi | null>(null);

type ItemApi = {
  phase: Phase;
  scope: string;
  shown: ReadonlyMap<string, number>;
  fields: readonly Field[];
  register: (key: string, field: Field | null) => void;
};

const ItemContext = createContext<ItemApi | null>(null);

/**
 * A turn's entries that René writes, by a stable id: the same entry keeps its id when the thread is read again.
 * `holding`: the live turn whose answer is not in yet; its cards wait for it (René logic 1: René's words, then the cards
 * under them), queued once it lands, so they are written after it.
 */
function queueIds(entries: readonly ChatEntry[], turns: ReadonlySet<number>, holding: number | null = null): string[] {
  const ids: string[] = [];
  const count = new Map<string, number>();
  for (const e of withoutRepeats(entries)) { // a line a card already says is not drawn: never waited for
    if (!turns.has(e.turn)) continue;
    if (e.kind === "tool") {
      if (e.turn !== holding && (e.story_id !== undefined || e.proposal_id != null || e.preview)) ids.push(cardId(e.id));
      continue;
    }
    const kind = e.kind === "answer" && e.guided ? "guided" : e.kind;
    if (kind !== "guided" && kind !== "skill" && kind !== "after") continue;
    if (e.kind === "after") {
      ids.push(afterId(e.heard.id));
      continue;
    }
    const n = count.get(`${kind}-${e.turn}`) ?? 0;
    count.set(`${kind}-${e.turn}`, n + 1);
    ids.push(`${kind}-${e.turn}-${n}`);
  }
  return ids;
}

/** The id of an entry of the thread in the queue (`Entry`'s wrapper reads it): null for what René does not write. */
export function entryId(entry: ChatEntry, entries: readonly ChatEntry[]): string | null {
  if (entry.kind === "after") return afterId(entry.heard.id);
  const kind = entry.kind === "answer" && entry.guided ? "guided" : entry.kind;
  if (kind !== "guided" && kind !== "skill") return null;
  let n = 0;
  for (const e of entries) {
    if (e === entry) break;
    if (e.turn === entry.turn && (e.kind === "answer" && e.guided ? "guided" : e.kind) === kind) n++;
  }
  return `${kind}-${entry.turn}-${n}`;
}

export const cardId = (toolId: string) => `card-${toolId}`;
export const afterId = (heardId: number) => `after-${heardId}`;

/**
 * The thread's queue: the entries that arrive live in a turn (a guided step, a switch line, a card under a tool call)
 * and the « after » lines heard live, written in order at `rate`. It waits while a free answer streams (`paused`), and
 * shows everything whole at once when the PO moves on: a new message, another thread, another page.
 */
export function useTypingQueue({
  chat,
  heard,
  threadId,
  rate,
  paused,
}: {
  chat: ChatState;
  heard: readonly Heard[];
  threadId: string | null;
  rate: number;
  paused: boolean;
}): QueueApi {
  const reduced = useReducedMotion();
  const pathname = usePathname();
  const [queue, setQueue] = useState<Queue>(EMPTY_QUEUE);
  const [fields, setFields] = useState<Readonly<Record<string, Readonly<Record<string, Field>>>>>({});
  const [mounted, setMounted] = useState<ReadonlySet<string>>(new Set());
  // Which turns were seen live, and what each already held then (never replayed); the « after » lines heard before.
  const live = useRef<{ thread: string | null; turns: Set<number>; before: Set<string>; heard: Set<number> | null }>({
    thread: threadId,
    turns: new Set(),
    before: new Set(),
    heard: null,
  });

  // What arrived live, into the queue before paint (an entry never shows whole for a frame, then waits).
  useLayoutEffect(() => {
    const seen = live.current;
    if (seen.thread !== threadId) {
      live.current = { thread: threadId, turns: new Set(), before: new Set(), heard: null };
      setQueue((q) => flush(q));
      return;
    }
    const { entries } = chat;
    const turn = chat.live?.turn ?? null;
    if (turn !== null && !seen.turns.has(turn)) {
      seen.turns.add(turn);
      for (const id of queueIds(entries, new Set([turn]))) seen.before.add(id);
    }
    if (seen.heard === null) seen.heard = new Set(heard.map((h) => h.id));
    const holding = turn !== null && !turnClosed(entries, turn) ? turn : null;
    const ids = queueIds(entries, seen.turns, holding).filter((id) => !seen.before.has(id));
    for (const h of heard) if (!seen.heard.has(h.id)) ids.push(afterId(h.id));
    if (ids.length > 0) setQueue((q) => enqueue(q, ids));
  }, [chat, heard, threadId]);

  // The PO moved on: a new message (pending until the API takes it), another page. Everything shows whole, in order.
  const sending = chat.entries.some((e) => e.kind === "user" && e.pending === true);
  const page = useRef(pathname);
  useLayoutEffect(() => {
    if (sending || page.current !== pathname) {
      page.current = pathname;
      setQueue((q) => flush(q));
    }
  }, [sending, pathname]);

  // The clock, read in the frame callback: what the latest render knew.
  const latest = useRef({ queue, fields, mounted, rate, reduced });
  useEffect(() => {
    latest.current = { queue, fields, mounted, rate, reduced };
  });

  const running = !idle(queue) && !paused;
  useEffect(() => {
    if (!running) return;
    let frame = 0;
    let prev = performance.now();
    let stalled = 0;
    const step = (now: number) => {
      const ms = Math.min(now - prev, 250);
      prev = now;
      const { queue: seen, fields: f, mounted: m, rate: r, reduced: red } = latest.current;
      // an entry whose frame is never drawn (the console's panel has no « after » list) is passed, as if written
      const waiting = seen.items[seen.cursor];
      stalled = waiting !== undefined && !m.has(waiting) && seen.wait <= 0 ? stalled + ms : 0;
      const pass = stalled >= STALL_MS ? waiting : undefined;
      if (pass !== undefined) stalled = 0;
      setQueue((q) => {
        const id = q.items[q.cursor];
        if (id === undefined) return q;
        if (id === pass) return { ...q, cursor: q.cursor + 1, budget: 0, carry: 0 };
        return stepQueue(q, ms, r, { mounted: m.has(id), fields: Object.values(f[id] ?? {}) }, red);
      });
      frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [running]);

  const register = useCallback((id: string, key: string, field: Field | null) => {
    setFields((all) => {
      const mine = all[id] ?? {};
      const was = mine[key];
      if (field === null ? was === undefined : was && was.len === field.len && !!was.blocking === !!field.blocking) return all;
      const next = { ...mine };
      if (field === null) delete next[key];
      else next[key] = field;
      return { ...all, [id]: next };
    });
  }, []);
  const mount = useCallback((id: string) => {
    setMounted((all) => (all.has(id) ? all : new Set(all).add(id)));
  }, []);

  return useMemo<QueueApi>(
    () => ({
      phase: (id) => phaseOf(queue, id),
      view: (id) => {
        const list = Object.values(fields[id] ?? {});
        // Reduced motion: the entry whole from its first frame (a loading card still holds what follows it).
        const budget = queue.items[queue.cursor] !== id ? 0 : reduced ? Infinity : queue.budget;
        return { shown: allot(list, budget).shown, fields: list };
      },
      register,
      mount,
    }),
    [queue, fields, register, mount, reduced],
  );
}

export function TypingQueue({ value, children }: { value: QueueApi; children: ReactNode }) {
  return <QueueContext.Provider value={value}>{children}</QueueContext.Provider>;
}

/** An entry René writes: off screen while it waits its turn, written while it is its turn, whole after. */
export function TypingItem({ id, children }: { id: string | null; children: ReactNode }) {
  const queue = useContext(QueueContext);
  if (queue === null || id === null) return <>{children}</>;
  const phase = queue.phase(id);
  if (phase === "waiting") return null;
  if (phase === "written") return <>{children}</>;
  return (
    <Writing id={id} queue={queue}>
      {children}
    </Writing>
  );
}

function Writing({ id, queue, children }: { id: string; queue: QueueApi; children: ReactNode }) {
  const { shown, fields } = queue.view(id);
  const { register: registerIn, mount } = queue;
  const register = useCallback((key: string, field: Field | null) => registerIn(id, key, field), [registerIn, id]);
  // After the children's: by then every field of the entry's first frame is declared.
  useLayoutEffect(() => mount(id), [mount, id]);
  const value = useMemo<ItemApi>(() => ({ phase: "writing", scope: "", shown, fields, register }), [shown, fields, register]);
  return <ItemContext.Provider value={value}>{children}</ItemContext.Provider>;
}

/** A part of an entry with its own place (a card in a step): its fields' keys under `at`. */
export function TypingScope({ at, children }: { at: string; children: ReactNode }) {
  const item = useContext(ItemContext);
  const value = useMemo(() => (item ? { ...item, scope: scoped(item.scope, at) } : null), [item, at]);
  return <ItemContext.Provider value={value}>{children}</ItemContext.Provider>;
}

/** The scope is whole (a card: its answers can be pressed), or nothing is being written here. */
export function useWritten(): boolean {
  const item = useContext(ItemContext);
  if (item === null) return true;
  return scopeWritten(item.fields, item.shown, item.scope) && item.fields.some((f) => f.key.startsWith(item.scope));
}

/** Being written now (a card's skeleton, its frame drawn before its data). */
export function useWriting(): boolean {
  return useContext(ItemContext) !== null;
}

/** Declares a field at `at` (its length, or loading) while the entry is written; how many of its characters show. */
function useField(at: string, len: number, blocking = false): number | null {
  const item = useContext(ItemContext);
  const key = item ? scoped(item.scope, at) : at;
  const register = item?.register;
  useLayoutEffect(() => {
    if (!register) return;
    register(key, { key, len, blocking });
    return () => register(key, null);
  }, [register, key, len, blocking]);
  if (item === null) return null;
  return item.shown.get(key) ?? 0;
}

/** Holds the entry at `at` while a card's data loads (its frame is on screen, nothing after it starts). */
export function useTypingHold(at: string, loading: boolean): void {
  const item = useContext(ItemContext);
  const key = item ? scoped(item.scope, at) : at;
  const register = item?.register;
  useLayoutEffect(() => {
    if (!register || !loading) return;
    register(key, { key, len: 0, blocking: true });
    return () => register(key, null);
  }, [register, key, loading]);
}

/** A text René writes: what is reached, then the rest in its place under the shimmer. */
export function Typed({ at, text }: { at: string; text: string }) {
  const shown = useField(at, text.length);
  if (shown === null || shown >= text.length) return <>{text}</>;
  return (
    <>
      {text.slice(0, shown)}
      <span aria-hidden className="typing-rest">
        {text.slice(shown)}
      </span>
    </>
  );
}

const TEXT_KEY = /\b(FB|REQ)-(\d{1,9})\b/g; // refs.tsx KeyedText's

/** `KeyedText` written: its words, and each key's chip once the writing passes it (before, its place under the shimmer). */
export function TypedKeys({ at, text, bare = false }: { at: string; text: string; bare?: boolean }) {
  const shown = useField(at, text.length);
  const n = shown ?? text.length;
  const parts: ReactNode[] = [];
  let last = 0;
  const words = (from: number, to: number) => {
    if (to <= from) return;
    const cut = Math.max(from, Math.min(to, n));
    if (cut > from) parts.push(text.slice(from, cut));
    if (cut < to)
      parts.push(
        <span key={`r${from}`} aria-hidden className="typing-rest">
          {text.slice(cut, to)}
        </span>,
      );
  };
  for (const match of text.matchAll(TEXT_KEY)) {
    const from = match.index ?? 0;
    const to = from + match[0].length;
    words(last, from);
    const type = match[1] === "FB" ? "feedback" : "request";
    parts.push(
      <RefChip
        key={from}
        value={{ type, id: Number(match[2]) }}
        bare={bare}
        className={cn("mx-0.5 align-baseline", n < to && "typing-chip")}
      />,
    );
    last = to;
  }
  words(last, text.length);
  return <>{parts}</>;
}

/** A unit René writes whole (a chip, a number): on screen once the writing reaches it, its place kept before. */
export function TypedUnit({ at, size, children }: { at: string; size: number; children: ReactNode }) {
  const shown = useField(at, size);
  if (shown === null || shown >= size) return <>{children}</>;
  return <span className="typing-unit">{children}</span>;
}

/**
 * Shown once the scope is whole (a card's status chip, its « Rien ne change » note); its place kept before (a box
 * that is no box, `contents`: its children lay out as if it were not there).
 */
export function AtEnd({ children }: { children: ReactNode }) {
  const written = useWritten();
  return <div className={cn("contents", !written && "invisible")}>{children}</div>;
}

/** Inside it nothing is written: a card answered elsewhere, or by an update, shows its final state at once. */
export function TypingWhole({ children }: { children: ReactNode }) {
  return <ItemContext.Provider value={null}>{children}</ItemContext.Provider>;
}

/** A ref chip René writes, as a unit. */
export function TypedChip({ at, value, bare = false }: { at: string; value: Parameters<typeof RefChip>[0]["value"]; bare?: boolean }) {
  const shown = useField(at, 6);
  const hidden = shown !== null && shown < 6;
  return <RefChip value={value} bare={bare} className={cn(hidden && "typing-chip")} />;
}
