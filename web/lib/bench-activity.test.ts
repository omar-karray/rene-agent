// What the bench runs now (lib/bench-activity.ts, TC.34 part 4): the dots' state and words, a set's sessions added up,
// the session to follow and when the list is read again. `node --test` strips the types; no network, no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  activeSessions,
  activityText,
  dotState,
  listIsStale,
  ofSession,
  ofSet,
  onlySlot,
  sessionToFollow,
  type SessionActivity,
} from "./bench-activity.ts";

const SET = "qs-20261209-100000-AB12";
const OTHER = "qs-20261209-110000-CD34";

function session(id: number, setId: string, a: [number, number] = [0, 0], b: [number, number] = [0, 0]): SessionActivity {
  return { session_id: id, set_id: setId, slots: { a: { queued: a[0], running: a[1] }, b: { queued: b[0], running: b[1] } } };
}

test("an idle bench shows no dot and says nothing", () => {
  const none = ofSet([], SET);
  assert.equal(dotState(none), null);
  assert.equal(activityText(none), null);
});

test("running wins over queued, and the words say both, per chat", () => {
  const chats = ofSession([session(4, SET, [0, 2], [5, 1])], 4);
  assert.equal(dotState(chats), "running");
  assert.equal(activityText(chats), "Running: 2 in A, 1 in B · Queued: 5 in B");
  const waiting = ofSession([session(4, SET, [3, 0])], 4);
  assert.equal(dotState(waiting), "queued");
  assert.equal(activityText(waiting), "Queued: 3 in A");
});

test("a set adds up its sessions, never another set's", () => {
  const all = [session(1, SET, [0, 1]), session(2, SET, [2, 0], [0, 1]), session(3, OTHER, [9, 0])];
  assert.equal(activityText(ofSet(all, SET)), "Running: 1 in A, 1 in B · Queued: 2 in A");
  assert.deepEqual(activeSessions(all, SET), [1, 2]);
  assert.equal(activityText(ofSession(all, 7)), null);
});

test("a deck reads its own chat only", () => {
  const chats = ofSession([session(4, SET, [1, 0], [0, 1])], 4);
  assert.equal(activityText(onlySlot(chats, "a")), "Queued: 1 in A");
  assert.equal(dotState(onlySlot(chats, "b")), "running");
});

test("the workbench follows the newest session that started, never on opening nor the one in view", () => {
  assert.equal(sessionToFollow(null, [5], 3), null); // first reading: a baseline
  assert.equal(sessionToFollow([], [5, 6], 3), 6);
  assert.equal(sessionToFollow([5], [5], 3), null); // nothing new
  assert.equal(sessionToFollow([], [3], 3), null); // the PO's own launch, in view
});

test("the list is read again for a session it does not hold, or one that stopped running", () => {
  assert.equal(listIsStale(null, [7], [5, 6]), true);
  assert.equal(listIsStale([6], [6], [5, 6]), false);
  assert.equal(listIsStale([6], [], [5, 6]), true);
});
