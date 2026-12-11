// The console kit's catalog helpers (components/kit/console/catalog.ts): ids and their addresses, prices, verification words,
// the provider id rule, blocked options. `node --test` strips the types; no network, no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  baseUrlRefusal,
  blockedReason,
  catalogId,
  envNameRefusal,
  formatPrice,
  formatTokens,
  groupByProvider,
  idFromSegments,
  modelHref,
  modelsHref,
  parseCount,
  providerIdRefusal,
  verificationLabel,
} from "./catalog.ts";

test("providerIdRefusal: the API's rule, 1 to 16 lowercase letters, digits, inner dashes", () => {
  assert.equal(providerIdRefusal("google-ai-studio"), null);
  assert.equal(providerIdRefusal("a"), null);
  assert.match(providerIdRefusal("") ?? "", /required/);
  assert.match(providerIdRefusal("google-ai-studio1") ?? "", /16/);
  assert.notEqual(providerIdRefusal("Google"), null);
  assert.notEqual(providerIdRefusal("-lead"), null);
  assert.notEqual(providerIdRefusal("trail-"), null);
  assert.notEqual(providerIdRefusal("a_b"), null);
});

test("envNameRefusal: empty or an upper-case .env name", () => {
  assert.equal(envNameRefusal(""), null);
  assert.equal(envNameRefusal("GOOGLE_AI_STUDIO_KEY"), null);
  assert.notEqual(envNameRefusal("google_key"), null);
  assert.notEqual(envNameRefusal("1KEY"), null);
});

test("baseUrlRefusal: http or https with a host; no credentials, query or fragment", () => {
  assert.equal(baseUrlRefusal("https://models.example.test/v1"), null);
  assert.equal(baseUrlRefusal(" http://192.0.2.10:1234/v1 "), null);
  assert.match(baseUrlRefusal("") ?? "", /required/);
  assert.notEqual(baseUrlRefusal("models.example.test/v1"), null);
  assert.notEqual(baseUrlRefusal("ftp://models.example.test"), null);
  assert.notEqual(baseUrlRefusal("https://"), null);
  assert.match(baseUrlRefusal("https://user:secret@models.example.test/v1") ?? "", /credentials/);
  assert.notEqual(baseUrlRefusal("https://models.example.test/v1?key=x"), null);
});

test("modelHref and idFromSegments: a served id with a slash goes there and back", () => {
  const id = catalogId("google-ai-studio", "models/gemma 3");
  assert.equal(modelHref(id), "/console/settings/models/google-ai-studio/models/gemma%203");
  assert.equal(idFromSegments(["google-ai-studio", "models", "gemma%203"]), id);
  assert.equal(idFromSegments(["local", "gemma 3"]), "local/gemma 3");
  assert.equal(idFromSegments(["local", "100%"]), "local/100%"); // a bad escape is kept as it is
});

test("formatPrice: a decimal string or a number, per million tokens; unknown and free read as words", () => {
  assert.equal(formatPrice("0.40", "USD"), "0.4 USD");
  assert.equal(formatPrice(2.5, "EUR"), "2.5 EUR");
  assert.equal(formatPrice("0.075", "USD"), "0.075 USD");
  assert.equal(formatPrice("0", "USD"), "free");
  assert.equal(formatPrice(null, "USD"), "—");
  assert.equal(formatPrice("abc", "USD"), "—");
});

test("verificationLabel: the status and its day, or never verified", () => {
  assert.equal(verificationLabel("passed", "2026-12-11T09:30:00Z"), "passed 2026-12-11");
  assert.equal(verificationLabel("failed", "2026-12-10T22:00:00+01:00"), "failed 2026-12-10");
  assert.equal(verificationLabel("never", null), "never verified");
});

test("blockedReason: keyed by catalog id; an empty model or no map blocks nothing", () => {
  const blocked = { "local/gemma-test": "never verified" };
  assert.equal(blockedReason(blocked, "local", "gemma-test"), "never verified");
  assert.equal(blockedReason(blocked, "mistral", "gemma-test"), null);
  assert.equal(blockedReason(blocked, "local", ""), null);
  assert.equal(blockedReason(undefined, "local", "gemma-test"), null);
});

test("groupByProvider: in the order each provider first appears, the input untouched", () => {
  const input = [
    { provider_id: "mistral", id: "a" },
    { provider_id: "local", id: "b" },
    { provider_id: "mistral", id: "c" },
  ];
  assert.deepEqual(
    groupByProvider(input).map(([p, items]) => [p, items.map((i) => i.id)]),
    [
      ["mistral", ["a", "c"]],
      ["local", ["b"]],
    ],
  );
  assert.equal(input.length, 3);
});

test("modelsHref: the Models page, filtered on a provider when given (a card's link)", () => {
  assert.equal(modelsHref(), "/console/settings/models");
  assert.equal(modelsHref("local"), "/console/settings/models?provider=local");
  assert.equal(modelsHref("a b"), "/console/settings/models?provider=a%20b");
});

test("formatTokens: thousands in short, powers of two read as their k", () => {
  assert.equal(formatTokens(512), "512");
  assert.equal(formatTokens(32768), "32k");
  assert.equal(formatTokens(131072), "128k");
  assert.equal(formatTokens(128000), "128k");
  assert.equal(formatTokens(200000), "200k");
});

test("parseCount: empty is null, digits a number, anything else NaN", () => {
  assert.equal(parseCount(" "), null);
  assert.equal(parseCount("32768"), 32768);
  assert.ok(Number.isNaN(parseCount("12k") ?? 0));
});
