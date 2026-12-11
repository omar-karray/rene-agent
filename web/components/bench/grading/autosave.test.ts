// The bench's save machinery (autosave.ts) on the grade-and-comment value (grading.ts): pure, `node --test`.
import assert from "node:assert/strict";
import { test } from "node:test";
import { dirty, initial, step, type AutosaveEvent, type AutosaveState } from "./autosave";
import { gradeOfKey, gradingBody, gradingOf, sameGrading, withGrade, type GradeValue } from "./grading";

type S = AutosaveState<GradeValue>;
const run = (state: S, ...events: AutosaveEvent<GradeValue>[]) => {
  const sent: { value: GradeValue; keepalive: boolean }[] = [];
  for (const e of events) {
    const next = step(state, e, sameGrading);
    state = next.state;
    if (next.send) sent.push({ value: next.send, keepalive: next.keepalive });
  }
  return { state, sent };
};
const v = (grade: number | null, comment = ""): GradeValue => ({ grade, comment });

test("a grade click is sent at once, with the comment beside it", () => {
  const { state, sent } = run(initial(v(null, "trop long")), { type: "put", value: withGrade(v(null, "trop long"), 4) });
  assert.deepEqual(sent, [{ value: v(4, "trop long"), keepalive: false }]);
  assert.equal(state.status, "saving");
  assert.deepEqual(gradingBody(sent[0].value), { grade: 4, comment: "trop long" });
});

test("clicking the current grade clears it", () => {
  assert.deepEqual(withGrade(v(3, "x"), 3), v(null, "x"));
  assert.deepEqual(withGrade(v(3, "x"), 5), v(5, "x"));
});

test("a save asked while one flies is queued and coalesced: the latest value goes once, after", () => {
  let { state, sent } = run(initial(v(null)), { type: "put", value: v(2) });
  assert.equal(sent.length, 1);
  ({ state, sent } = run(state, { type: "put", value: v(3) }, { type: "edit", value: v(3, "a") }, { type: "commit" }, { type: "put", value: v(5, "ab") }));
  assert.equal(sent.length, 0, "nothing more while one flies");
  assert.equal(state.queued, true);
  ({ state, sent } = run(state, { type: "succeeded", value: v(2) }));
  assert.deepEqual(sent, [{ value: v(5, "ab"), keepalive: false }], "the latest only");
  ({ state, sent } = run(state, { type: "succeeded", value: v(5, "ab") }));
  assert.equal(sent.length, 0);
  assert.equal(state.status, "saved");
  assert.equal(dirty(state, sameGrading), false);
});

test("a queued value equal to what landed is not sent again", () => {
  let { state } = run(initial(v(null)), { type: "put", value: v(2) }, { type: "put", value: v(4) }, { type: "put", value: v(2) });
  const after = run(state, { type: "succeeded", value: v(2) });
  state = after.state;
  assert.equal(after.sent.length, 0);
  assert.equal(state.status, "saved");
});

test("a failure keeps the typed text and offers a retry, which sends it again", () => {
  let { state } = run(initial(v(4, "")), { type: "edit", value: v(4, "manque la source") }, { type: "commit" });
  ({ state } = run(state, { type: "failed", error: "HTTP 500" }));
  assert.equal(state.status, "failed");
  assert.equal(state.error, "HTTP 500");
  assert.deepEqual(state.draft, v(4, "manque la source"));
  const retried = run(state, { type: "commit" });
  assert.deepEqual(retried.sent, [{ value: v(4, "manque la source"), keepalive: false }]);
});

test("the draft untouched since it was sent takes the server's trimmed value; one typed since is kept", () => {
  let { state } = run(initial(v(null)), { type: "edit", value: v(null, " ok ") }, { type: "commit" });
  assert.deepEqual(run(state, { type: "succeeded", value: v(null, "ok") }).state.draft, v(null, "ok"));
  ({ state } = run(state, { type: "edit", value: v(null, " ok, mais") }));
  assert.deepEqual(run(state, { type: "succeeded", value: v(null, "ok") }).state.draft, v(null, " ok, mais"));
});

test("Esc reverts the draft to what the server holds", () => {
  const { state } = run(initial(v(3, "bien")), { type: "edit", value: v(3, "bien, mais") }, { type: "revert" });
  assert.deepEqual(state.draft, v(3, "bien"));
  assert.equal(dirty(state, sameGrading), false);
});

test("hiding the page flushes a dirty draft with keepalive, even while another request flies", () => {
  let { state } = run(initial(v(null)), { type: "put", value: v(2) }, { type: "edit", value: v(2, "à revoir") });
  const flushed = run(state, { type: "flush" });
  assert.deepEqual(flushed.sent, [{ value: v(2, "à revoir"), keepalive: true }]);
  state = flushed.state;
  assert.equal(run(state, { type: "flush" }).sent.length, 0, "nothing new: nothing sent twice");
  assert.equal(run(initial(v(1, "x")), { type: "flush" }).sent.length, 0, "a clean unit sends nothing");
});

test("a value read again is taken while nothing is pending, never over a draft", () => {
  assert.deepEqual(run(initial(v(null)), { type: "external", value: v(5, "from the other tab") }).state.draft, v(5, "from the other tab"));
  const typing = run(initial(v(null)), { type: "edit", value: v(null, "mine") }, { type: "external", value: v(5) });
  assert.deepEqual(typing.state.draft, v(null, "mine"));
  assert.deepEqual(typing.state.saved, v(5));
});

test("keys 1 to 5 grade, nothing else does; the server's answer reads as a value", () => {
  assert.deepEqual(["1", "5", "0", "6", "a", "12"].map(gradeOfKey), [1, 5, null, null, null, null]);
  assert.deepEqual(gradingOf({ grade: null, comment: null }), v(null, ""));
  assert.deepEqual(gradingBody(v(null, "   ")), { grade: null, comment: null });
});
