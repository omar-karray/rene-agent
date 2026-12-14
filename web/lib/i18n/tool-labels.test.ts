/**
 * Every tool the API can call has its label on the chip, in both languages (`chat.tools.names`): none falls back to
 * the neutral `other`. The names come from `lib/assistant-tools.json`, a fixture the API's test keeps equal to the
 * code (`api/tests/assistant/test_tool_names.py`, which regenerates it). A label nothing calls is pruned.
 */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { en } from "./en";
import { fr } from "./fr";

const TOOLS: string[] = JSON.parse(readFileSync(new URL("../assistant-tools.json", import.meta.url), "utf8"));

for (const [locale, words] of [
  ["fr", fr.chat.tools],
  ["en", en.chat.tools],
] as const) {
  test(`${locale}: every tool the API declares has its label`, () => {
    const missing = TOOLS.filter((name) => !Object.hasOwn(words.names, name));
    assert.deepEqual(missing, []);
  });

  test(`${locale}: no label for a tool the API no longer has`, () => {
    const stale = Object.keys(words.names).filter((name) => !TOOLS.includes(name));
    assert.deepEqual(stale, []);
  });
}
