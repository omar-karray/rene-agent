// A proposal card's line (lib/proposal-line.ts): each operation worded by key from the API's diff; null when the diff
// lacks what the line needs; the value shown changing only for the operations that change one.
import assert from "node:assert/strict";
import { test } from "node:test";
import type { ChangeDetail } from "./changes.ts";
import { proposalLine, proposalValues, type ProposalLineWords } from "./proposal-line.ts";

// The words as arguments, so the test reads which keys and counts each line receives.
const W: ProposalLineWords = {
  place: (need, from, to) => `place ${need} ${from} ${to}`,
  release: (need, from, choice) => `release ${need} ${from} ${choice}`,
  merge: (a, b, n) => `merge ${a} ${b} ${n}`,
  move: (r, from, to) => `move ${r} ${from} ${to}`,
  delete: (r, n, choice) => `delete ${r} ${n} ${choice}`,
  exclude: (f) => `exclude ${f}`,
  include: (f) => `include ${f}`,
  create_theme: (t, n) => `create_theme ${t} ${n}`,
  merge_theme: (a, b, n) => `merge_theme ${a} ${b} ${n}`,
  delete_theme: (t) => `delete_theme ${t}`,
  edit_need: (n) => `edit_need ${n}`,
  split_need: (n) => `split_need ${n}`,
  merge_needs: (f) => `merge_needs ${f}`,
  add_need: (f) => `add_need ${f}`,
  delete_need: (n) => `delete_need ${n}`,
  bug_status: (r) => `bug_status ${r}`,
  bug_severity: (r) => `bug_severity ${r}`,
  reclassify: (r) => `reclassify ${r}`,
};

const EMPTY: ChangeDetail = { before: "", after: "", subject: null, source: null, destination: null, need: null, needs: null };
const REQ_11 = { key: "REQ-11", title: "Export Gantt PDF" };
const REQ_12 = { key: "REQ-12", title: "SSO SAML" };
const NEED = { id: 1021, feedback_key: "FB-102", statement: "Pages manquantes" };

test("a need placed is named by its feedback, the requests by key and title", () => {
  const detail = { ...EMPTY, need: NEED, source: REQ_11, destination: REQ_12 };
  assert.equal(proposalLine("place", detail, W), "place FB-102 REQ-11 « Export Gantt PDF » REQ-12 « SSO SAML »");
  assert.equal(proposalLine("place", { ...detail, source: null }, W), "place FB-102 null REQ-12 « SSO SAML »");
  assert.equal(proposalLine("place", { ...detail, destination: null }, W), null);
});

test("a need set aside says the PO's choice, a request deleted its needs' fate", () => {
  const release = { ...EMPTY, need: NEED, source: REQ_11, feedback: "FB-102", choice: "later" as const };
  assert.equal(proposalLine("release", release, W), "release FB-102 REQ-11 « Export Gantt PDF » later");
  const deleted = { ...EMPTY, subject: REQ_12, needs: 2, choice: "excluded" as const };
  assert.equal(proposalLine("delete", deleted, W), "delete REQ-12 « SSO SAML » 2 excluded");
});

test("a feedback, a theme and a bug are said by key", () => {
  assert.equal(proposalLine("exclude", { ...EMPTY, feedback: "FB-101" }, W), "exclude FB-101");
  const theme = { key: "TH-3", title: "Impression" };
  assert.equal(proposalLine("create_theme", { ...EMPTY, subject: theme, requests: 1 }, W), "create_theme TH-3 « Impression » 1");
  assert.equal(proposalLine("bug_severity", { ...EMPTY, subject: REQ_11 }, W), "bug_severity REQ-11 « Export Gantt PDF »");
  assert.equal(proposalLine("rename", { ...EMPTY, subject: REQ_11 }, W), null); // a rename has its own form
});

test("only the operations that change a value show it, and only when it changes", () => {
  assert.deepEqual(proposalValues("edit_need", { ...EMPTY, before: "feature", after: "bug" }), {
    before: "feature",
    after: "bug",
  });
  assert.deepEqual(proposalValues("bug_status", { ...EMPTY, before: "None", after: "to_fix" }), {
    before: null,
    after: "to_fix",
  });
  assert.equal(proposalValues("edit_need", { ...EMPTY, before: "bug", after: "bug" }), null);
  assert.equal(proposalValues("merge", { ...EMPTY, before: "a", after: "b" }), null);
});
