// The workbench's two chats (app/console/questions/bench-chats.ts, lane D): each holds a model or « No model », the
// browser's key reads back field by field, a header names the real model from `GET /health/llm`, the menu offers
// every provider's models, « Launch all » asks the chats with a model, and a question is found by its latest turn.
// `node --test` strips the types; no network, no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  activeSlots,
  askable,
  chosen,
  lineOfTurn,
  modelLabel,
  modelOptions,
  optionValue,
  parseChats,
  parseOptionValue,
  providerLabel,
  sessionLabel,
  toolsValue,
  turnIn,
  withModel,
  withTools,
  type ChatChoices,
  type ListedProvider,
  type ModelChoice,
  type ThreadLine,
} from "../app/console/questions/bench-chats.ts";

/** The value as JSON reads it back (what the browser stores). */
const json = (value: unknown): unknown => JSON.parse(JSON.stringify(value ?? null));

const PROVIDERS: ListedProvider[] = [
  {
    provider: "local",
    label: "Mac mini", // LOCAL_LLM_LABEL (TC.21)
    model: "google/gemma-4-26b-a4b-qat",
    models: ["google/gemma-4-26b-a4b-qat"],
    refusal: null,
  },
  {
    provider: "mistral",
    label: "Mistral",
    model: "mistral-medium-2604",
    models: ["mistral-medium-2604", "mistral-small-2603"],
    refusal: null,
  },
];
const LOCAL: ModelChoice = { provider: "local", model: null, tools: null }; // tools: null, the API's global setting
const SMALL: ModelChoice = { provider: "mistral", model: "mistral-small-2603", tools: null };

test("each chat reads back a model or none, and garbage is the default", () => {
  const stored: ChatChoices = { a: null, b: SMALL };
  assert.deepEqual(json(parseChats(JSON.stringify(stored))), stored);
  const fallback = { a: LOCAL, b: null };
  for (const garbage of [null, "", "{", "[]", '"x"']) {
    assert.deepEqual(json(parseChats(garbage)), fallback);
  }
  const odd = { a: { provider: "openai", model: "x" }, b: { provider: "local", model: "" } };
  assert.deepEqual(json(parseChats(JSON.stringify(odd))), { a: null, b: LOCAL });
});

test("a header names the real model from the settings", () => {
  assert.equal(modelLabel(LOCAL, PROVIDERS), "Mac mini · google/gemma-4-26b-a4b-qat");
  assert.equal(modelLabel({ provider: "mistral", model: null, tools: null }, PROVIDERS), "Mistral · mistral-medium-2604");
  assert.equal(modelLabel(SMALL, PROVIDERS), "Mistral · mistral-small-2603");
  assert.equal(modelLabel(LOCAL, []), "Self-hosted"); // until the API says where it runs
});

test("a header names the place the API gives (TC.21)", () => {
  // the self-hosted provider is named by `LOCAL_LLM_LABEL`, never by a name the console writes
  const elsewhere = [{ ...PROVIDERS[0], label: "GPU box" }, PROVIDERS[1]];
  assert.equal(modelLabel(LOCAL, elsewhere), "GPU box · google/gemma-4-26b-a4b-qat");
  // an API older than TC.21 sends no label
  const unlabelled = Object.fromEntries(Object.entries(PROVIDERS[0]).filter(([k]) => k !== "label")) as ListedProvider;
  assert.equal(providerLabel("local", [unlabelled]), "Self-hosted");
});

test("the menu offers every model once and keeps a choice no longer listed", () => {
  assert.deepEqual(json(modelOptions(PROVIDERS, null)), [LOCAL, { provider: "mistral", model: null, tools: null }, SMALL]);
  const gone = { provider: "mistral", model: "mistral-large-2411" } as ModelChoice;
  assert.deepEqual(json(modelOptions(PROVIDERS, gone).at(-1)), gone);
});

test("the menu offers the lab's models after the product's (TC.30)", () => {
  // small left the product (`models`) for the lab (`lab_models`); the workbench is the lab
  const lab = [PROVIDERS[0], { ...PROVIDERS[1], models: ["mistral-medium-2604"], lab_models: ["mistral-small-2603"] }];
  assert.deepEqual(json(modelOptions(lab, null)), [LOCAL, { provider: "mistral", model: null, tools: null }, SMALL]);
});

