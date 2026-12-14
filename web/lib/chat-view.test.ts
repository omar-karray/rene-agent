// René's thread as the panel lays it out (lib/chat-view.ts): a tool call's label on the chips (TU.13), precise by its
// arguments for the general tools, never the tool's name; consecutive tool calls of a turn as one block; a chip's
// words from the tools' labels; a checked key written in an answer made a link. `node --test` strips the types.
import assert from "node:assert/strict";
import { test } from "node:test";
import type { ChatEntry } from "./assistant.ts";
import {
  answerParts,
  chatProposals,
  isCardClick,
  labelOf,
  linkKeys,
  segments,
  threadLabels,
  splitHeard,
  toolLabel,
  type Segment,
  type ToolWords,
} from "./chat-view.ts";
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

// What the thread heard (rev 2 layer 2), split (René logic 2): a click on a card of the thread is René's reaction in the
// thread at its time; a change card's is its decision line; anything else goes once to « Pendant ce temps » at the top.
function told(id: number): Heard {
  return { id, type: "story.deleted", refs: ["US-9"], operation: null, status: null, proposed: false, planeRef: null, kind: "story", priority: null, detail: null, at: "" };
}
function card(turn: number, over: Partial<Extract<ChatEntry, { kind: "tool" }>>): ChatEntry {
  return { kind: "tool", turn, id: `call-${turn}-${Object.keys(over).join("-")}`, name: "draft_story", args: {}, summary: null, ...over };
}
const after = (id: number, over: Partial<Heard>): Heard => ({ ...told(id), ...over });
const ids = (heard: readonly Heard[]) => heard.map((h) => h.id);

test("a click on a card of any turn is René's reaction; a change card's is its own line; the rest is « during »", () => {
  const entries: ChatEntry[] = [
    card(1, { story_id: 3 }),
    card(2, { story_id: 7, story_line: { line: "drafted", story_id: 7, request_id: 34, story: "US-7", request: "REQ-34" } }),
    card(2, { name: "draft_bug_sheet", args: { request: "REQ-36" }, bug_sheet_id: 101 }),
    card(2, { name: "propose_merge", proposal_id: 12 }),
  ];
  const live = [
    after(61, { type: "story.pushed", refs: ["US-7", "REQ-34"], planeRef: "CAD-12", at: "2026-12-14T10:01:00Z" }), // a card
    after(62, { type: "story.rejected", refs: ["REQ-36"], kind: "bug", at: "2026-12-14T10:02:00Z" }), // the sheet's card
    after(63, { type: "change.applied", refs: ["REQ-35", "REQ-34"], operation: "merge", proposalId: 12 }), // its line
    after(64, { type: "story.pushed", refs: ["US-3", "REQ-30"], at: "2026-12-14T10:00:00Z" }), // an older turn's card
    after(65, { type: "story.rejected", refs: ["REQ-34"], kind: "bug", at: "2026-12-14T10:03:00Z" }), // another bug
    after(66, { type: "change.applied", refs: ["REQ-40"], operation: "rename", at: "2026-12-14T10:05:00Z" }), // a page's
    after(67, { type: "change.applied", refs: ["REQ-41"], operation: "rename", proposalId: 13, at: "2026-12-14T10:04:00Z" }),
  ];
  const { reactions, during } = splitHeard(entries, live);
  assert.deepEqual(ids(reactions), [64, 61, 62]); // by time
  assert.deepEqual(ids(during), [66, 67, 65]); // newest first
  // a key typed as a number, or as its digits, names the same bug
  for (const request of [36, "36"]) {
    const sheet = [card(1, { name: "draft_bug_sheet", args: { request }, bug_sheet_id: 101 })];
    assert.deepEqual(ids(splitHeard(sheet, [live[1]]).reactions), [62]);
  }
  // a failed call drew no card: its line is « during »
  assert.deepEqual(ids(splitHeard([card(1, { story_id: 7, error: "refusé" })], [live[0]]).during), [61]);
});

