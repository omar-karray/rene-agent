// The kit's page helpers (views.ts): the catalog filtered and grouped, failed steps, served ids against the catalog,
// « Select all », and a graph's model options in the assignment modal. No DOM, no network.
import assert from "node:assert/strict";
import { test } from "node:test";
import { GATEWAY, LOCAL, MODELS, SERVED } from "./fixtures";
import {
  catalogGroups,
  changes,
  failedSteps,
  filterModels,
  modelOptions,
  NO_FILTER,
  servedCounts,
  servedRows,
  toggleAll,
  type ProviderOption,
} from "./views";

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
