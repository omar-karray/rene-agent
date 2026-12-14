// The PO's edits in the side panel (R5): each operation's body as `POST /changes` reads it, why one cannot be sent
// yet, the preview and history lines in both languages, and the feedback's « hors analyse » read from its log.
// `node --test` strips the types; no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import type { ChangeDetail, ChangeView } from "./changes.ts";
import { PO_EDITS_EN } from "./i18n/po-edits-en.ts";
import { PO_EDITS_FR } from "./i18n/po-edits-fr.ts";
import {
  addNeedBody,
  analysisBody,
  bugSeverityBody,
  bugStatusBody,
  createThemeBody,
  editLine,
  editNeedBody,
  feedbackOut,
  isPanelOperation,
  mergeEntries,
  needKey,
  mergeNeedsBody,
  mergeThemeBody,
  PANEL_OPERATIONS,
  quotesOf,
  ready,
  reclassifyBody,
  releaseBody,
  splitNeedBody,
} from "./po-edits.ts";

const need = { id: 7, statement: "Exporter le planning en CSV" };

test("edit_need: the PO's sentence, cleaned; too short, too long or unchanged is not sent", () => {
  assert.deepEqual(editNeedBody(need, "  Exporter   le planning en CSV avec les équipes "), {
    operation: "edit_need",
    need: 7,
    statement: "Exporter le planning en CSV avec les équipes",
  });
  assert.equal(editNeedBody(need, "ab"), "short");
  assert.equal(editNeedBody(need, "x".repeat(201)), "too_long");
  assert.equal(editNeedBody(need, " Exporter le planning  en CSV"), "unchanged");
});

test("add_need: a sentence, a kind and at least one quote, one per line, three at most", () => {
  assert.deepEqual(addNeedBody(901, "bug", "Les jalons glissent d'une semaine", "les jalons glissent\n\n les jalons glissent \nd'une semaine"), {
    operation: "add_need",
    feedback: 901,
    kind: "bug",
    statement: "Les jalons glissent d'une semaine",
    quotes: ["les jalons glissent", "d'une semaine"],
  });
  assert.equal(addNeedBody(901, "feature", "Un besoin", "  \n "), "no_quote");
  assert.equal(addNeedBody(901, "feature", "Un besoin", "a\nb\nc\nd"), "too_many_quotes");
  assert.equal(addNeedBody(901, "feature", "no", "a"), "short");
  assert.deepEqual(quotesOf("a\n a \nb"), ["a", "b"]);
});

test("split_need: two parts, each a sentence and its quotes; the first stays on the need", () => {
  const body = splitNeedBody(
    need,
    { statement: "Exporter le planning en CSV", quotes: "un export CSV du planning" },
    { statement: "Inclure l'équipe de chaque tâche", quotes: "l'équipe de chaque tâche" },
  );
  assert.deepEqual(body, {
    operation: "split_need",
    need: 7,
    parts: [
      { statement: "Exporter le planning en CSV", quotes: ["un export CSV du planning"] },
      { statement: "Inclure l'équipe de chaque tâche", quotes: ["l'équipe de chaque tâche"] },
    ],
  });
  assert.equal(splitNeedBody(need, { statement: "Exporter", quotes: "" }, { statement: "Inclure", quotes: "x" }), "no_quote");
  assert.equal(splitNeedBody(need, { statement: "Exporter", quotes: "x" }, { statement: "In", quotes: "x" }), "short");
});

test("merge_needs, release: nothing until the PO chose; the need kept is the one the menu opened on", () => {
  assert.equal(mergeNeedsBody(need, null, "Une phrase"), null);
  assert.deepEqual(mergeNeedsBody(need, 8, "Exporter le planning, équipes comprises"), {
    operation: "merge_needs",
    absorbed: 8,
    into: 7,
    statement: "Exporter le planning, équipes comprises",
  });
  assert.equal(releaseBody(7, null), null);
  assert.deepEqual(releaseBody(7, "later"), { operation: "release", need: 7, choice: "later" });
});

