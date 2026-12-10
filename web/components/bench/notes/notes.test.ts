// A question's notes as one value (notes.ts), saved by the bench's machinery (grading/autosave.ts): pure, `node --test`.
import assert from "node:assert/strict";
import { test } from "node:test";
import { initial, step } from "../grading/autosave";
import { edited, notesBody, notesFromServer, notesOf, sameNotes } from "./notes";

const SET_TEXT = "Combien de retours au thème 72 ?";

test("one save sends the three notes; blanks are none and the set's own text reads unedited", () => {
  const value = { text: SET_TEXT, expected: " 14 retours ", observation: "" };
  assert.deepEqual(notesBody(value, SET_TEXT), { text: null, expected: "14 retours", observation: null });
  assert.deepEqual(notesBody({ ...value, text: "Et le 73 ?" }, SET_TEXT).text, "Et le 73 ?");
  assert.equal(edited({ ...value, text: `${SET_TEXT}  ` }, SET_TEXT), false);
});

test("the server's notes read back, a missing text being the set's", () => {
  assert.deepEqual(notesFromServer({ text: null, expected: "14", observation: null }, SET_TEXT), {
    text: SET_TEXT,
    expected: "14",
    observation: "",
  });
  assert.deepEqual(notesOf({ text: "Et le 73 ?", po_expected: null, observation: "ok" }), {
    text: "Et le 73 ?",
    expected: "",
    observation: "ok",
  });
});

test("typing the expected answer while the observation saves never loses either", () => {
  const start = notesOf({ text: SET_TEXT, po_expected: null, observation: null });
  let s = step(initial(start), { type: "put", value: { ...start, observation: "vu" } }, sameNotes).state;
  const typed = step(s, { type: "edit", value: { ...s.draft, expected: "14" } }, sameNotes).state;
  s = step(typed, { type: "commit" }, sameNotes).state;
  const landed = step(s, { type: "succeeded", value: { ...start, observation: "vu" } }, sameNotes);
  assert.deepEqual(landed.send, { text: SET_TEXT, expected: "14", observation: "vu" });
});
