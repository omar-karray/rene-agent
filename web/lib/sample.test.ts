// « Recevoir un retour client »'s pure rules (lib/sample.ts): where each step shows, when the page polls, what the
// header's button does. `node --test` strips the types; no network, no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import type { GuidedView } from "./guided.ts";
import {
  canSend,
  analyseCommand,
  handOff,
  headerAction,
  inModal,
  inPane,
  MAX_TEXT,
  othersBusy,
  pollInterval,
  stages,
  type SampleView,
} from "./sample.ts";

function view(over: Partial<SampleView>): SampleView {
  return {
    step: "idle",
    yours: true,
    item: null,
    feedback_id: null,
    feedback_key: null,
    error: null,
    detail: null,
    expires_at: null,
    ...over,
  };
}

test("the page polls while the server works, and only then", () => {
  assert.equal(pollInterval(undefined), false);
  for (const step of ["generating", "delivering", "ingesting"] as const) assert.equal(pollInterval(view({ step })), 1000);
  for (const step of ["idle", "review", "done", "error"] as const) assert.equal(pollInterval(view({ step })), false);
});

test("the modal holds the writing and the review, the pane the delivery and the read", () => {
  assert.equal(inModal(view({ step: "generating" })), true);
  assert.equal(inModal(view({ step: "review" })), true);
  assert.equal(inModal(view({ step: "error", error: "dropped" })), true);
  assert.equal(inModal(view({ step: "error", error: "delivery" })), false);
  assert.equal(inPane(view({ step: "error", error: "delivery" })), true);
  assert.equal(inPane(view({ step: "ingesting" })), true);
  assert.equal(inPane(view({ step: "done" })), false);
  // someone else's flow: neither, and the button waits for it
  assert.equal(inModal(view({ step: "review", yours: false })), false);
  assert.equal(inPane(view({ step: "delivering", yours: false })), false);
  assert.equal(othersBusy(view({ step: "review", yours: false })), true);
  assert.equal(othersBusy(view({ step: "done", yours: false })), false);
  assert.equal(othersBusy(view({ step: "generating" })), false);
});

test("the text is sent when it is not blank and within the bound", () => {
  assert.equal(canSend("Bonjour"), true);
  assert.equal(canSend("   \n"), false);
  assert.equal(canSend("x".repeat(MAX_TEXT)), true);
  assert.equal(canSend("x".repeat(MAX_TEXT + 1)), false);
});

test("the pane's three lines follow the step, a failure on its own line", () => {
  const states = (v: SampleView) => stages(v).map((s) => s.state);
  assert.deepEqual(states(view({ step: "delivering" })), ["done", "current", "waiting"]);
  assert.deepEqual(states(view({ step: "ingesting" })), ["done", "done", "current"]);
  assert.deepEqual(states(view({ step: "done" })), ["done", "done", "done"]);
  assert.deepEqual(states(view({ step: "error", error: "delivery" })), ["done", "failed", "waiting"]);
  assert.deepEqual(states(view({ step: "error", error: "ingest" })), ["done", "done", "failed"]);
  assert.deepEqual(
    stages(view({ step: "ingesting" })).map((s) => s.id),
    ["prepare", "deliver", "read"],
  );
});

test("a guided session that waits is resumed; otherwise the button receives a new feedback", () => {
  const guided = (status: GuidedView["status"]) => ({ status }) as GuidedView;
  assert.equal(headerAction(undefined), "receive");
  assert.equal(headerAction(guided("idle")), "receive");
  assert.equal(headerAction(guided("done")), "receive");
  assert.equal(headerAction(guided("waiting")), "resume");
  assert.equal(headerAction(guided("paused")), "resume");
});

test("René's chat is sent the analysis command, on the new feedback when there is one", () => {
  assert.equal(analyseCommand("FB-501"), "/analyser FB-501");
  assert.equal(analyseCommand(), "/analyser");
});

test("the guided analysis starts on the new feedback only when this tab followed the flow to its end", () => {
  const done = view({ step: "done", feedback_id: 501, feedback_key: "FB-501" });
  assert.equal(handOff(done, true), "FB-501");
  assert.equal(handOff(done, false), null); // a reload after the end: nothing starts by itself
  assert.equal(handOff({ ...done, yours: false }, true), null);
  assert.equal(handOff(view({ step: "ingesting" }), true), null);
});
