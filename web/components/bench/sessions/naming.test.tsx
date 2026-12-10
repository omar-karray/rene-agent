/** The name preview mirrors api/app/bench/naming.py: the same slugs, the same normalisation, the same passes. */
import assert from "node:assert/strict";
import { test } from "node:test";
import { hex, newName, normalised, passes, slug } from "./naming";

test("a model's slug is its last path segment, lowercase, other characters one dash", () => {
  assert.equal(slug("google/gemma-4-26b-a4b"), "gemma-4-26b-a4b");
  assert.equal(slug("mistral-medium-2604"), "mistral-medium-2604");
  assert.equal(slug("Qwen/Qwen3 30B_A3B"), "qwen3-30b-a3b");
  assert.equal(slug("org/--.."), "model");
  assert.equal(slug("x".repeat(80)).length, 50);
});

test("a new name is the slug and four hex digits", () => {
  assert.equal(hex(() => 0), "0000");
  assert.equal(hex(() => 0.999999), "ffff");
  assert.equal(newName("google/gemma-4-26b-a4b", "3f9a"), "gemma-4-26b-a4b-3f9a");
});

test("a typed name is normalised, or said refused", () => {
  assert.deepEqual(normalised("Gemma4 testing ToolV1"), { name: "gemma4-testing-toolv1" });
  assert.deepEqual(normalised(" -- "), { refused: "empty" });
  assert.deepEqual(normalised("a".repeat(61)), { refused: "long" });
});

test("repeated passes are name, name-2, name-3", () => {
  assert.deepEqual(passes("run", 3), ["run", "run-2", "run-3"]);
  assert.deepEqual(passes("run", 1), ["run"]);
});
