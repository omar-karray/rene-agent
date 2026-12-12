// The thread's skill as it changes (lib/skill-switch.ts): the skill routes, the `skill` event and thread entry as the
// API sends them (api/app/assistant/skills/switch.py, the contract fixture's shape), René's switch line in French and
// English, the chip mid-turn, and the window header. Typed fixtures, no network.
import assert from "node:assert/strict";
import { test } from "node:test";
import { SKILL_SWITCH_EN } from "./i18n/skill-switch-en.ts";
import { SKILL_SWITCH_FR } from "./i18n/skill-switch-fr.ts";
import {
  focusAfterSkill,
  headerTitle,
  skillChangeOf,
  skillEntryOf,
  skillRoutes,
  switchLine,
  switchLines,
  type SkillChange,
  type SwitchSkill,
} from "./skill-switch.ts";

const SKILLS: SwitchSkill[] = [
  { name: "analyser", title: "Analyser les retours", command: "/analyser", mode: "Analyse" },
  { name: "organiser", title: "Organiser les demandes", command: "/organiser", mode: "Organisation" },
  { name: "point", title: "Point du jour", command: "/point", mode: "Point du jour" },
];
const [ANALYSER, ORGANISER] = SKILLS;

// As the stream sends them (`SkillChange.event()`, the hub adds seq and run_id).
const START = { type: "skill", seq: 3, run_id: 41, name: "organiser", pinned: false, by: "po", reason: "start", line: null };
const AUTO = { type: "skill", seq: 4, run_id: 42, name: "analyser", pinned: false, by: "rene", reason: "auto", line: "Je passe en mode Analyse." };
const STAY = {
  type: "skill",
  seq: 5,
  run_id: 43,
  name: "organiser",
  pinned: true,
  by: "rene",
  reason: "auto",
  line: "Je reste en Organisation (épinglée).",
};
const END = { type: "skill", seq: 6, run_id: 44, name: null, pinned: false, by: "rene", reason: "end", line: "Je quitte le mode Analyse." };

const change = (raw: unknown): SkillChange => {
  const read = skillChangeOf(raw);
  assert.ok(read, "a change the API sends reads");
  return read;
};

test("the routes: start with its target and pin, pin, leave", () => {
  assert.deepEqual(skillRoutes.start("chat-1", "organiser"), {
    path: "/assistant/threads/chat-1/skill",
    method: "POST",
    body: { name: "organiser" },
  });
  assert.deepEqual(skillRoutes.start("chat-1", "organiser", { target: "REQ-12", pinned: true }), {
    path: "/assistant/threads/chat-1/skill",
    method: "POST",
    body: { name: "organiser", target: "REQ-12", pinned: true },
  });
  assert.deepEqual(skillRoutes.pin("chat 2", true), { path: "/assistant/threads/chat%202/skill", method: "PATCH", body: { pinned: true } });
  assert.deepEqual(skillRoutes.pin("chat-1", false), { path: "/assistant/threads/chat-1/skill", method: "PATCH", body: { pinned: false } });
  assert.deepEqual(skillRoutes.leave("chat-1"), { path: "/assistant/threads/chat-1/skill", method: "DELETE" });
});

test("the event and the entry read as the API sends them; anything else is dropped", () => {
  assert.deepEqual(change(STAY), { name: "organiser", pinned: true, by: "rene", reason: "auto", line: "Je reste en Organisation (épinglée)." });
  assert.deepEqual(change(END).name, null);
  const entry = skillEntryOf({ kind: "skill", turn: 4, at: "2026-12-11T15:00:00Z", ...AUTO });
  assert.equal(entry?.turn, 4);
  assert.equal(entry?.at, "2026-12-11T15:00:00Z");
  assert.equal(skillChangeOf({ ...AUTO, by: "model" }), null);
  assert.equal(skillChangeOf({ ...AUTO, reason: "maybe" }), null);
  assert.equal(skillChangeOf({ ...AUTO, pinned: "yes" }), null);
  assert.equal(skillEntryOf({ kind: "skill", ...AUTO }), null); // no turn
});

test("René's line in French: switch, stay pinned, leave; the PO's own changes say nothing", () => {
  const fr = (raw: unknown, before: string | null = null) => switchLine(change(raw), before, SKILLS, SKILL_SWITCH_FR);
  assert.equal(fr(AUTO), "Je passe en mode Analyse.");
  assert.equal(fr(STAY), "Je reste en Organisation (épinglée).");
  assert.equal(fr(END, "analyser"), "Je quitte le mode Analyse.");
  assert.equal(fr(START), null);
  assert.equal(fr({ ...START, reason: "leave", name: null }), null);
  assert.equal(fr({ ...START, reason: "pin", pinned: true }), null);
  // the French lines are the API's, word for word
  assert.equal(fr(AUTO), AUTO.line);
  assert.equal(fr(STAY), STAY.line);
  assert.equal(fr(END, "analyser"), END.line);
});

test("René's line in English, with the web's names for the modes", () => {
  const en = (raw: unknown, before: string | null = null) => switchLine(change(raw), before, SKILLS, SKILL_SWITCH_EN);
  assert.equal(en(AUTO), "Switching to Analysis mode.");
  assert.equal(en(STAY), "I'm staying in Organising (pinned).");
  assert.equal(en(END, "analyser"), "Leaving Analysis mode.");
  assert.equal(en({ ...AUTO, name: "point" }), "Switching to Daily briefing mode.");
});

