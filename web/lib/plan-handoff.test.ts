// René's simulation handed to the Priorisation screen (lib/plan-handoff.ts): loaded at once when the screen is on,
// kept for it when it is not, never delivered twice.
import assert from "node:assert/strict";
import { test } from "node:test";
import { handOffSimulation, receiveSimulations } from "./plan-handoff.ts";
import type { WhatIfAsked } from "./plan.ts";

const ASKED: WhatIfAsked = { lens: null, horizon_sprints: 2, changes: [{ request_id: 7, moscow: "must" }] };

test("a simulation handed while the screen is away waits for it, once", () => {
  handOffSimulation(ASKED);
  const seen: WhatIfAsked[] = [];
  const stop = receiveSimulations((r) => seen.push(r));
  assert.deepEqual(seen, [ASKED]);
  stop();
  const again: WhatIfAsked[] = [];
  receiveSimulations((r) => again.push(r))();
  assert.deepEqual(again, []);
});

test("a simulation handed while the screen is on loads at once; the last one wins while away", () => {
  const seen: WhatIfAsked[] = [];
  const stop = receiveSimulations((r) => seen.push(r));
  handOffSimulation(ASKED);
  assert.deepEqual(seen, [ASKED]);
  stop();
  const later = { ...ASKED, horizon_sprints: 3 };
  handOffSimulation(ASKED);
  handOffSimulation(later);
  const next: WhatIfAsked[] = [];
  receiveSimulations((r) => next.push(r))();
  assert.deepEqual(next, [later]);
});

test("an old screen's stop never unregisters the screen that replaced it", () => {
  const first: WhatIfAsked[] = [];
  const second: WhatIfAsked[] = [];
  const stopFirst = receiveSimulations((r) => first.push(r));
  const stopSecond = receiveSimulations((r) => second.push(r));
  stopFirst();
  handOffSimulation(ASKED);
  assert.deepEqual([first, second], [[], [ASKED]]);
  stopSecond();
});
