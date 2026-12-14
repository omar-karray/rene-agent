// The thread's skill as it changes (lib/skill-switch.ts): the skill routes, the `skill` event and thread entry as the
// API sends them (api/app/assistant/skills/switch.py, the contract fixture's shape), the chip mid-turn, and the window
// header. No line and no pin (ADR-127 (1) and (2), René logic 2). Typed fixtures, no network.
import assert from "node:assert/strict";
import { test } from "node:test";
import { focusAfterSkill, headerTitle, skillChangeOf, skillEntryOf, skillRoutes, type SkillChange, type SwitchSkill } from "./skill-switch.ts";

const SKILLS: SwitchSkill[] = [
  { name: "analyser", title: "Analyser les retours", command: "/analyser" },
  { name: "organiser", title: "Organiser les demandes", command: "/organiser" },
  { name: "point", title: "Point du jour", command: "/point" },
];
const [ANALYSER, ORGANISER] = SKILLS;

// As the stream sends them (`SkillChange.event()`, the hub adds seq and run_id).
const START = { type: "skill", seq: 3, run_id: 41, name: "organiser", by: "po", reason: "start", left: null };
const AUTO = { type: "skill", seq: 4, run_id: 42, name: "analyser", by: "rene", reason: "auto", left: "organiser" };
const END = { type: "skill", seq: 6, run_id: 44, name: null, by: "rene", reason: "end", left: "story", ended_on: "story_pushed" };

const change = (raw: unknown): SkillChange => {
  const read = skillChangeOf(raw);
  assert.ok(read, "a change the API sends reads");
  return read;
};

test("the routes: start with its target, leave; no pin route", () => {
  assert.deepEqual(skillRoutes.start("chat-1", "organiser"), {
    path: "/assistant/threads/chat-1/skill",
    method: "POST",
    body: { name: "organiser" },
  });
  assert.deepEqual(skillRoutes.start("chat 2", "organiser", { target: "REQ-12" }), {
    path: "/assistant/threads/chat%202/skill",
    method: "POST",
    body: { name: "organiser", target: "REQ-12" },
  });
  assert.deepEqual(skillRoutes.leave("chat-1"), { path: "/assistant/threads/chat-1/skill", method: "DELETE" });
  assert.deepEqual(Object.keys(skillRoutes).sort(), ["leave", "start"]);
});

test("the event and the entry read as the API sends them, with no line; anything else is dropped", () => {
  assert.deepEqual(change(START), { name: "organiser", by: "po", reason: "start", left: null });
  assert.deepEqual(change(END), { name: null, by: "rene", reason: "end", left: "story", ended_on: "story_pushed" });
  const entry = skillEntryOf({ kind: "skill", turn: 4, at: "2026-12-11T15:00:00Z", ...AUTO });
  assert.equal(entry?.turn, 4);
  assert.equal(entry?.at, "2026-12-11T15:00:00Z");
  assert.ok(entry && !("line" in entry) && !("pinned" in entry));
  assert.equal(skillChangeOf({ ...AUTO, by: "model" }), null);
  assert.equal(skillChangeOf({ ...AUTO, reason: "maybe" }), null);
  assert.equal(skillEntryOf({ kind: "skill", ...AUTO }), null); // no turn
});

test("a thread written before keeps its entries: `pinned` and `line` are read past, a pin is no reason now", () => {
  const old = { kind: "skill", turn: 2, at: null, name: "analyser", pinned: true, by: "rene", reason: "auto", line: "Je passe en mode Analyse." };
  assert.deepEqual(skillEntryOf(old), { kind: "skill", turn: 2, at: null, name: "analyser", by: "rene", reason: "auto", left: null });
  assert.equal(skillEntryOf({ ...old, reason: "pin", by: "po" })?.reason, "start");
});

test("the chip follows the stream: a switch, an end; an unknown skill asks for a read", () => {
  const focus = { primary: null, working_set: [], skill: ORGANISER };
  assert.deepEqual(focusAfterSkill(focus, change(AUTO), SKILLS), { ...focus, skill: ANALYSER });
  assert.deepEqual(focusAfterSkill(focus, change(END), SKILLS), { ...focus, skill: null });
  assert.equal(focusAfterSkill(focus, { name: "story" }, SKILLS), null);
});

test("the header follows the active skill when the conversation is named by a command", () => {
  assert.equal(headerTitle("/analyser", SKILLS, ANALYSER), "/analyser");
  assert.equal(headerTitle("/analyser", SKILLS, ORGANISER), "/organiser");
  assert.equal(headerTitle("/organiser REQ-212", SKILLS, ANALYSER), "/analyser REQ-212");
  assert.equal(headerTitle("/organiser REQ-212", SKILLS, null), "REQ-212");
  assert.equal(headerTitle("/point", SKILLS, null), null);
  // the PO's words are kept; a slash that is no skill's command too
  assert.equal(headerTitle("REQ-240 entre-t-elle dans le sprint ?", SKILLS, ANALYSER), "REQ-240 entre-t-elle dans le sprint ?");
  assert.equal(headerTitle("/export du board", SKILLS, ANALYSER), "/export du board");
  assert.equal(headerTitle(null, SKILLS, ANALYSER), null);
});
