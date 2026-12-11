// The kit's page helpers (views.ts): the catalog filtered and grouped, failed steps, served ids against the catalog,
// « Select all », and a graph's model options in the assignment modal. No DOM, no network.
import assert from "node:assert/strict";
import { test } from "node:test";
import { DEFAULT_PRESETS, EMPTY_PROVIDER, GOOGLE_AI_STUDIO } from "./catalog";
import { GATEWAY, LOCAL, MODELS, SERVED } from "./fixtures";
import {
  cardStatus,
  catalogGroups,
  changes,
  checkNewProvider,
  CUSTOM,
  failedSteps,
  filterModels,
  modelOptions,
  NEW_PROVIDER,
  NO_FILTER,
  pickPreset,
  servedCounts,
  servedRows,
  toggleAll,
  toggled,
  type ProviderOption,
} from "./views";

test("toggled: flips one id, the others kept, the set given untouched", () => {
  const start = new Set(["a"]);
  assert.deepEqual([...toggled(start, "b")].sort(), ["a", "b"]);
  assert.deepEqual([...toggled(start, "a")], []);
  assert.deepEqual([...start], ["a"]);
});

test("cardStatus: off when disabled, down when it cannot run, else the last test's tone, else ok", () => {
  assert.deepEqual(cardStatus(GATEWAY), { tone: "ok", enabled: true, keySet: true, connection: null });
  assert.equal(cardStatus(GATEWAY, "ok").tone, "ok");
  assert.equal(cardStatus(GATEWAY, "not_openai").tone, "degraded");
  assert.equal(cardStatus(GATEWAY, "refused").tone, "down");
  assert.equal(cardStatus(GATEWAY, "unreachable").tone, "down");
  assert.equal(cardStatus({ ...GATEWAY, refusal: "no key" }, "ok").tone, "down");
  assert.equal(cardStatus({ ...GATEWAY, enabled: false, refusal: "disabled" }, "ok").tone, "off");
  assert.equal(cardStatus(LOCAL).keySet, false);
});

test("pickPreset: a tile fills the form, « Custom » empties it; the key's mode kept, the confirmation asked again", () => {
  const picked = pickPreset({ ...NEW_PROVIDER, keyMode: "env", confirmed: true }, "Google AI Studio", DEFAULT_PRESETS);
  assert.deepEqual(picked.draft, GOOGLE_AI_STUDIO);
  assert.equal(picked.pick, "Google AI Studio");
  assert.equal(picked.keyMode, "env");
  assert.equal(picked.confirmed, false);
  const custom = pickPreset(picked, CUSTOM, DEFAULT_PRESETS);
  assert.deepEqual([custom.pick, custom.draft], [CUSTOM, EMPTY_PROVIDER]);
  assert.equal(pickPreset(picked, "unknown", DEFAULT_PRESETS).pick, CUSTOM);
});

test("checkNewProvider: empty fields hold « Add » back; a typed field says what is wrong; « None » needs no key", () => {
  const empty = checkNewProvider(NEW_PROVIDER, false);
  assert.deepEqual(empty.missing, ["label", "id", "baseUrl", "key"]);
  assert.deepEqual([empty.id, empty.baseUrl, empty.ready], [null, null, false]);
  const google = pickPreset(NEW_PROVIDER, "Google AI Studio", DEFAULT_PRESETS);
  assert.deepEqual(checkNewProvider(google, false).missing, ["key"]);
  assert.equal(checkNewProvider(google, true).ready, true);
  assert.equal(checkNewProvider({ ...google, keyMode: "none" }, false).ready, true);
  assert.deepEqual(checkNewProvider({ ...google, keyMode: "env" }, false).missing, ["keyEnv"]);
  assert.notEqual(checkNewProvider({ ...google, keyMode: "env", keyEnv: "lower" }, false).keyEnv, null);
  const selfHosted = { ...google, keyMode: "none" as const, draft: { ...google.draft, privacy: "self_hosted" as const } };
  assert.deepEqual(checkNewProvider(selfHosted, false).missing, ["confirm"]);
  assert.equal(checkNewProvider({ ...selfHosted, confirmed: true }, false).ready, true);
  const bad = checkNewProvider({ ...google, draft: { ...google.draft, id: "Bad_Id", base_url: "ftp://host" } }, true);
  assert.notEqual(bad.id, null);
  assert.notEqual(bad.baseUrl, null);
  assert.equal(bad.ready, false);
});

