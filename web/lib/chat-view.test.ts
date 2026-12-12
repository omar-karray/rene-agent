// René's thread as the panel lays it out (lib/chat-view.ts): a tool call's label on the chips (TU.13), precise by its
// arguments for the general tools, never the tool's name; consecutive tool calls of a turn as one block; a chip's
// words from the tools' labels; a checked key written in an answer made a link. `node --test` strips the types.
import assert from "node:assert/strict";
import { test } from "node:test";
import type { ChatEntry } from "./assistant.ts";
import { labelOf, linkKeys, segments, threadLabels, toolLabel, unheard, type ToolWords } from "./chat-view.ts";
import type { Heard } from "./heard.ts";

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

// ── The thread's blocks, labels and links ─────────────────────────────────────────────────────────────

function tool(turn: number, id: string, labels?: Record<string, string>): ChatEntry {
  const summary = { count: 1, ids: {}, ...(labels ? { labels } : {}) };
  return { kind: "tool", turn, id, name: "get_items", args: {}, summary };
}
const user = (turn: number): ChatEntry => ({ kind: "user", turn, text: "?", at: null });
const answer = (turn: number): ChatEntry =>
  ({ kind: "answer", turn, text: "!", refs: [], fallback: false, at: null }) as unknown as ChatEntry;

test("consecutive tool calls of a turn are one block", () => {
  const entries = [user(1), tool(1, "a"), tool(1, "b"), tool(1, "c"), answer(1), user(2), tool(2, "d"), answer(2)];
  const shape = segments(entries).map((s) => (s.kind === "tools" ? [s.kind, s.tools.map((t) => t.id)] : [s.kind, s.entry.kind]));
  assert.deepEqual(shape, [
    ["entry", "user"],
    ["tools", ["a", "b", "c"]],
    ["entry", "answer"],
    ["entry", "user"],
    ["tools", ["d"]],
    ["entry", "answer"],
  ]);
});

test("tool calls of two turns are two blocks, even side by side", () => {
  const laid = segments([tool(1, "a"), tool(2, "b")]);
  assert.deepEqual(
    laid.map((s) => (s.kind === "tools" ? s.turn : null)),
    [1, 2],
  );
});

test("a chip's words come from the tools' labels, the latest winning", () => {
  const entries = [
    tool(1, "a", { "request:11": "Export Gantt" }),
    tool(1, "b", { "request:11": "Export Gantt PDF", "theme:1": "Exports" }),
    tool(1, "c"), // no labels: an older thread
  ];
  assert.deepEqual(Object.fromEntries(threadLabels(entries)), { "request:11": "Export Gantt PDF", "theme:1": "Exports" });
  assert.equal(labelOf(threadLabels(entries), { type: "theme", id: 1 }), "Exports");
});

test("a checked key written in the text becomes a link to itself", () => {
  assert.equal(
    linkKeys("REQ-34 est en tête, devant REQ-12.", new Set(["REQ-34", "REQ-12"])),
    "[REQ-34](REQ-34) est en tête, devant [REQ-12](REQ-12).",
  );
});

test("links, code spans and unchecked keys stay as written", () => {
  const text = "Voir [SSO SAML](REQ-12), `REQ-12`, REQ-99 et XREQ-12.";
  assert.equal(linkKeys(text, new Set(["REQ-12"])), text);
});

// René's « after » lines (rev 2 layer 2): a line the thread holds sits at its place between the turns, and the same line
// heard live is not shown twice below the thread.
function told(id: number): Heard {
  return { id, type: "story.deleted", refs: ["US-9"], operation: null, status: null, proposed: false, planeRef: null, kind: "story", priority: null, detail: null, at: "" };
}

test("a kept line is its own row between the turns", () => {
  const entries: ChatEntry[] = [
    { kind: "user", turn: 1, text: "?", at: null },
    { kind: "after", turn: 1, heard: told(51) },
    { kind: "user", turn: 2, text: "?", at: null },
  ];
  assert.deepEqual(
    segments(entries).map((s) => (s.kind === "entry" ? s.entry.kind : s.kind)),
    ["user", "after", "user"],
  );
});

test("a line the thread holds is not shown again live", () => {
  const live = [told(51), told(52)];
  const entries: ChatEntry[] = [{ kind: "after", turn: 1, heard: told(51) }];
  assert.deepEqual(unheard(live, entries).map((h) => h.id), [52]);
  assert.equal(unheard(live, []), live);
});
