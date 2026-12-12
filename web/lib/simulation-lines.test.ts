// A simulation's horizon in René's chat (conversation map §2.2 B, rev 2 layer 4b): said only when it is not the
// strategy's own.
import assert from "node:assert/strict";
import { test } from "node:test";
import { trialHorizon } from "./simulation-lines.ts";

test("a trial horizon is said with its points; the strategy's own, or an unreadable one, is not", () => {
  assert.deepEqual(trialHorizon({ sprints: 2, default_sprints: 3, total_points: 80 }), { sprints: 2, points: 80 });
  assert.equal(trialHorizon({ sprints: 3, default_sprints: 3, total_points: 120 }), null);
  assert.equal(trialHorizon({ sprints: "2" }), null);
});
