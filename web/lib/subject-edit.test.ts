// The subject chip's rule (lib/subject-edit.ts): a removal during a turn. No skill holds the subject (ADR-127 (2)).
import assert from "node:assert/strict";
import { test } from "node:test";
import { removalStands, sameRef } from "./subject-edit.ts";

test("a removal asked during a turn is written only if the subject is still the one removed", () => {
  const fb = { type: "feedback" as const, id: 920 };
  assert.equal(removalStands(fb, { type: "feedback", id: "920" }), true);
  assert.equal(removalStands(fb, { type: "request", id: 264 }), false); // the PO's message named another
  assert.equal(removalStands(fb, null), false);
  assert.equal(sameRef(fb, null), false);
});