test("each line once: kept and live merged by id; a dismissed line is gone from « during », never a reaction", () => {
  const sent = after(61, { type: "story.pushed", refs: ["US-7", "REQ-34"], at: "2026-12-14T10:01:00Z" });
  const page = after(62, { type: "story.deleted", refs: ["US-9", "REQ-35"], at: "2026-12-14T10:02:00Z" });
  const entries: ChatEntry[] = [card(1, { story_id: 7 }), { kind: "after", turn: 1, heard: sent }, { kind: "after", turn: 1, heard: page }];
  const both = splitHeard(entries, [sent, page]);
  assert.deepEqual([ids(both.reactions), ids(both.during)], [[61], [62]]);
  const dismissed = splitHeard(entries, [sent, page], new Set([61, 62]));
  assert.deepEqual([ids(dismissed.reactions), ids(dismissed.during)], [[61], []]);
});

test("a kept line and a skill change are never drawn in the thread's flow; a reaction is, at its time", () => {
  const entries: ChatEntry[] = [
    { kind: "user", turn: 1, text: "?", at: "2026-12-14T10:00:00Z" },
    card(1, { story_id: 7 }),
    { kind: "answer", turn: 1, text: "ok", refs: [], provider: null, model: null, seconds: null, fallback: false, at: "" },
    { kind: "after", turn: 1, heard: told(51) },
    { kind: "skill", turn: 1, at: null, name: "story", by: "rene", reason: "auto", left: null },
    { kind: "user", turn: 2, text: "?", at: "2026-12-14T10:05:00Z" },
  ];
  const sent = after(61, { type: "story.pushed", refs: ["US-7"], at: "2026-12-14T10:02:00Z" });
  assert.deepEqual(
    segments(entries, [], [sent]).map((s) => (s.kind === "entry" ? s.entry.kind : s.kind)),
    ["user", "tools", "answer", "cards", "reacted", "user"],
  );
});

// ── René logic 1 (the owner's picks of 2026-12-12): words, then cards; each decision at the time of the click ─────

/** A segment as one word: its entry's kind, or the tools block's call ids. */
const shapeOf = (laid: readonly Segment[]) =>
  laid.map((s) =>
    s.kind === "tools"
      ? s.tools.map((t) => t.id).join("+")
      : s.entry.kind === "cards"
        ? `cards:${s.entry.tools.map((t) => t.id).join("+")}`
        : s.entry.kind === "decided"
          ? `decided:${s.entry.proposalId}`
          : s.entry.kind === "reacted"
            ? `reacted:${s.entry.heard.id}`
            : s.entry.kind,
  );
const said = (turn: number, at: string): ChatEntry => ({ kind: "user", turn, text: "?", at });
const proposed = (turn: number, id: string, proposal: number, name = "propose_rename"): ChatEntry => ({
  kind: "tool",
  turn,
  id,
  name,
  args: {},
  summary: { count: 1, ids: {} },
  proposal_id: proposal,
});
const keptAfter = (turn: number, id: number, at: string): ChatEntry => ({ kind: "after", turn, heard: { ...told(id), at } });

test("a turn's cards come right under its answer, nothing of the turn under them", () => {
  const entries = [said(1, "2026-12-12T10:00:00Z"), tool(1, "read"), proposed(1, "card", 5), answer(1), keptAfter(1, 71, "2026-12-12T10:01:00Z")];
  assert.deepEqual(shapeOf(segments(entries)), ["user", "read+card", "answer", "cards:card"]); // the kept line: « during »
});

test("a turn not closed yet keeps its cards at the thread's end; a stopped or failed turn closes it too", () => {
  const open = [said(1, "2026-12-12T10:00:00Z"), proposed(1, "card", 5)];
  assert.deepEqual(shapeOf(segments(open)), ["user", "card", "cards:card"]);
  const stopped: ChatEntry[] = [...open, { kind: "stopped", turn: 1, partial: "" }, said(2, "2026-12-12T10:05:00Z")];
  assert.deepEqual(shapeOf(segments(stopped)), ["user", "card", "stopped", "cards:card", "user"]);
});

