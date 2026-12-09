// The bench's session pickers (lib/bench-pickers.ts): sessions newest first, the ticked chips, the chats a session
// used, a side string the typed field accepts. `node --test` strips the types; no network, no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import { answersLine, asPicked, chatsOf, newestFirst, pickedIds, sideOf, toggled, without, type PickableSession } from "./bench-pickers.ts";
import { parseSessionIds } from "./bench-results.ts";
import { parseSide } from "./bench-versus.ts";

const session = (id: number, created_at: string, models: PickableSession["models"] = { a: ["gemma"] }): PickableSession => ({
  id,
  set_id: id < 200 ? "golden-ranking" : "golden-figures",
  name: `session ${id}`,
  created_at,
  answers: 3,
  models,
});

test("newestFirst: the latest session first, one launch's repeats by id, the input untouched", () => {
  const input = [
    session(112, "2026-12-08T09:00:00Z"),
    session(140, "2026-12-09T10:00:00Z"),
    session(141, "2026-12-09T10:00:00Z"),
    session(120, "2026-12-08T18:30:00+01:00"),
  ];
  assert.deepEqual(
    newestFirst(input).map((s) => s.id),
    [141, 140, 120, 112],
  );
  assert.deepEqual(
    input.map((s) => s.id),
    [112, 140, 141, 120],
  );
});

test("toggled: ticks across sets stay in id order; a second tick unticks", () => {
  let picked = toggled([], session(214, "2026-12-09T10:00:00Z"));
  picked = toggled(picked, session(112, "2026-12-08T09:00:00Z"));
  picked = toggled(picked, session(140, "2026-12-09T10:00:00Z"));
  assert.deepEqual(pickedIds(picked), [112, 140, 214]);
  assert.deepEqual(
    picked.map((p) => p.set_id),
    ["golden-ranking", "golden-ranking", "golden-figures"],
  );
  assert.deepEqual(pickedIds(toggled(picked, session(140, "2026-12-09T10:00:00Z"))), [112, 214]);
});

test("toggled keeps only what a chip shows (no models, no dates)", () => {
  assert.deepEqual(toggled([], session(112, "2026-12-08T09:00:00Z")), [{ id: 112, set_id: "golden-ranking", name: "session 112" }]);
});

test("asPicked: what Results reads now, one chip per session, in id order", () => {
  const refs = [
    { session_id: 214, set_id: "golden-figures", name: "B" },
    { session_id: 112, set_id: "golden-ranking", name: "A" },
    { session_id: 214, set_id: "golden-figures", name: "B" },
  ];
  assert.deepEqual(asPicked(refs), [
    { id: 112, set_id: "golden-ranking", name: "A" },
    { id: 214, set_id: "golden-figures", name: "B" },
  ]);
  assert.deepEqual(asPicked([]), []);
});

test("without: one chip removed, the others kept", () => {
  const picked = [112, 113, 114].map((id) => ({ id, set_id: "s", name: `#${id}` }));
  assert.deepEqual(pickedIds(without(picked, 113)), [112, 114]);
  assert.deepEqual(pickedIds(without(picked, 999)), [112, 113, 114]);
});

test("pickedIds reads like the same sessions typed", () => {
  const picked = toggled(toggled(toggled([], session(114, "x")), session(112, "x")), session(113, "x"));
  assert.deepEqual(pickedIds(picked), parseSessionIds("112, 113, 114"));
});

test("chatsOf: only the chats that answered, A then B", () => {
  assert.deepEqual(chatsOf({ models: { b: ["mistral-medium"], a: ["gemma"] } }), ["a", "b"]);
  assert.deepEqual(chatsOf({ models: { b: ["mistral-medium"] } }), ["b"]);
  assert.deepEqual(chatsOf({ models: { a: [], b: ["mistral-medium"] } }), ["b"]);
  assert.deepEqual(chatsOf({ models: {} }), []);
});

test("sideOf: a whole session or one deck, exactly what the typed field accepts", () => {
  assert.equal(sideOf(138, null), "138");
  assert.equal(sideOf(138, "a"), "138:a");
  assert.equal(sideOf(138, "b"), "138:b");
  for (const side of [sideOf(138, null), sideOf(138, "a"), sideOf(7, "b")]) assert.equal(parseSide(side), side);
});

test("answersLine", () => {
  assert.equal(answersLine(0), "no answer yet");
  assert.equal(answersLine(1), "1 answer");
  assert.equal(answersLine(12), "12 answers");
});