test("exclude / include, reclassify, merge_theme: the other side of what is now", () => {
  assert.deepEqual(analysisBody(901, false), { operation: "exclude", feedback: 901 });
  assert.deepEqual(analysisBody(901, true), { operation: "include", feedback: 901 });
  assert.deepEqual(reclassifyBody(12, "feature"), { operation: "reclassify", request: 12, kind: "bug" });
  assert.deepEqual(reclassifyBody(12, "bug"), { operation: "reclassify", request: 12, kind: "feature" });
  assert.equal(mergeThemeBody(3, null, "this"), null);
  assert.deepEqual(mergeThemeBody(3, 7, "this"), { operation: "merge_theme", absorbed: 7, into: 3 });
  assert.deepEqual(mergeThemeBody(3, 7, "other"), { operation: "merge_theme", absorbed: 3, into: 7 });
});

test("create_theme: a label, at least one request (sorted), an optional sentence", () => {
  assert.deepEqual(createThemeBody("  Export et facturation ", [34, 12], ""), {
    operation: "create_theme",
    label: "Export et facturation",
    requests: [12, 34],
  });
  assert.deepEqual(createThemeBody("Export", [12], " Les exports vers la facturation. "), {
    operation: "create_theme",
    label: "Export",
    requests: [12],
    summary: "Les exports vers la facturation.",
  });
  assert.equal(createThemeBody("  ", [12], ""), "empty");
  assert.equal(createThemeBody("Export", [], ""), "no_request");
  assert.equal(createThemeBody("x".repeat(201), [12], ""), "too_long");
});

test("bug_severity and bug_status: code's severity back drops the note; « ne sera pas corrigé » needs a reason", () => {
  assert.deepEqual(bugSeverityBody(278, "S1", " bloque la facturation "), {
    operation: "bug_severity",
    request: 278,
    severity: "S1",
    note: "bloque la facturation",
  });
  assert.deepEqual(bugSeverityBody(278, null, "ignored"), { operation: "bug_severity", request: 278, severity: null });
  assert.deepEqual(bugStatusBody(278, "to_fix", ""), { operation: "bug_status", request: 278, status: "to_fix" });
  assert.equal(bugStatusBody(278, "wont_fix", "  "), "no_reason");
  assert.deepEqual(bugStatusBody(278, "wont_fix", "Corrigé par la 4.2"), {
    operation: "bug_status",
    request: 278,
    status: "wont_fix",
    note: "Corrigé par la 4.2",
  });
  assert.equal(ready("no_reason"), null);
  assert.equal(ready(null), null);
  assert.deepEqual(ready({ operation: "include", feedback: 1 }), { operation: "include", feedback: 1 });
});

const detail = (d: Partial<ChangeDetail>): ChangeDetail => ({
  before: "",
  after: "",
  subject: null,
  source: null,
  destination: null,
  need: null,
  needs: null,
  ...d,
});
const named = (key: string, title: string) => ({ key, title });
const needNamed = (statement: string) => ({ id: 7, feedback_key: "FB-901", statement });

