// A tool call's label on René's chips (TU.13): precise by its arguments for the general tools, never the tool's name.
import assert from "node:assert/strict";
import { test } from "node:test";
import { toolLabel, type ToolWords } from "./chat-view.ts";

const WORDS: ToolWords = {
  names: { get_items: "Lecture de fiches", list_items: "Liste", count_items: "Comptage", search: "Recherche" },
  search: { docs: "Recherche dans la documentation" },
  list: { ranking: "Classement", bugs: "Triage des bugs", theme: "Liste des thèmes", request: "Liste des demandes" },
  count: { feedback: "Comptage des retours" },
  other: "Lecture des données",
};

test("a search is named by its corpus, a count by its type", () => {
  assert.equal(toolLabel("search", { query: "export", scope: "docs" }, WORDS), "Recherche dans la documentation");
  assert.equal(toolLabel("count_items", { type: "feedback", days: 7 }, WORDS), "Comptage des retours");
});

test("the plan and the bug lane have their own names; any other list is named by its type", () => {
  assert.equal(toolLabel("list_items", { type: "request", sort: "rank" }, WORDS), "Classement");
  assert.equal(toolLabel("list_items", { type: "request", kind: "bug" }, WORDS), "Triage des bugs");
  assert.equal(toolLabel("list_items", { type: "request", status: "open" }, WORDS), "Liste des demandes");
  assert.equal(toolLabel("list_items", { type: "theme", sort: "trend" }, WORDS), "Liste des thèmes");
});

test("an argument the tables do not know falls back to the tool's label", () => {
  assert.equal(toolLabel("search", { scope: "elsewhere" }, WORDS), "Recherche");
  assert.equal(toolLabel("list_items", { type: "toString" }, WORDS), "Liste");
  assert.equal(toolLabel("count_items", {}, WORDS), "Comptage");
  assert.equal(toolLabel("get_items", { refs: ["REQ-1"] }, WORDS), "Lecture de fiches");
});

test("a tool with no label gets the neutral one, never its own name", () => {
  assert.equal(toolLabel("some_new_tool", {}, WORDS), "Lecture des données");
  assert.equal(toolLabel("constructor", {}, WORDS), "Lecture des données");
});
