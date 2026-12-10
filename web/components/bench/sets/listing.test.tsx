import assert from "node:assert/strict";
import { test } from "node:test";
import { SETS, summary } from "./fixtures";
import { hiddenVersions, listedSets, questionsEditable, setMarks, titleEditable } from "./listing";

test("a lead source's older versions are hidden until asked for", () => {
  assert.equal(listedSets(SETS, false).length, 4);
  assert.equal(listedSets(SETS, true).length, 5);
  assert.equal(hiddenVersions(SETS), 1);
});

test("a set's marks say where it came from", () => {
  assert.deepEqual(setMarks(SETS[1]), ["source"]);
  assert.deepEqual(setMarks(summary({ read_only: true })), ["golden"]);
  assert.deepEqual(setMarks(SETS[3]), ["conversation"]);
  assert.deepEqual(setMarks(SETS[4]), ["copy", "writes"]);
  assert.deepEqual(setMarks(summary({ imported: true, superseded: true })), ["imported", "superseded"]);
});

test("the lead's sets are read-only; a conversation's set takes a title, not question edits", () => {
  assert.equal(titleEditable(SETS[1]), false);
  assert.equal(questionsEditable(SETS[1]), false);
  assert.equal(titleEditable(SETS[3]), true);
  assert.equal(questionsEditable(SETS[3]), false);
  assert.equal(questionsEditable(SETS[4]), true);
});
