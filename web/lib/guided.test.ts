// The guided analysis's pure rules (lib/guided.ts): what the panel lists and when it moves on by itself. `node --test`
// strips the types; no network, no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import { canStart, progressShare, resumesItself, tallyItems, type GuidedView } from "./guided.ts";

function view(over: Partial<GuidedView>): GuidedView {
  return {
    status: "waiting",
    unread: 4,
    progress: { total: 4, taken: 1, left: 3 },
    feedback_id: 1,
    proposal_id: 10,
    step: 1,
    steps: 1,
    notes: [],
    seen: [],
    tally: {},
    pause: null,
    run_id: 7,
    ...over,
  };
}

test("the tally lists only what happened, in a fixed order", () => {
  assert.deepEqual(tallyItems({ stale: 1, applied: 2, rejected: 0, skipped: 3 }), [
    { outcome: "applied", n: 2 },
    { outcome: "skipped", n: 3 },
    { outcome: "stale", n: 1 },
  ]);
  assert.deepEqual(tallyItems({}), []);
});

test("only a quiet pause resumes by itself, and never once the PO asked to stop", () => {
  const quiet = view({ status: "paused", pause: { reason: "quiet", detail: null } });
  assert.equal(resumesItself(quiet, false), true);
  assert.equal(resumesItself(quiet, true), false);
  assert.equal(resumesItself(view({ status: "paused", pause: { reason: "po", detail: null } }), false), false);
  assert.equal(resumesItself(view({ status: "paused", pause: { reason: "provider", detail: "down" } }), false), false);
  assert.equal(resumesItself(view({}), false), false);
  assert.equal(resumesItself(undefined, false), false);
});

test("a session starts when none waits and something is unread", () => {
  assert.equal(canStart(view({ status: "idle" })), true);
  assert.equal(canStart(view({ status: "done" })), true);
  assert.equal(canStart(view({ status: "done", unread: 0 })), false);
  assert.equal(canStart(view({ status: "waiting" })), false);
  assert.equal(canStart(view({ status: "paused" })), false);
});

test("progress is the share of the queue taken", () => {
  assert.equal(progressShare({ total: 4, taken: 1, left: 3 }), 0.25);
  assert.equal(progressShare({ total: 0, taken: 0, left: 0 }), 0);
  assert.equal(progressShare(null), 0);
});