test("a decision's line goes after the turn it happened in, among the turn's reactions by time", () => {
  const entries = [
    said(1, "2026-12-12T10:00:00Z"),
    proposed(1, "card", 5),
    answer(1),
    keptAfter(1, 71, "2026-12-12T10:02:00Z"),
    said(2, "2026-12-12T10:05:00Z"),
    answer(2),
  ];
  // decided in turn 1, before a reaction of the same turn, and once more after turn 2 started
  const reaction = { ...told(72), type: "story.pushed" as const, refs: ["US-4"], at: "2026-12-12T10:02:00Z" };
  const laid = segments(
    entries,
    [
      { proposalId: 9, at: "2026-12-12T10:06:00Z" },
      { proposalId: 5, at: "2026-12-12T10:01:00Z" },
    ],
    [reaction],
  );
  assert.deepEqual(shapeOf(laid), ["user", "card", "answer", "cards:card", "decided:5", "reacted:72", "user", "answer", "decided:9"]);
  // live: decided now, after the last message: at the bottom, before a message still on its way
  const sending: ChatEntry[] = [...entries, { kind: "user", turn: 3, text: "ok", at: null, pending: true }];
  assert.deepEqual(shapeOf(segments(sending, [{ proposalId: 5, at: "2026-12-12T10:07:00Z" }])).slice(-2), ["decided:5", "user"]);
});

test("a card's click draws no bubble: the PO's decision stays in the thread as data, René's line answers it", () => {
  // ADR-127 (1), the owner's pick: « Valider les 3 » compacts the card; the click is not a message
  const click: ChatEntry = { kind: "user", turn: 2, text: "Valider les 3", at: "2026-12-12T10:05:00Z", button: { action: "validate" } };
  const entries = [said(1, "2026-12-12T10:00:00Z"), answer(1), click, answer(2), said(3, "2026-12-12T10:09:00Z"), answer(3)];
  assert.ok(isCardClick(click) && !isCardClick(said(1, "2026-12-12T10:00:00Z")));
  assert.deepEqual(shapeOf(segments(entries)), ["user", "answer", "answer", "user", "answer"]);
  // its turn still starts at the click: a card decided after it comes after its answer, not before
  const laid = segments(entries, [{ proposalId: 5, at: "2026-12-12T10:06:00Z" }]);
  assert.deepEqual(shapeOf(laid), ["user", "answer", "answer", "decided:5", "user", "answer"]);
  // on its way (pending), the click is no bubble either
  const sending: ChatEntry = { kind: "user", turn: 4, text: "Retour suivant", at: null, pending: true, button: { action: "resume" } };
  assert.deepEqual(shapeOf(segments([...entries, sending])).slice(-1), ["answer"]);
});

test("a decision before the first message comes first; a malformed time is dropped", () => {
  const entries = [said(1, "2026-12-12T10:00:00Z"), answer(1)];
  const laid = segments(entries, [
    { proposalId: 3, at: "2026-12-12T09:00:00Z" },
    { proposalId: 4, at: "not a time" },
  ]);
  assert.deepEqual(shapeOf(laid), ["decided:3", "user", "answer"]);
});

test("the chat's own change cards: never one a typed « oui » decided, nor a refused call", () => {
  const entries: ChatEntry[] = [
    proposed(1, "a", 5),
    proposed(2, "b", 6),
    proposed(3, "c", 6, "decide_proposal"), // the PO's « oui » on card 6: code's answer tells it
    { ...proposed(4, "d", 7), error: "refusé" } as ChatEntry,
    proposed(5, "e", 5), // the same card read again
  ];
  assert.deepEqual(chatProposals(entries), [5]);
});

test("an after line about any change card of the thread is not shown: its own decision line tells it", () => {
  const entries: ChatEntry[] = [proposed(1, "a", 12), answer(1), said(2, "2026-12-12T10:05:00Z"), answer(2)];
  const applied = after(63, { type: "change.applied", refs: ["REQ-34"], operation: "rename", proposalId: 12 });
  const split = splitHeard([...entries, { kind: "after", turn: 2, heard: applied }], [applied]);
  assert.deepEqual([split.reactions, split.during], [[], []]);
});

test("an answer's two voices: code's sentence for the cards, then the model's why", () => {
  const line = "Je vous propose de renommer le thème TH-124 « Rappels » en « Rappels et relances ». ";
  assert.deepEqual(answerParts({ text: `${line.trim()}\n\nCe nom dit les deux sujets.`, proposed_line: line.trim() }), {
    line: line.trim(),
    why: "Ce nom dit les deux sujets.",
  });
  // the model's text refused and dropped: the sentence alone
  assert.deepEqual(answerParts({ text: line.trim(), proposed_line: line.trim() }), { line: line.trim(), why: "" });
  // no cards: the text alone
  assert.deepEqual(answerParts({ text: "Bonjour." }), { line: null, why: "Bonjour." });
});