test("an end names the skill it left: the thread's last one, else the API's line, else a plain line", () => {
  const lines = switchLines(
    [
      { kind: "user" },
      { kind: "skill", turn: 1, at: null, ...change(AUTO) },
      { kind: "answer" },
      { kind: "skill", turn: 1, at: null, ...change(END) },
    ],
    SKILLS,
    SKILL_SWITCH_EN,
  );
  assert.deepEqual([...lines.values()], ["Switching to Analysis mode.", "Leaving Analysis mode."]);
  // started with the chip (no entry): the API's French line still says which
  assert.equal(switchLine(change({ ...END, line: "Je quitte le mode Organisation." }), null, SKILLS, SKILL_SWITCH_EN), "Leaving Organising mode.");
  assert.equal(switchLine(change({ ...END, line: null }), null, SKILLS, SKILL_SWITCH_FR), "Je quitte la compétence.");
  // a skill the list does not know: the API's own line
  assert.equal(switchLine(change({ ...AUTO, name: "story", line: "Je passe en mode Story." }), null, SKILLS, SKILL_SWITCH_FR), "Je passe en mode Story.");
});

test("an older API without `mode`: the skill's title", () => {
  const old: SwitchSkill[] = SKILLS.map((s) => ({ name: s.name, title: s.title, command: s.command }));
  assert.equal(switchLine(change(AUTO), null, old, SKILL_SWITCH_FR), "Je passe en mode Analyser les retours.");
});

test("the chip follows the stream: a switch, a pinned stay, an end; an unknown skill asks for a read", () => {
  const focus = { primary: null, working_set: [], skill: ORGANISER, pinned: false };
  assert.deepEqual(focusAfterSkill(focus, change(AUTO), SKILLS), { ...focus, skill: ANALYSER, pinned: false });
  assert.deepEqual(focusAfterSkill(focus, change(STAY), SKILLS), { ...focus, skill: ORGANISER, pinned: true });
  assert.deepEqual(focusAfterSkill(focus, change(END), SKILLS), { ...focus, skill: null, pinned: false });
  assert.equal(focusAfterSkill(focus, { name: "story", pinned: false }, SKILLS), null);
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

test("French and English say the same things", () => {
  assert.deepEqual(Object.keys(SKILL_SWITCH_EN).sort(), Object.keys(SKILL_SWITCH_FR).sort());
});

// ── A skill's own lines (rev 2 layer 4b, map §1.5): « Rédiger les stories » on its request, and its three ends ──────
const STORY: SwitchSkill = { name: "story", title: "Rédiger les stories", command: "/story", mode: "Story" };
const ON_REQUEST = { name: "story", pinned: false, by: "rene", reason: "auto", line: "Je passe en mode Story, pour REQ-12.", subject: "REQ-12" };
const ENDED = (ended_on: string, ref: string | null) =>
  ({ name: null, pinned: false, by: "rene", reason: "end", line: "…", ended_on, ref }) as const;

test("a skill's own entry line names its subject, in French and English", () => {
  const change = skillChangeOf(ON_REQUEST)!;
  assert.equal(change.subject, "REQ-12");
  assert.equal(switchLine(change, null, [STORY], SKILL_SWITCH_FR), "Je passe en mode Story, pour REQ-12.");
  assert.equal(switchLine(change, null, [STORY], SKILL_SWITCH_EN), "Switching to Story mode, for REQ-12.");
  // a skill with no own line, or pinned elsewhere: the generic ones
  assert.equal(switchLine({ ...change, name: "analyser" }, null, SKILLS, SKILL_SWITCH_FR), "Je passe en mode Analyse.");
  assert.equal(switchLine({ ...change, pinned: true }, null, [STORY], SKILL_SWITCH_FR), "Je reste en Story (épinglée).");
});

test("the story skill's end lines, by end event, a story's and a bug sheet's, in French and English", () => {
  const cases: [string, string | null, string, string][] = [
    ["story_pushed", "CAD-4", "La story est envoyée (CAD-4) : je quitte le mode Story.", "The story is sent (CAD-4): leaving Story mode."],
    ["story_rejected", null, "La story est rejetée : je quitte le mode Story.", "The story is rejected: leaving Story mode."],
    ["story_deleted", null, "La story est supprimée : je quitte le mode Story.", "The story is deleted: leaving Story mode."],
    // a bug's sheet drafted in /story ends it the same way, with its own words (ADR-123)
    ["bug_pushed", "CAD-9", "La fiche du bug est envoyée (CAD-9) : je quitte le mode Story.", "The bug sheet is sent (CAD-9): leaving Story mode."],
    ["bug_pushed", null, "La fiche du bug est envoyée : je quitte le mode Story.", "The bug sheet is sent: leaving Story mode."],
    ["bug_rejected", "REQ-14", "La fiche du bug est rejetée : je quitte le mode Story.", "The bug sheet is rejected: leaving Story mode."],
    ["bug_deleted", null, "La fiche du bug est supprimée : je quitte le mode Story.", "The bug sheet is deleted: leaving Story mode."],
  ];
  for (const [event, ref, fr, en] of cases) {
    const change = skillChangeOf(ENDED(event, ref))!;
    assert.equal(switchLine(change, "story", [STORY], SKILL_SWITCH_FR), fr);
    assert.equal(switchLine(change, "story", [STORY], SKILL_SWITCH_EN), en);
  }
  // an end event with no own line: the generic one
  assert.equal(switchLine(skillChangeOf(ENDED("guided_done", null))!, "analyser", SKILLS, SKILL_SWITCH_FR), "Je quitte le mode Analyse.");
});