test("each panel operation has a line, in both languages, from its detail", () => {
  const cases: [string, ChangeDetail, string][] = [
    ["edit_need", detail({ before: "Avant", after: "Exporter en CSV", feedback: "FB-901" }), "Besoin de FB-901 reformulé : « Exporter en CSV »"],
    ["edit_need", detail({ before: "feature", after: "bug", feedback: "FB-901" }), "Besoin de FB-901 : fonctionnalité devient bug"],
    ["add_need", detail({ after: "Lier les tâches", feedback: "FB-901" }), "Nouveau besoin dans FB-901 : « Lier les tâches »"],
    ["delete_need", detail({ before: "Un besoin inventé", feedback: "FB-901" }), "Besoin de FB-901 supprimé : « Un besoin inventé »"],
    [
      "split_need",
      detail({ before: "A et B", after: "A", other: needNamed("B"), feedback: "FB-901" }),
      "Besoin de FB-901 scindé en deux : « A » et « B »",
    ],
    [
      "merge_needs",
      detail({ before: "A", after: "A et B", other: needNamed("B"), feedback: "FB-901" }),
      "Deux besoins de FB-901 n'en font plus qu'un : « B » rejoint « A et B »",
    ],
    [
      "release",
      detail({ before: "REQ-272", source: named("REQ-272", "Export"), feedback: "FB-901", choice: "later" }),
      "Besoin de FB-901 sorti de REQ-272 : il reviendra plus tard",
    ],
    [
      "release",
      detail({ after: "REQ-272", destination: named("REQ-272", "Export"), feedback: "FB-901" }),
      "Besoin de FB-901 remis dans REQ-272",
    ],
    ["exclude", detail({ before: "in", after: "out", feedback: "FB-901" }), "FB-901 sorti de l'analyse : ses besoins restent où ils sont"],
    ["include", detail({ before: "out", after: "in", feedback: "FB-901" }), "FB-901 remis dans l'analyse"],
    [
      "reclassify",
      detail({ before: "feature", after: "bug", subject: named("REQ-12", "Jalons décalés") }),
      "REQ-12 « Jalons décalés » : fonctionnalité devient bug",
    ],
    [
      "merge_theme",
      detail({ subject: named("TH-3", "Sprints"), destination: named("TH-7", "Gantt"), requests: 2, total: 5 }),
      "TH-3 « Sprints » fusionné dans TH-7 « Gantt » : 2 demandes déplacées, 5 demandes en tout",
    ],
    ["delete_theme", detail({ subject: named("TH-3", "Sprints") }), "Thème TH-3 « Sprints » supprimé"],
    [
      "create_theme",
      detail({ subject: named("TH-12", "Export"), members: ["REQ-3", "REQ-4", "REQ-9"] }),
      "Thème TH-12 « Export » créé avec REQ-3, REQ-4 et REQ-9",
    ],
    [
      "bug_severity",
      detail({ before: "code", after: "S1", subject: named("REQ-278", "Jalons"), note: "bloque la paie" }),
      "REQ-278 : gravité S1 (avant : celle du calcul) · « bloque la paie »",
    ],
    ["bug_status", detail({ before: "to_triage", after: "to_fix", subject: named("REQ-278", "Jalons") }), "REQ-278 : à corriger"],
  ];
  for (const [operation, d, expected] of cases) {
    assert.ok(isPanelOperation(operation as never), operation);
    assert.equal(editLine(operation as never, d, PO_EDITS_FR.lines), expected, operation);
    const en = editLine(operation as never, d, PO_EDITS_EN.lines);
    assert.ok(en && !en.includes("undefined") && !en.includes("null"), `${operation}: ${en}`);
  }
  assert.equal(editLine("merge", detail({}), PO_EDITS_FR.lines), null);
  assert.equal(editLine("split_need", detail({ feedback: "FB-901" }), PO_EDITS_FR.lines), null);
});

test("both dictionaries word every panel operation, and every problem", () => {
  for (const words of [PO_EDITS_FR, PO_EDITS_EN]) {
    for (const operation of PANEL_OPERATIONS) {
      assert.ok(words.titles[operation]("FB-901").length > 0, operation);
      assert.ok(words.hints[operation].length > 0, operation);
      assert.ok(words.confirm[operation].length > 0, operation);
    }
    assert.match(words.problems.short(3), /3/);
    assert.match(words.problems.too_many_quotes(3), /3/);
  }
});

const entry = (operation: ChangeView["operation"], after: string): ChangeView =>
  ({ operation, detail: detail({ after }) }) as ChangeView;

test("a feedback is out when the newest « hors analyse » or its reverse says so; unknown when the log never did", () => {
  assert.equal(feedbackOut([]), null);
  assert.equal(feedbackOut([entry("add_need", "x"), entry("exclude", "out")]), true);
  assert.equal(feedbackOut([entry("exclude", "in"), entry("exclude", "out")]), false); // its undo, newest first
  assert.equal(feedbackOut([entry("include", "in"), entry("exclude", "out")]), false);
});

test("a feedback's history is its log and its needs' as one, each entry once, newest first", () => {
  const at = (id: number) => ({ id }) as ChangeView;
  assert.deepEqual(
    mergeEntries([[at(9), at(4)], [at(7), at(4)], []]).map((e) => e.id),
    [9, 7, 4],
  );
  assert.equal(needKey(7), "BES-7");
});