for (const [choice, value] of [
  [null, ""],
  [LOCAL, "local:"],
  [SMALL, "mistral:mistral-small-2603"],
] as const) {
  test(`a menu value reads back as its choice: ${JSON.stringify(value)}`, () => {
    assert.equal(optionValue(choice), value);
    assert.deepEqual(json(parseOptionValue(value)), choice);
  });
}

test("« Launch all » asks the chats with a model and the label names them", () => {
  const one: ChatChoices = { a: null, b: SMALL };
  assert.deepEqual(json(chosen(one)), { b: SMALL });
  assert.deepEqual(json(activeSlots(one)), ["b"]);
  assert.equal(sessionLabel(one, PROVIDERS), "Mistral · mistral-small-2603");
  const both: ChatChoices = { a: LOCAL, b: SMALL };
  assert.equal(
    sessionLabel(both, PROVIDERS),
    "Mac mini · google/gemma-4-26b-a4b-qat vs Mistral · mistral-small-2603",
  );
  assert.equal(json(sessionLabel({ a: null, b: null }, PROVIDERS)), null);
});

test("a recorded chat is never asked, whatever its menu holds (TC.31)", () => {
  // on a set from a real conversation, René A is the recording; « Launch all » asks René B only
  const both: ChatChoices = { a: LOCAL, b: SMALL };
  assert.deepEqual(json(askable(both, "a")), { a: null, b: SMALL });
  assert.deepEqual(json(chosen(askable(both, "a"))), { b: SMALL });
  assert.deepEqual(json(askable(both, null)), both); // any other set: as chosen
});

test("a chat picks its tool set, kept across a model change and named in the label (ADR-073)", () => {
  // a choice kept before ADR-084 names a set by its old name: read as today's
  const v2: ModelChoice = { ...LOCAL, tools: "v2" };
  assert.deepEqual(json(parseChats(JSON.stringify({ a: v2, b: null }))), { a: v2, b: null });
  const old = { a: { ...LOCAL, tools: "six" }, b: { ...LOCAL, tools: "classic" } };
  assert.deepEqual(json(parseChats(JSON.stringify(old))), { a: v2, b: { ...LOCAL, tools: "v1" } });
  assert.deepEqual(json(parseChats(JSON.stringify({ a: { ...LOCAL, tools: "nine" }, b: null })).a), LOCAL);
  assert.deepEqual(json(withTools(LOCAL, "v2")), v2);
  assert.deepEqual(json(withTools(v2, "")), LOCAL); // the global setting
  assert.equal(toolsValue(v2), "v2");
  assert.equal(toolsValue(null), "");
  assert.deepEqual(json(withModel(v2, SMALL)), { ...SMALL, tools: "v2" }); // the set is kept
  assert.equal(json(withModel(v2, null)), null);
  const v1: ModelChoice = { ...LOCAL, tools: "v1" };
  assert.equal(
    sessionLabel({ a: v1, b: v2 }, PROVIDERS),
    "Mac mini · google/gemma-4-26b-a4b-qat · v1 vs Mac mini · google/gemma-4-26b-a4b-qat · v2",
  );
});

test("a question is found by its latest turn in the current thread", () => {
  const turns = [
    { thread_id: "chat-1", turn: 2 },
    { thread_id: "chat-2", turn: 1 },
    { thread_id: "chat-1", turn: 5 },
  ];
  assert.equal(turnIn(turns, "chat-1"), 5);
  assert.equal(json(turnIn(turns, "chat-3")), null); // not asked in this conversation yet
  assert.equal(json(turnIn(turns, null)), null);
  // The thread's lines as drawn (lib/chat-view.ts `segments`): a turn's consecutive tool calls are one line.
  const lines = [
    { kind: "entry", entry: { kind: "user", turn: 1 } },
    { kind: "tools", turn: 1, tools: [{ kind: "tool", turn: 1 }, { kind: "tool", turn: 1 }] },
    { kind: "entry", entry: { kind: "answer", turn: 1 } },
    { kind: "entry", entry: { kind: "user", turn: 2 } },
    { kind: "entry", entry: { kind: "answer", turn: 2 } },
  ] as ThreadLine[];
  assert.equal(lineOfTurn(lines, 2), 3); // not 4: the two tool calls of turn 1 are one line
  assert.equal(json(lineOfTurn(lines, 3)), null);
});
