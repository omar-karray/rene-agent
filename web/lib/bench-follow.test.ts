// « Follow » (lib/bench-follow.ts): the selection moves with the question a chat runs, a pick by hand turns it off,
// Follow back on jumps to the one running now. `node --test` strips the types; no network, no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import { followAfterPick, followTarget, leadChat, runningIn, runningNow, type FollowOn } from "./bench-follow.ts";
import { EMPTY_CHAT, SLOTS, type Slot, type WorkQuestion } from "./bench-workbench.ts";

/** The set's questions with each chat named running the question named, the others idle. */
function questions(running: Partial<Record<Slot, string>>, ids = ["q01", "q02", "q03", "q04", "q05"]): WorkQuestion[] {
  return ids.map((id) => ({
    id,
    chats: Object.fromEntries(SLOTS.map((slot) => [slot, { ...EMPTY_CHAT, pending: running[slot] === id ? "running" : null }])),
  })) as unknown as WorkQuestion[];
}

const BOTH: FollowOn = { a: true, b: true, c: true, d: true };

test("the question running in a chat is the one its session says runs; none runs: null", () => {
  assert.equal(runningIn(questions({ a: "q03" }), "a"), "q03");
  assert.equal(runningIn(questions({ a: "q03" }), "b"), null);
  assert.deepEqual(runningNow(questions({ a: "q03", b: "q01" }), ["a", "b"]), { a: "q03", b: "q01", c: null, d: null });
});

test("a run moving q03 → q04 → q05 with Follow on moves the selection to each in turn; its end leaves the last", () => {
  let current: string | null = "q01";
  const steps: (string | null)[] = [];
  for (const at of ["q03", "q03", "q04", "q05", undefined]) {
    const running = runningNow(questions(at ? { a: at } : {}), ["a"]);
    const next = followTarget(current, ["a"], BOTH, running);
    if (next !== null) current = next;
    steps.push(current);
  }
  assert.deepEqual(steps, ["q03", "q03", "q04", "q05", "q05"]);
});

test("a click on another question while it runs turns Follow off; Follow back on jumps to the one running now", () => {
  const running = runningNow(questions({ a: "q04" }), ["a"]);
  const on = followAfterPick(BOTH, running, "q01");
  assert.deepEqual(on, { a: false, b: true, c: true, d: true }, "B, C, D run nothing: they stay ready for their next run");
  assert.equal(followTarget("q01", ["a"], on, running), null, "off: the PO's question stays");
  const later = runningNow(questions({ a: "q05" }), ["a"]);
  assert.equal(followTarget("q01", ["a"], on, later), null, "the run goes on without moving the selection");
  assert.equal(followTarget("q01", ["a"], { ...on, a: true }, later), "q05", "back on: the one running now");
});

test("a pick of the question running, or with nothing running, keeps Follow on", () => {
  assert.deepEqual(followAfterPick(BOTH, runningNow(questions({ a: "q04" }), ["a"]), "q04"), BOTH);
  assert.deepEqual(followAfterPick(BOTH, runningNow(questions({}), ["a"]), "q02"), BOTH);
});

test("two chats following two runs: the selection follows the first in view (A above B), or the one chat shown", () => {
  const running = runningNow(questions({ a: "q02", b: "q04" }), ["a", "b"]);
  assert.equal(leadChat(["a", "b"], BOTH, running), "a");
  assert.equal(followTarget(null, ["a", "b"], BOTH, running), "q02");
  assert.equal(followTarget(null, ["a", "b"], { ...BOTH, a: false }, running), "q04");
  assert.equal(followTarget(null, ["b"], BOTH, running), "q04", "B shown alone: B's run");
  assert.equal(followTarget("q02", ["a", "b"], BOTH, running), null, "already there: nothing moves");
});

test("four chats (round 9): each follows its own session's run; the selection follows the first in the row that follows", () => {
  const running = runningNow(questions({ b: "q02", c: "q03", d: "q05" }), ["a", "b", "c", "d"]);
  assert.deepEqual(running, { a: null, b: "q02", c: "q03", d: "q05" });
  const open = ["a", "c", "d"] as Slot[]; // B closed: its run is not in view
  assert.equal(leadChat(open, BOTH, running), "c");
  assert.equal(followTarget("q01", open, BOTH, running), "q03");
  assert.equal(followTarget("q01", open, { ...BOTH, c: false }, running), "q05", "C stopped following: D leads");
  // A pick by hand of C's question: D (running another) stops following, C keeps on, A (idle) stays ready.
  assert.deepEqual(followAfterPick(BOTH, runningNow(questions({ c: "q03", d: "q05" }), open), "q03"), { a: true, b: true, c: true, d: false });
});
