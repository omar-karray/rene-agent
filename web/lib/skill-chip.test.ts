// The skill chip's rules (lib/skill-chip.ts, rev 2 layer 5, plan L6.1): each state of the chip and its menu, in French
// and English (lib/i18n/skill-chip-fr.ts, skill-chip-en.ts). `node --test` strips the types; no network, no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import { SKILL_CHIP_EN } from "./i18n/skill-chip-en.ts";
import { SKILL_CHIP_FR } from "./i18n/skill-chip-fr.ts";
import { chipState, choiceOf, skillChip, skillErrorKind, type ChipSkill, type SkillChipInput } from "./skill-chip.ts";

const ANALYSER: ChipSkill = {
  name: "analyser",
  title: "Analyser les retours",
  description: "Le code lit un à un les retours pas encore lus.",
  command: "/analyser",
};
const POINT: ChipSkill = { name: "point", title: "Point du jour", description: "Ce qui a changé.", command: "/point" };
const SKILLS = [ANALYSER, POINT];

const idle: SkillChipInput = { skill: null, pinned: false, running: false, pending: null, skills: SKILLS, error: null };

test("no skill: the chip offers one, quietly, and its menu lists every skill, none current", () => {
  const v = skillChip(idle, SKILL_CHIP_FR);
  assert.equal(v.state, "none");
  assert.equal(v.label, "Compétence");
  assert.equal(v.ariaLabel, "Choisir une compétence pour René");
  assert.deepEqual(
    v.options.map((o) => [o.name, o.current]),
    [
      ["analyser", false],
      ["point", false],
    ],
  );
  assert.equal(v.locked, null);
  assert.equal(v.canPin, false);
  assert.equal(v.canLeave, false);
  assert.equal(v.hint, SKILL_CHIP_FR.noneHint);
  assert.equal(v.errorLine, null);
});

test("a skill: its title on the chip, current in the menu, pin and leave open", () => {
  const v = skillChip({ ...idle, skill: ANALYSER }, SKILL_CHIP_FR);
  assert.equal(v.state, "active");
  assert.equal(v.label, "Analyser les retours");
  assert.equal(v.ariaLabel, "Compétence : Analyser les retours. Changer, épingler ou quitter");
  assert.deepEqual(
    v.options.filter((o) => o.current).map((o) => o.name),
    ["analyser"],
  );
  assert.equal(v.pinned, false);
  assert.ok(v.canPin && v.canLeave);
  assert.equal(v.hint, SKILL_CHIP_FR.activeHint);
});

test("pinned: the chip says so; a pin without a skill means nothing", () => {
  const v = skillChip({ ...idle, skill: ANALYSER, pinned: true }, SKILL_CHIP_FR);
  assert.equal(v.state, "pinned");
  assert.equal(v.pinned, true);
  assert.equal(v.ariaLabel, "Compétence : Analyser les retours (épinglée). Changer, épingler ou quitter");
  const none = skillChip({ ...idle, pinned: true }, SKILL_CHIP_FR);
  assert.equal(none.state, "none");
  assert.equal(none.pinned, false);
});

test("while a turn runs the chip still opens, but its choices wait, with the reason", () => {
  const v = skillChip({ ...idle, skill: ANALYSER, running: true }, SKILL_CHIP_FR);
  assert.equal(v.locked, SKILL_CHIP_FR.busy);
  assert.equal(v.canPin, false);
  assert.equal(v.canLeave, false);
  const pending = skillChip({ ...idle, skill: ANALYSER, pending: "leave" }, SKILL_CHIP_FR);
  assert.equal(pending.locked, SKILL_CHIP_FR.pending);
});

test("the list's own states stand in for it: loading, refused, empty", () => {
  assert.equal(skillChip({ ...idle, skills: "loading" }, SKILL_CHIP_FR).listLine, SKILL_CHIP_FR.loading);
  assert.equal(skillChip({ ...idle, skills: "failed" }, SKILL_CHIP_FR).listLine, SKILL_CHIP_FR.listFailed);
  assert.equal(skillChip({ ...idle, skills: [] }, SKILL_CHIP_FR).listLine, SKILL_CHIP_FR.empty);
  assert.equal(skillChip(idle, SKILL_CHIP_FR).listLine, null);
  assert.deepEqual(skillChip({ ...idle, skills: "failed" }, SKILL_CHIP_FR).options, []);
});

test("a refused change ends on a calm line, by kind", () => {
  assert.equal(skillErrorKind(409), "busy");
  assert.equal(skillErrorKind(404), "gone");
  assert.equal(skillErrorKind(500), "failed");
  assert.equal(skillErrorKind(null), "failed");
  for (const kind of ["busy", "gone", "failed"] as const) {
    assert.equal(skillChip({ ...idle, error: kind }, SKILL_CHIP_FR).errorLine, SKILL_CHIP_FR.errors[kind]);
  }
  assert.match(SKILL_CHIP_FR.errors.busy, /^La compétence n'a pas changé : une réponse était en cours/);
});

test("picking the skill already running asks for nothing; another starts it", () => {
  assert.equal(choiceOf(ANALYSER, "analyser"), null);
  assert.deepEqual(choiceOf(ANALYSER, "point"), { start: "point" });
  assert.deepEqual(choiceOf(null, "analyser"), { start: "analyser" });
});

test("chipState reads the skill first, then the pin", () => {
  assert.equal(chipState(null, true), "none");
  assert.equal(chipState(POINT, false), "active");
  assert.equal(chipState(POINT, true), "pinned");
});

test("English twin: every state has its words", () => {
  assert.equal(skillChip(idle, SKILL_CHIP_EN).label, "Skill");
  assert.equal(
    skillChip({ ...idle, skill: POINT, pinned: true }, SKILL_CHIP_EN).ariaLabel,
    "Skill: Point du jour (pinned). Change, pin or leave",
  );
  assert.equal(skillChip({ ...idle, running: true }, SKILL_CHIP_EN).locked, SKILL_CHIP_EN.busy);
  assert.deepEqual(Object.keys(SKILL_CHIP_EN.errors).sort(), Object.keys(SKILL_CHIP_FR.errors).sort());
  assert.deepEqual(Object.keys(SKILL_CHIP_EN).sort(), Object.keys(SKILL_CHIP_FR).sort());
});
