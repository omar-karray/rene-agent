import assert from "node:assert/strict";
import { test } from "node:test";
import { CHUNK_MS } from "./reveal.ts";
import {
  EMPTY_QUEUE,
  allot,
  enqueue,
  fieldKey,
  flush,
  idle,
  phaseOf,
  scopeWritten,
  scoped,
  stepQueue,
  type Field,
  type Queue,
} from "./typing.ts";

/** Steps `q` by `frame` ms for `ms`, its entries' fields from `fieldsOf`. */
function run(q: Queue, ms: number, rate: number, fieldsOf: (id: string) => Field[], reduced = false, frame = 16): Queue {
  let s = q;
  for (let t = 0; t < ms; t += frame) {
    const id = s.items[s.cursor];
    s = stepQueue(s, Math.min(frame, ms - t), rate, id === undefined ? null : { mounted: true, fields: fieldsOf(id) }, reduced);
  }
  return s;
}

// ── Fields ────────────────────────────────────────────────────────────────────────────────────────────

test("fields: written in the layout's order, whatever order they were declared in", () => {
  const fields: Field[] = [
    { key: fieldKey(7, 2), len: 10 }, // the card's need sentence
    { key: fieldKey(1, 0), len: 5 }, // René's line before the card
    { key: fieldKey(7, 0), len: 4 }, // the card's title
  ];
  const a = allot(fields, 7);
  assert.equal(a.shown.get(fieldKey(1, 0)), 5, "the line before the card first");
  assert.equal(a.shown.get(fieldKey(7, 0)), 2, "then the card's title");
  assert.equal(a.shown.get(fieldKey(7, 2)), 0, "then its sentence");
  assert.equal(a.written, false);
  assert.equal(allot(fields, 19).written, true);
  assert.ok(fieldKey(2) < fieldKey(10), "places sort as numbers");
});

test("fields: a card still loading holds the entry at its frame; nothing after it starts", () => {
  const fields: Field[] = [
    { key: fieldKey(1), len: 3 },
    { key: fieldKey(7), len: 0, blocking: true },
    { key: fieldKey(8), len: 4 },
  ];
  const a = allot(fields, 100);
  assert.equal(a.shown.get(fieldKey(1)), 3);
  assert.equal(a.shown.get(fieldKey(8)), 0, "the line after the card waits for it");
  assert.equal(a.blocked, true);
  assert.equal(a.written, false);
  const whole = allot(fields, Infinity); // reduced motion: the entry whole at once, the loading card still holding
  assert.equal(whole.shown.get(fieldKey(1)), 3);
  assert.equal(whole.shown.get(fieldKey(8)), 0);
});

test("card: its answers open only once every one of its fields is whole", () => {
  const card = fieldKey(7);
  const fields: Field[] = [
    { key: fieldKey(1), len: 3 },
    { key: scoped(card, fieldKey(0)), len: 4 }, // title
    { key: scoped(card, fieldKey(2)), len: 6 }, // the need's sentence
    { key: fieldKey(9), len: 5 }, // a line after the card
  ];
  assert.equal(scopeWritten(fields, allot(fields, 8).shown, card), false, "half the sentence: still closed");
  assert.equal(scopeWritten(fields, allot(fields, 13).shown, card), true, "the card is whole: open, though the line after it is not");
  assert.equal(scopeWritten([{ key: card, len: 0, blocking: true }], new Map(), card), false, "a card still loading: closed");
});

// ── The queue ─────────────────────────────────────────────────────────────────────────────────────────

const LENS: Record<string, number> = { switch: 20, step: 60, after: 30, summary: 40 };
const one = (id: string): Field[] => [{ key: fieldKey(0), len: LENS[id] }];

test("queue: entries in their order, each starting when the one before it is written, at the pace", () => {
  let q = enqueue(EMPTY_QUEUE, ["switch", "step"]);
  q = enqueue(q, ["step", "after", "summary"]);
  assert.deepEqual(q.items, ["switch", "step", "after", "summary"], "never reordered, never twice");
  assert.equal(phaseOf(q, "switch"), "writing");
  assert.equal(phaseOf(q, "step"), "waiting", "not on screen yet");
  q = run(q, 100, 100, one); // 10 characters
  assert.equal(q.budget, 10);
  assert.equal(phaseOf(q, "step"), "waiting");
  q = run(q, 200, 100, one); // the switch line (20) is written: the step starts
  assert.equal(phaseOf(q, "switch"), "written");
  assert.equal(phaseOf(q, "step"), "writing");
  q = run(q, 2000, 100, one); // 150 characters in all, and a frame per hand-over
  assert.equal(idle(q), true);
  assert.equal(phaseOf(q, "unknown"), "written", "an entry the queue never held is whole (already in the thread)");
});

test("queue: an entry waits for its first commit, and for its loading card", () => {
  let q = enqueue(EMPTY_QUEUE, ["step"]);
  q = stepQueue(q, 16, 100, { mounted: false, fields: [] });
  assert.equal(q.budget, 0, "not mounted: its fields are not known yet");
  q = stepQueue(q, 16, 100, { mounted: true, fields: [] });
  assert.equal(idle(q), true, "an entry with nothing to write is written");
  q = enqueue(EMPTY_QUEUE, ["step"]);
  const loading: Field[] = [{ key: fieldKey(0), len: 5 }, { key: fieldKey(7), len: 0, blocking: true }];
  for (let i = 0; i < 100; i++) q = stepQueue(q, 16, 100, { mounted: true, fields: loading });
  assert.equal(phaseOf(q, "step"), "writing", "its card's data has not come: it waits, its frame on screen");
});

test("interruption: a new message, another thread or page flushes the queue whole, in order", () => {
  let q = enqueue(EMPTY_QUEUE, ["switch", "step", "after"]);
  q = run(q, 100, 100, one);
  q = flush(q);
  assert.equal(idle(q), true);
  assert.deepEqual(q.items, ["switch", "step", "after"], "nothing dropped, nothing reordered");
  assert.deepEqual(
    q.items.map((id) => phaseOf(q, id)),
    ["written", "written", "written"],
  );
  q = enqueue(q, ["next"]);
  assert.equal(phaseOf(q, "next"), "writing", "what comes after the flush is written as usual");
});

test("reduced motion: each entry whole, one after the other, a chunk apart", () => {
  let q = enqueue(EMPTY_QUEUE, ["switch", "step"]);
  q = run(q, 16, 100, one, true);
  assert.equal(q.budget, LENS.switch, "the first entry whole at once");
  q = run(q, 16, 100, one, true);
  assert.equal(phaseOf(q, "step"), "waiting", "the next one waits its chunk");
  let gap = q;
  for (let t = 0; t < CHUNK_MS; t += 16) gap = stepQueue(gap, 16, 100, { mounted: false, fields: [] }, true);
  assert.equal(phaseOf(gap, "step"), "writing", "the chunk passes while the next entry is off screen");
  q = run(q, CHUNK_MS, 100, one, true);
  assert.equal(phaseOf(q, "step"), "writing");
  q = run(q, 16, 100, one, true);
  assert.equal(q.budget, LENS.step, "whole too");
});

test("reduced motion: an entry with nothing to write (a skill change that says nothing) costs no pause", () => {
  let q = enqueue(EMPTY_QUEUE, ["silent", "step"]);
  q = run(q, 16, 100, (id) => (id === "silent" ? [] : one(id)), true);
  assert.equal(phaseOf(q, "silent"), "written");
  assert.equal(phaseOf(q, "step"), "writing", "the next entry at once, no blank chunk");
});
