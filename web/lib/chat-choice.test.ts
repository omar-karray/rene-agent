// The PO's chat choice as the browser keeps it (lib/chat-choice.ts, TC.14): a value stored before TC.14 (the bare
// provider) reads as that provider with no model, the JSON form keeps a model, anything else is no choice.
// `node --test` strips the types; no network, no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import { choiceValue, parseChoice, parseChoiceValue, serializeChoice } from "./chat-choice.ts";

/** The value as JSON reads it back: what the browser stores and the API receives. */
const json = (value: unknown): unknown => JSON.parse(JSON.stringify(value ?? null));

test("a value stored before TC.14 reads as the provider alone", () => {
  assert.deepEqual(json([parseChoice("local"), parseChoice("mistral")]), [
    { provider: "local", model: null },
    { provider: "mistral", model: null },
  ]);
});

test("the JSON form keeps the model and round-trips", () => {
  const choice = { provider: "mistral", model: "mistral-small-2603" } as const;
  assert.deepEqual(json(parseChoice(serializeChoice(choice))), choice);
});

for (const stored of [null, "", "openai", "claude", "{", "[]", '{"provider":"a:b","model":"x"}', '{"model":"x"}']) {
  test(`anything else is no choice: ${JSON.stringify(stored)}`, () => {
    assert.equal(json(parseChoice(stored)), null);
  });
}

test("a catalog provider's choice reads as it is: the menu says whether it is still offered", () => {
  const google = { provider: "google-ai-studio", model: "gemini-3.5-flash-lite" } as const;
  assert.deepEqual(json(parseChoice(serializeChoice(google))), google);
  assert.deepEqual(json(parseChoiceValue(choiceValue("google-ai-studio", "gemini-3.5-flash-lite"))), google);
});

test("a menu value names a provider and a model that may hold a colon", () => {
  assert.deepEqual(json(parseChoiceValue(choiceValue("local", "gemma:2b"))), { provider: "local", model: "gemma:2b" });
  assert.equal(json(parseChoiceValue("default")), null);
});
