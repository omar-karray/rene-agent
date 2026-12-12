// A proposal card's line (lib/proposal-line.ts): each operation worded by key from the API's diff; null when the diff
// lacks what the line needs; the value shown changing only for the operations that change one. Beside them, the card's
// answers (rev 2 layer 4a): which buttons it offers, what each sends, the PO's own words for a need.
import assert from "node:assert/strict";
import { test } from "node:test";
import type { ChangeDetail } from "./changes.ts";
import {
  STATEMENT,
  answerOf,
  cardButtons,
  cardLayout,
  cardRefusal,
  decisionOf,
  keepInLabel,
  needEdit,
  proposalLine,
  proposalValues,
  replacementLine,
  type ProposalLineWords,
} from "./proposal-line.ts";

// The words as arguments, so the test reads which keys and counts each line receives.
const W: ProposalLineWords = {
  place: (need, from, to) => `place ${need} ${from} ${to}`,
  release: (need, from, choice) => `release ${need} ${from} ${choice}`,
  merge: (a, b, n) => `merge ${a} ${b} ${n}`,
  move: (r, from, to) => `move ${r} ${from} ${to}`,
  delete: (r, n) => `delete ${r} ${n}`,
  exclude: (f) => `exclude ${f}`,
  include: (f) => `include ${f}`,
  create_theme: (label, members, n) => `create_theme ${label} ${members} ${n}`,
  merge_theme: (a, b) => `merge_theme ${a} ${b}`,
  delete_theme: (t) => `delete_theme ${t}`,
  edit_need: (n) => `edit_need ${n}`,
  split_need: (n) => `split_need ${n}`,
  merge_needs: (f) => `merge_needs ${f}`,
  add_need: (f) => `add_need ${f}`,
  delete_need: (n) => `delete_need ${n}`,
  bug_status: (r) => `bug_status ${r}`,
  bug_severity: (r) => `bug_severity ${r}`,
  reclassify: (r) => `reclassify ${r}`,
  and: "and",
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

test("a need set aside says the PO's choice; a request deleted asks its needs' fate, by key (LT 5b)", () => {
  const release = { ...EMPTY, need: NEED, source: REQ_11, feedback: "FB-102", choice: "later" as const };
  assert.equal(proposalLine("release", release, W), "release FB-102 REQ-11 « Export Gantt PDF » later");
  const deleted = { ...EMPTY, subject: REQ_12, needs: 2, choice: "excluded" as const };
  assert.equal(proposalLine("delete", deleted, W), "delete REQ-12 2");
});

test("a theme's cards: a new one by its label and its requests' keys, a merge by keys, a delete by key and label", () => {
  const theme = { key: "TH-3", title: "Impression" };
  const created = { ...EMPTY, subject: theme, requests: 2, members: ["REQ-11", "REQ-12"] };
  assert.equal(proposalLine("create_theme", created, W), "create_theme Impression REQ-11 and REQ-12 2");
  assert.equal(proposalLine("create_theme", { ...created, members: null }, W), "create_theme Impression null 2");
  const merged = { ...EMPTY, subject: theme, destination: { key: "TH-1", title: "Exports" }, requests: 3 };
  assert.equal(proposalLine("merge_theme", merged, W), "merge_theme TH-3 TH-1");
  assert.equal(proposalLine("delete_theme", { ...EMPTY, subject: theme }, W), "delete_theme TH-3 « Impression »");
});

test("a feedback, a theme and a bug are said by key", () => {
  assert.equal(proposalLine("exclude", { ...EMPTY, feedback: "FB-101" }, W), "exclude FB-101");
  const theme = { key: "TH-3", title: "Impression" };
  assert.equal(proposalLine("create_theme", { ...EMPTY, subject: theme, requests: 1 }, W), "create_theme Impression null 1");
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

// ── The card's answers (rev 2 layer 4a, the owner's decisions 1 and 4) ──────────────────────────────

test("the guided card offers Valider · Modifier · Plus tard · Sans suite · Réanalyser, and no « Ignorer »", () => {
  assert.deepEqual(cardButtons("place", true), ["apply", "edit", "later", "excluded", "reread"]);
  assert.deepEqual(cardButtons("create", true), ["apply", "edit", "later", "excluded", "reread"]);
});

test("a card taking a need out of its request offers « Plus tard » and « Sans suite », the PO's choice at the click", () => {
  assert.deepEqual(cardButtons("release", false), ["later", "excluded", "reject"]);
  assert.deepEqual(cardButtons("delete", false), ["later", "excluded", "reject"]); // a request deleted: its needs' (LT 5b)
  assert.deepEqual(decisionOf({ button: "later" }), { action: "apply", choice: "later" });
  assert.deepEqual(decisionOf({ button: "excluded" }), { action: "apply", choice: "excluded" });
});

test("René's other cards keep Appliquer, Modifier where there is a title, Ignorer", () => {
  assert.deepEqual(cardButtons("rename", false), ["apply", "edit", "reject"]);
  assert.deepEqual(cardButtons("create", false), ["apply", "edit", "reject"]);
  assert.deepEqual(cardButtons("merge", false), ["apply", "reject"]);
  assert.deepEqual(decisionOf({ button: "apply" }), { action: "apply" });
  assert.deepEqual(decisionOf({ button: "edit", title: "Export PDF" }), { action: "edit", title: "Export PDF" });
  assert.deepEqual(decisionOf({ button: "reject" }), { action: "reject" });
  assert.equal(decisionOf({ button: "reread" }), null); // the guided analysis's alone
});

test("a guided card's answers go to its session as they are (« Ignorer »: the cleanup's card offers it)", () => {
  assert.deepEqual(answerOf({ button: "later" }), { action: "later" });
  assert.deepEqual(answerOf({ button: "excluded" }), { action: "excluded" });
  assert.deepEqual(answerOf({ button: "reread" }), { action: "reread" });
  assert.deepEqual(answerOf({ button: "edit", title: "Export PDF" }), { action: "edit", title: "Export PDF" });
  assert.deepEqual(answerOf({ button: "edit_need", statement: "Exporter le Gantt", kind: "bug" }), {
    action: "edit_need",
    statement: "Exporter le Gantt",
    kind: "bug",
  });
  assert.deepEqual(answerOf({ button: "edit_need", kind: "feature" }), { action: "edit_need", kind: "feature" });
  assert.deepEqual(answerOf({ button: "reject" }), { action: "reject" });
});

test("« Modifier le besoin » sends the PO's sentence when it differs, the kind when picked, or says why not", () => {
  const shown = "Exporter le planning en CSV";
  assert.deepEqual(needEdit("  Exporter   le Gantt en PDF ", shown, null), { statement: "Exporter le Gantt en PDF" });
  assert.deepEqual(needEdit(shown, shown, "bug"), { kind: "bug" });
  assert.deepEqual(needEdit("Exporter le Gantt", shown, "feature"), { statement: "Exporter le Gantt", kind: "feature" });
  assert.equal(needEdit(` ${shown} `, shown, null), "unchanged");
  assert.equal(needEdit("ab", shown, "bug"), "short");
  assert.equal(needEdit("x".repeat(STATEMENT.max + 1), shown, null), "too_long");
  assert.deepEqual(needEdit("x".repeat(STATEMENT.max), shown, null), { statement: "x".repeat(STATEMENT.max) });
});

test("a « take it out » card proposed with no choice yet names no choice", () => {
  const detail: ChangeDetail = {
    ...EMPTY,
    need: { id: 3, feedback_key: "FB-9", statement: "x" },
    source: { key: "REQ-2", title: "Export" },
    choice: null,
  };
  assert.equal(proposalLine("release", detail, W), "release FB-9 REQ-2 « Export » null");
});

test("« Modifier le besoin » on a new request names which of its needs (`need`)", () => {
  assert.deepEqual(answerOf({ button: "edit_need", statement: "Exporter le Gantt", need: 42 }), {
    action: "edit_need",
    statement: "Exporter le Gantt",
    need: 42,
  });
});

test("a decision refused for its choice or its need's words is told apart from any other error", () => {
  // `POST /proposals/{id}/decision` sends the bare message; the other routes prefix it.
  assert.equal(cardRefusal(422, "choice: place takes no « plus tard » / « sans suite » choice"), "choice");
  assert.equal(cardRefusal(422, "place takes no « plus tard » / « sans suite » choice"), null); // the prefix, never the words
  assert.equal(cardRefusal(422, "choice: release takes a choice"), "choice");
  assert.equal(cardRefusal(422, "need: need 3 is not on this card"), "need");
  assert.equal(cardRefusal(422, "too_long: the title is too long"), null);
  assert.equal(cardRefusal(409, "choice: busy"), null);
});

test("a « remplacée » card names its replacement by its line, else by its title", () => {
  const titles = { place: "Ranger un besoin", create: "Nouvelle demande" };
  const place = { operation: "place" as const, detail: { ...EMPTY, need: NEED, destination: REQ_12 } };
  assert.equal(replacementLine(place, W, titles), "place FB-102 null REQ-12 « SSO SAML »");
  const create = { operation: "create" as const, detail: { ...EMPTY, subject: REQ_11 } };
  assert.equal(replacementLine(create, W, titles), "Nouvelle demande « Export Gantt PDF »");
  assert.equal(replacementLine({ operation: "create" as const, detail: EMPTY }, W, titles), "Nouvelle demande");
});

test("« Ignorer » on a need taken out of its request reads as its result: the need stays in its request", () => {
  const keep = (request: string) => `Laisser dans ${request}`;
  assert.equal(keepInLabel("release", { ...EMPTY, need: NEED, source: REQ_11 }, keep), "Laisser dans REQ-11");
  assert.equal(keepInLabel("release", { ...EMPTY, need: NEED }, keep), null); // no request named: « Ignorer »
  assert.equal(keepInLabel("place", { ...EMPTY, need: NEED, source: REQ_11 }, keep), null);
});

test("cardLayout: three answers at most; the guided card keeps its yes answers and puts « not like this » in the menu", () => {
  assert.deepEqual(cardLayout(cardButtons("place", true)), { visible: ["apply", "edit"], menu: ["later", "excluded", "reread"] });
  // No title or need to write: Modifier is gone, the menu holds the same three.
  assert.deepEqual(cardLayout(["apply", "later", "excluded", "reread"]), { visible: ["apply"], menu: ["later", "excluded", "reread"] });
  // Three answers or fewer: all visible, no menu.
  assert.deepEqual(cardLayout(cardButtons("release", false)), { visible: ["later", "excluded", "reject"], menu: [] });
  assert.deepEqual(cardLayout(cardButtons("rename", false)), { visible: ["apply", "edit", "reject"], menu: [] });
  assert.deepEqual(cardLayout(cardButtons("move", false)), { visible: ["apply", "reject"], menu: [] });
});