test("filterModels: a query in the id, label or provider, any case, and a verification state", () => {
  assert.equal(filterModels(MODELS, NO_FILTER).length, 4);
  assert.deepEqual(filterModels(MODELS, { query: "BETA", status: "all" }).map((m) => m.id), ["gx/beta-7b"]);
  assert.deepEqual(filterModels(MODELS, { query: "alpha", status: "all" }).map((m) => m.id), ["local/alpha-local"]);
  assert.deepEqual(filterModels(MODELS, { query: "gateway", status: "failed" }).map((m) => m.id), ["gx/gamma-2b"]);
  assert.deepEqual(filterModels(MODELS, { query: "", status: "never" }).map((m) => m.id), ["gx/delta-1b", "local/alpha-local"]);
});

test("catalogGroups: by provider in the providers' order, with the header's privacy and key state", () => {
  const groups = catalogGroups(MODELS, [LOCAL, GATEWAY]);
  assert.deepEqual(groups.map((g) => [g.provider, g.models.length]), [["local", 1], ["gx", 3]]);
  assert.deepEqual([groups[0].masked, groups[0].keySet], [false, false]);
  assert.deepEqual([groups[1].label, groups[1].masked, groups[1].keySet], ["Gateway X", true, true]);
  // providers not read yet: the models' own order, the key state unknown
  assert.deepEqual(catalogGroups(MODELS).map((g) => [g.provider, g.keySet]), [["gx", null], ["local", null]]);
});

test("failedSteps: what the last verification did not pass; nothing when never verified", () => {
  assert.deepEqual(failedSteps(MODELS[1]), ["tool_call", "tool_loop"]);
  assert.deepEqual(failedSteps(MODELS[0]), []);
  assert.deepEqual(failedSteps(MODELS[3]), []);
});

test("servedRows and servedCounts: the catalog's ids first, the search kept, the counts told", () => {
  assert.deepEqual(servedRows(SERVED.served, "").map((s) => s.id), ["beta-7b", "zeta-9b", "eta-3b"]);
  assert.deepEqual(servedRows(SERVED.served, "ETA").map((s) => s.id), ["beta-7b", "zeta-9b", "eta-3b"]);
  assert.deepEqual(servedRows(SERVED.served, "zeta").map((s) => s.id), ["zeta-9b"]);
  assert.deepEqual(servedCounts(SERVED.served), { served: 3, inCatalog: 1, added: 2 });
});

test("toggleAll: ticks the shown new ids, never one in the catalog; again unticks them, keeping the others", () => {
  const rows = servedRows(SERVED.served, "");
  const all = toggleAll(new Set(), rows);
  assert.deepEqual([...all].sort(), ["eta-3b", "zeta-9b"]);
  assert.deepEqual([...toggleAll(all, rows)], []);
  const kept = toggleAll(new Set(["elsewhere"]), servedRows(SERVED.served, "zeta"));
  assert.deepEqual([...kept].sort(), ["elsewhere", "zeta-9b"]);
});

const GX: ProviderOption = { provider: "gx", label: "Gateway X", model: "beta-7b", models: ["beta-7b", "gamma-2b"], refusal: null };
const BOX: ProviderOption = { provider: "local", label: "Box", model: "alpha-local", models: ["alpha-local"], refusal: null };

test("modelOptions: every model listed, the guard's refusals greyed with their reason, the catalog's state beside", () => {
  const blocked = { "gx/gamma-2b": "gx/gamma-2b did not pass a tool call (needs tools and JSON)" };
  const options = modelOptions(GX, blocked, MODELS);
  assert.deepEqual(
    options.map((o) => [o.model, o.isDefault, o.why, o.status]),
    [
      ["beta-7b", true, null, "passed"],
      ["gamma-2b", false, blocked["gx/gamma-2b"], "failed"],
    ],
  );
  // an environment model never verified is not refused by the guard: selectable, marked « never »
  assert.deepEqual(modelOptions(BOX, {}, MODELS).map((o) => [o.why, o.status]), [[null, "never"]]);
  // a provider that cannot run greys every model with its reason
  assert.ok(modelOptions({ ...GX, refusal: "no key" }, {}, MODELS).every((o) => o.why === "no key"));
});

test("changes: a provider's default named or not is the same model; the environment default is its own choice", () => {
  const providers = [GX, BOX];
  assert.equal(changes({ provider: "gx", model: null }, { provider: "gx", model: "beta-7b" }, providers), false);
  assert.equal(changes({ provider: "gx", model: null }, { provider: "gx", model: "gamma-2b" }, providers), true);
  assert.equal(changes(null, null, providers), false);
  assert.equal(changes(null, { provider: "local", model: null }, providers), true);
});
