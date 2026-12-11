// The pin's stub (lib/skill-pin.ts): it answers as the route will, holds while the same skill runs, and yields to the
// API's own field once it is sent. `node --test` strips the types; no network.
import assert from "node:assert/strict";
import { test } from "node:test";
import type { ThreadFocus } from "./assistant";
import { pinSkill, withPin } from "./skill-pin.ts";

const skill = (name: string) => ({ name, title: name, description: "", command: `/${name}`, version: 1 });
const focus = (name: string | null): ThreadFocus => ({ primary: null, working_set: [], skill: name ? skill(name) : null });

test("a pin holds for its skill and its thread only", async () => {
  const pinned = await pinSkill("chat-a", true, focus("analyser"));
  assert.equal(pinned.pinned, true);
  assert.equal(withPin("chat-a", focus("analyser")).pinned, true);
  assert.equal(withPin("chat-b", focus("analyser")).pinned, false);
  assert.equal(withPin("chat-a", focus("point")).pinned, false); // another skill starts unpinned
  assert.equal(withPin("chat-a", focus(null)).pinned, false);
});

test("unpinning clears it; pinning with no skill is refused, as the route's 404", async () => {
  await pinSkill("chat-c", true, focus("point"));
  const off = await pinSkill("chat-c", false, focus("point"));
  assert.equal(off.pinned, false);
  assert.equal(withPin("chat-c", focus("point")).pinned, false);
  await assert.rejects(pinSkill("chat-c", true, focus(null)));
});

test("the API's own pinned field wins over the stub", async () => {
  await pinSkill("chat-d", true, focus("analyser"));
  assert.equal(withPin("chat-d", { ...focus("analyser"), pinned: false }).pinned, false);
});
