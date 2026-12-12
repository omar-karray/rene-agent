// The subject chip's rules (lib/subject-edit.ts): a skill that holds its subject, a removal during a turn.
import assert from "node:assert/strict";
import { test } from "node:test";
import type { SkillView, ThreadFocus } from "./assistant.ts";
import { holder, removalStands, sameRef } from "./subject-edit.ts";

const SKILL: SkillView = { name: "story", title: "Rédiger les stories", description: "…", command: "/story", version: 3 };
const focus = (skill: SkillView | null): ThreadFocus => ({ primary: null, working_set: [], skill });

test("only a skill that holds its subject holds it", () => {
  assert.equal(holder(focus({ ...SKILL, holds_subject: true }))?.name, "story");
  assert.equal(holder(focus({ ...SKILL, name: "organiser", holds_subject: false })), null);
  assert.equal(holder(focus(SKILL)), null); // an older API: nothing held
  assert.equal(holder(focus(null)), null);
  assert.equal(holder(undefined), null);
});

test("a removal asked during a turn is written only if the subject is still the one removed", () => {
  const fb = { type: "feedback" as const, id: 920 };
  assert.equal(removalStands(fb, { type: "feedback", id: "920" }), true);
  assert.equal(removalStands(fb, { type: "request", id: 264 }), false); // the PO's message named another
  assert.equal(removalStands(fb, null), false);
  assert.equal(sameRef(fb, null), false);
});
