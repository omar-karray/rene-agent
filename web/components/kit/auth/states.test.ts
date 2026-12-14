/** The sign-in's states (the auth kit): views from the address, the form's moves, the return path kept safe. */
import assert from "node:assert/strict";
import { test } from "node:test";
import { answered, formStateOf, lineOf, parseView, safeReturnPath, submitted, SIGN_IN_VIEWS } from "./states";

test("a view from the address: the known ones, anything else is the plain form", () => {
  for (const view of SIGN_IN_VIEWS) assert.equal(parseView(view), view);
  for (const other of [undefined, null, "", "ERROR", "admin", ["error"], 3]) assert.equal(parseView(other), "ready");
});

test("each view opens its form: a notice for how one arrived, a line for the last try, the button waiting", () => {
  assert.deepEqual(formStateOf("ready"), { arrival: null, outcome: null, loading: false });
  assert.deepEqual(formStateOf("expired"), { arrival: "expired", outcome: null, loading: false });
  assert.deepEqual(formStateOf("signed-out"), { arrival: "signed-out", outcome: null, loading: false });
  assert.deepEqual(formStateOf("error"), { arrival: null, outcome: "error", loading: false });
  assert.deepEqual(formStateOf("locked"), { arrival: null, outcome: "locked", loading: false });
  assert.deepEqual(formStateOf("loading"), { arrival: null, outcome: null, loading: true });
});

test("a try clears the last line and waits; its answer sets the line and keeps the arrival notice", () => {
  const expired = formStateOf("expired");
  const sent = submitted({ ...expired, outcome: "error" });
  assert.deepEqual(sent, { arrival: "expired", outcome: null, loading: true });
  assert.deepEqual(answered(sent, { ok: false, reason: "invalid" }), { arrival: "expired", outcome: "error", loading: false });
  assert.deepEqual(answered(sent, { ok: false, reason: "locked" }), { arrival: "expired", outcome: "locked", loading: false });
  assert.deepEqual(answered(sent, { ok: true }), { arrival: "expired", outcome: null, loading: true }, "accepted: it waits while the host leaves");
});

test("the return path: a path of this site only", () => {
  assert.equal(safeReturnPath("/priorisation"), "/priorisation");
  assert.equal(safeReturnPath("/stories?story=3#top"), "/stories?story=3#top");
  for (const bad of ["https://elsewhere.example/", "//elsewhere.example", "/\\elsewhere.example", "javascript:alert(1)", "stories", "", null, 42, "/a\nb", `/${"x".repeat(600)}`]) {
    assert.equal(safeReturnPath(bad), null, String(bad));
  }
});

test("the line above the button: the last try's outcome first, else the way back once « forgot » was asked", () => {
  assert.equal(lineOf(null, false), null);
  assert.equal(lineOf(null, true), "forgot");
  assert.equal(lineOf("error", true), "error");
  assert.equal(lineOf("locked", false), "locked");
});
