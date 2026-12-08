// The PO's chat model as the API lists them (lib/health.ts): a browser still holding a model the product no longer
// offers (« small », moved to the lab by TC.30) answers on the provider's default, never on that model.
import assert from "node:assert/strict";
import { test } from "node:test";
import { chatModel, usableChoice, type LlmHealth } from "./health.ts";

const HEALTH = {
  active: "local",
  default: "local",
  chat_default: "local",
  providers: [
    { provider: "local", status: "ok", model: "gemma-test", models: ["gemma-test"], latency_ms: 1, detail: "", locked: false, refusal: null },
    {
      provider: "mistral",
      status: "ok",
      model: "mistral-medium-2604",
      models: ["mistral-medium-2604"],
      lab_models: ["mistral-small-2603"],
      latency_ms: 1,
      detail: "",
      locked: false,
      refusal: null,
    },
  ],
} satisfies LlmHealth;

test("a lab model kept by the browser falls back to the provider's default", () => {
  const kept = { provider: "mistral" as const, model: "mistral-small-2603" };
  assert.deepEqual(usableChoice(HEALTH, kept), { provider: "mistral", model: null });
  assert.equal(chatModel(HEALTH, kept), "mistral-medium-2604");
});

test("a product model stays the PO's choice", () => {
  const medium = { provider: "mistral" as const, model: "mistral-medium-2604" };
  assert.deepEqual(usableChoice(HEALTH, medium), medium);
});
