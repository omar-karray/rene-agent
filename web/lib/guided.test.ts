// The guided analysis's pure rules (lib/guided.ts): what the panel lists and when it moves on by itself. `node --test`
// strips the types; no network, no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  canStart,
  isCurrent,
  progressShare,
  resumesItself,
  stepButtons,
  tallyItems,
  type GuidedStep,
  type GuidedView,
} from "./guided.ts";

function view(over: Partial<GuidedView>): GuidedView {
  return {
    status: "waiting",
    unread: 4,
    partial: 0,
    progress: { total: 4, taken: 1, left: 3 },
    feedback_id: 1,
    proposal_id: 10,
    step: 1,
    steps: 1,
    notes: [],
    reread_failed: false,
    seen: [],
    tally: {},
    claimed: [],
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

/** A chat entry (TC.37) showing the session as `view(over)` is. */
function step(over: Partial<GuidedView>): GuidedStep {
  return { move: "open", refused: null, detail: null, view: view(over) };
}

test("a chat entry offers its card, « Passer » and « Arrêter » while the session waits on its proposal", () => {
  assert.deepEqual(stepButtons(step({}), view({})), { decide: true, aside: ["skip", "stop"] });
});

test("a paused entry offers « Reprendre » only while the session is still paused there", () => {
  const paused = { status: "paused" as const, pause: { reason: "po" as const, detail: null } };
  assert.deepEqual(stepButtons(step(paused), view(paused)), { decide: false, aside: ["resume"] });
  assert.deepEqual(stepButtons(step(paused), view({})), { decide: false, aside: [] });
});

test("a step that crashed offers « Reprendre », and a step under way offers nothing", () => {
  const crashed = { status: "crashed" as const };
  assert.deepEqual(stepButtons(step(crashed), view(crashed)), { decide: false, aside: ["resume"] });
  const running = { status: "running" as const };
  assert.deepEqual(stepButtons(step(running), view(running)), { decide: false, aside: [] });
});

test("an entry the session moved past offers nothing: another proposal, another feedback, the panel's step", () => {
  const none = { decide: false, aside: [] };
  assert.deepEqual(stepButtons(step({}), view({ proposal_id: 11 })), none);
  assert.deepEqual(stepButtons(step({}), view({ progress: { total: 4, taken: 2, left: 2 } })), none);
  assert.deepEqual(stepButtons(step({}), view({ feedback_id: 2 })), none);
  assert.deepEqual(stepButtons(step({}), undefined), none);
});

test("a finished entry, or a refusal with no session, offers nothing", () => {
  const done = { status: "done" as const, proposal_id: null, step: 0 };
  assert.deepEqual(stepButtons(step(done), view(done)), { decide: false, aside: [] });
  assert.equal(isCurrent({ move: "open", refused: "unavailable", detail: null, view: null }, view({})), false);
});
