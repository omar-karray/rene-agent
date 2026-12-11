// The kit's page helpers (views.ts): a card's state, the catalog filtered by provider, a model's key parameters, where
// it is used and served, « Add models »'s provider, tab and typed ids, served ids against the catalog, « Select all »,
// and the assignment picker's rows. No DOM, no network.
import assert from "node:assert/strict";
import { test } from "node:test";
import { DEFAULT_PRESETS, EMPTY_PROVIDER, GOOGLE_AI_STUDIO, idFromName } from "./catalog";
import { GATEWAY, LOCAL, MODELS, SERVED } from "./fixtures";
import {
  addTab,
  addTarget,
  cardState,
  changes,
  checkNewProvider,
  failedSteps,
  filterModels,
  idNote,
  keyParams,
  modelOptions,
  NEW_PROVIDER,
  NO_FILTER,
  isFiltered,
  OWN_SERVER,
  pickerRows,
  pickPreset,
  readStatus,
  servedCounts,
  servedRows,
  servedState,
  SLOW_MS,
  testReading,
  toggleAll,
  toggled,
  typedIds,
  quirkRows,
  unknownWindow,
  usedByIndex,
  usesDefaults,
  windowSource,
  windowWarning,
  type ProviderOption,
} from "./views";

test("toggled: flips one id, the others kept, the set given untouched", () => {
  const start = new Set(["a"]);
  assert.deepEqual([...toggled(start, "b")].sort(), ["a", "b"]);
  assert.deepEqual([...toggled(start, "a")], []);
  assert.deepEqual([...start], ["a"]);
});

test("cardState: disabled first, failing on a refusal or a bad test, connected on an ok one, else not tested", () => {
  assert.deepEqual(cardState(GATEWAY), { tone: "idle", state: "not_tested", key: "set" });
  assert.deepEqual(cardState(GATEWAY, "ok"), { tone: "ok", state: "connected", key: "set" });
  assert.deepEqual(cardState(GATEWAY, "checking"), { tone: "idle", state: "checking", key: "set" });
  assert.equal(cardState({ ...GATEWAY, enabled: false }, "checking").state, "disabled");
  assert.deepEqual([cardState(GATEWAY, "not_openai").tone, cardState(GATEWAY, "not_openai").state], ["degraded", "failing"]);
  assert.equal(cardState(GATEWAY, "refused").tone, "down");
  assert.equal(cardState(GATEWAY, "unreachable").state, "failing");
  assert.deepEqual(cardState({ ...GATEWAY, refusal: "no key" }, "ok"), { tone: "down", state: "failing", key: "set" });
  assert.deepEqual(cardState({ ...GATEWAY, enabled: false, refusal: "disabled" }, "ok").state, "disabled");
  // the key named when set, or when a cloud provider has none; a self-hosted server without one: nothing said
  assert.equal(cardState({ ...GATEWAY, key: { ...GATEWAY.key, set: false } }).key, "none");
  assert.equal(cardState(LOCAL).key, null);
});

test("pickPreset: nothing chosen at first; a preset fills the form; the key's mode kept, the confirmation asked again", () => {
  assert.equal(NEW_PROVIDER.pick, null);
  const picked = pickPreset({ ...NEW_PROVIDER, keyMode: "env", confirmed: true }, "Google AI Studio", DEFAULT_PRESETS);
  assert.deepEqual(picked.draft, GOOGLE_AI_STUDIO);
  assert.equal(picked.pick, "Google AI Studio");
  assert.equal(picked.keyMode, "env");
  assert.equal(picked.confirmed, false);
  assert.equal(pickPreset(picked, "unknown", DEFAULT_PRESETS).pick, OWN_SERVER);
});

test("pickPreset: « Your own server » is self-hosted; it keeps what was typed, but empties what a preset filled", () => {
  const typed = { ...NEW_PROVIDER, draft: { ...EMPTY_PROVIDER, label: "Gateway lab", id: "gateway-lab" } };
  const own = pickPreset(typed, OWN_SERVER, DEFAULT_PRESETS);
  assert.equal(own.pick, OWN_SERVER);
  assert.deepEqual(own.draft, { ...typed.draft, privacy: "self_hosted" });
  const fromPreset = pickPreset(pickPreset(typed, "Google AI Studio", DEFAULT_PRESETS), OWN_SERVER, DEFAULT_PRESETS);
  assert.deepEqual(fromPreset.draft, { ...EMPTY_PROVIDER, privacy: "self_hosted" });
  assert.equal(pickPreset({ ...own, confirmed: true }, OWN_SERVER, DEFAULT_PRESETS).confirmed, false);
});

test("idNote: the rule while the id is empty, the prefix it gives its models once valid, else its refusal", () => {
  assert.deepEqual(idNote("", null), { kind: "rule" });
  assert.deepEqual(idNote("gateway-lab", null), { kind: "prefix", id: "gateway-lab" });
  assert.deepEqual(idNote("gateway_lab", "lowercase"), { kind: "refusal", why: "lowercase" });
});

test("testReading: running while it fetches; ok turns slow past SLOW_MS; a failed read is unreachable; else idle", () => {
  const answer = { ...SERVED, status: "ok" as const, latency_ms: 42 };
  const n = SERVED.served.length;
  const idle = { error: null, isFetching: false };
  assert.deepEqual(testReading(idle), { kind: "idle" });
  assert.deepEqual(testReading({ ...idle, data: answer, isFetching: true }), { kind: "testing" });
  assert.deepEqual(testReading({ ...idle, data: answer }), { kind: "ok", served: n, ms: 42 });
  assert.equal(testReading({ ...idle, data: { ...answer, latency_ms: SLOW_MS } }).kind, "ok");
  assert.deepEqual(testReading({ ...idle, data: { ...answer, latency_ms: 2100 } }), { kind: "slow", served: n, ms: 2100 });
  assert.deepEqual(testReading({ ...idle, data: { ...answer, latency_ms: null } }), { kind: "ok", served: n, ms: 0 });
  for (const status of ["refused", "unreachable", "not_openai"] as const)
    assert.deepEqual(testReading({ ...idle, data: { ...answer, status } }), { kind: status });
  assert.deepEqual(testReading({ ...idle, error: new Error("502") }), { kind: "unreachable" });
});

test("checkNewProvider: empty fields hold « Add » back in order; a typed field says what is wrong; « None » needs no key", () => {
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
  // « Your own server » with the URL and key still empty: those two, then the confirmation
  const own = pickPreset({ ...NEW_PROVIDER, draft: { ...EMPTY_PROVIDER, label: "Lab", id: "lab" } }, OWN_SERVER, DEFAULT_PRESETS);
  assert.deepEqual(checkNewProvider(own, false).missing, ["baseUrl", "key", "confirm"]);
  assert.deepEqual(checkNewProvider({ ...own, confirmed: true }, false).missing, ["baseUrl", "key"]);
});

test("checkNewProvider: a wrong id's refusal suggests the id the name gives; the fixed example only without a name", () => {
  const own = pickPreset({ ...NEW_PROVIDER, draft: { ...EMPTY_PROVIDER, label: "Gateway lab", id: "gateway_lab" } }, OWN_SERVER, DEFAULT_PRESETS);
  assert.match(checkNewProvider(own, true).id ?? "", /inner dashes only \(gateway-lab\)$/);
  const unnamed = { ...own, draft: { ...own.draft, label: "  " } };
  assert.match(checkNewProvider(unnamed, true).id ?? "", /inner dashes only \(google-ai-studio\)$/);
});

test("idFromName: lowercase, other runs as one dash, accents dropped, at most 16 characters, no dash at the ends", () => {
  assert.equal(idFromName("Gateway lab"), "gateway-lab");
  assert.equal(idFromName("  Mon Serveur Été! "), "mon-serveur-ete");
  assert.equal(idFromName("A very long provider name"), "a-very-long-prov");
  assert.equal(idFromName("Lab 2 — GPU box"), "lab-2-gpu-box");
  assert.equal(idFromName("abcdefghijklmno-pq"), "abcdefghijklmno");
  assert.equal(idFromName("!!!"), "");
});

test("filterModels: one provider (all when empty), and a query in the id, label or provider, any case", () => {
  assert.equal(filterModels(MODELS, NO_FILTER).length, 4);
  assert.deepEqual(filterModels(MODELS, { query: "", provider: "local" }).map((m) => m.id), ["local/alpha-local"]);
  assert.equal(filterModels(MODELS, { query: "", provider: "gx" }).length, 3);
  assert.deepEqual(filterModels(MODELS, { query: "BETA", provider: "" }).map((m) => m.id), ["gx/beta-7b"]);
  assert.deepEqual(filterModels(MODELS, { query: "alpha", provider: "" }).map((m) => m.id), ["local/alpha-local"]);
  assert.deepEqual(filterModels(MODELS, { query: "gateway", provider: "gx" }).length, 3);
  assert.deepEqual(filterModels(MODELS, { query: "alpha", provider: "gx" }), []);
  assert.deepEqual(filterModels(MODELS, { query: "", provider: "unknown" }), []);
});

test("filterModels: a verification state (any when empty or left out), with the provider and the query; isFiltered says when to offer « Clear »", () => {
  const ids = (f: Parameters<typeof filterModels>[1]) => filterModels(MODELS, f).map((m) => m.id);
  assert.deepEqual(ids({ query: "", provider: "", state: "passed" }), ["gx/beta-7b"]);
  assert.deepEqual(ids({ query: "", provider: "", state: "failed" }), ["gx/gamma-2b"]);
  assert.deepEqual(ids({ query: "", provider: "", state: "never" }), ["gx/delta-1b", "local/alpha-local"]);
  assert.deepEqual(ids({ query: "", provider: "gx", state: "never" }), ["gx/delta-1b"]);
  assert.deepEqual(ids({ query: "alpha", provider: "", state: "passed" }), []);
  assert.equal(ids({ query: "", provider: "", state: "" }).length, 4);
  assert.equal(isFiltered(NO_FILTER), false);
  assert.equal(isFiltered({ query: "  ", provider: "" }), false);
  assert.equal(isFiltered({ query: "a", provider: "" }), true);
  assert.equal(isFiltered({ query: "", provider: "gx" }), true);
  assert.equal(isFiltered({ query: "", provider: "", state: "failed" }), true);
});

test("failedSteps: what the last verification did not pass; nothing when never verified", () => {
  assert.deepEqual(failedSteps(MODELS[1]), ["tool_call", "tool_loop"]);
  assert.deepEqual(failedSteps(MODELS[0]), []);
  assert.deepEqual(failedSteps(MODELS[3]), []);
});

test("keyParams: limits in short tokens, each parameter sent with a call as text, the usual ones by a short name", () => {
  const set = keyParams({ context: 32768, max_output: 8192, params: { temperature: 0.2, stop: "END" } });
  assert.deepEqual(set, {
    context: "32k",
    maxOutput: "8k",
    params: [
      ["temp", "0.2"],
      ["stop", "END"],
    ],
  });
  assert.equal(usesDefaults(set), false);
  const none = keyParams({ context: null, max_output: null, params: {} });
  assert.deepEqual(none, { context: null, maxOutput: null, params: [] });
  assert.equal(usesDefaults(none), true); // nothing set: the row says « defaults »
  assert.equal(usesDefaults(keyParams({ context: 4096, max_output: null, params: {} })), false);
});

test("readStatus: the answer first, a failed read is unreachable, checking while it runs, else nothing", () => {
  assert.equal(readStatus({ data: { status: "ok" }, error: null, isFetching: true }), "ok"); // « Test » again: the last answer stays
  assert.equal(readStatus({ data: undefined, error: new Error("502"), isFetching: false }), "unreachable");
  assert.equal(readStatus({ data: undefined, error: null, isFetching: true }), "checking");
  assert.equal(readStatus({ data: undefined, error: null, isFetching: false }), null);
});

test("usedByIndex: catalog id to the graphs assigned it, each name once; an empty model is no one's", () => {
  const index = usedByIndex([
    { name: "Chat", model: "gx/beta-7b" },
    { name: "Stories", model: "gx/beta-7b" },
    { name: "Chat", model: "gx/beta-7b" },
    { name: "Analysis", model: "local/alpha-local" },
    { name: "Lab", model: "" },
  ]);
  assert.deepEqual(index.get("gx/beta-7b"), ["Chat", "Stories"]);
  assert.deepEqual(index.get("local/alpha-local"), ["Analysis"]);
  assert.equal(index.get("gx/gamma-2b"), undefined);
  assert.equal(index.size, 2);
});

test("servedState: served or not at the last ok « Test »; nothing when not read or not ok", () => {
  assert.equal(servedState("beta-7b", SERVED), "served");
  assert.equal(servedState("gamma-2b", SERVED), "not_served");
  assert.equal(servedState("beta-7b", undefined), null);
  assert.equal(servedState("beta-7b", { ...SERVED, status: "unreachable" }), null);
});

test("addTarget: the provider asked when enabled, else the first enabled, else none", () => {
  const off = { ...GATEWAY, id: "off", enabled: false };
  assert.equal(addTarget([LOCAL, GATEWAY], "gx"), "gx");
  assert.equal(addTarget([LOCAL, GATEWAY]), "local");
  assert.equal(addTarget([off, GATEWAY], "off"), "gx");
  assert.equal(addTarget([off]), "");
});

test("addTab: the PO's choice wins; a provider that cannot list its models opens on « Type it »", () => {
  assert.equal(addTab(null, "listed"), "provider");
  assert.equal(addTab(null, "pending"), "provider");
  assert.equal(addTab(null, "failed"), "type");
  assert.equal(addTab("provider", "failed"), "provider");
  assert.equal(addTab("type", "listed"), "type");
});

test("typedIds: one per line or comma, trimmed, once each; the catalog's set apart", () => {
  assert.deepEqual(typedIds(" zeta-9b\nbeta-7b, google/gemma-3\n\nzeta-9b ", new Set(["beta-7b"])), {
    fresh: ["zeta-9b", "google/gemma-3"],
    already: ["beta-7b"],
  });
  assert.deepEqual(typedIds("  ", new Set()), { fresh: [], already: [] });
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

test("pickerRows: the default first, the models it may take, the refused last; « current » on what it runs on", () => {
  const blocked = { "gx/gamma-2b": "did not pass a tool call" };
  const choices = { providers: [BOX, GX], current: { provider: "gx", model: null }, defaultLabel: "Box" };
  const rows = pickerRows(choices, blocked, MODELS);
  assert.deepEqual(
    rows.map((r) => [r.key, r.current, r.why !== null]),
    [
      ["default", false, false],
      ["local/alpha-local", false, false],
      ["gx/beta-7b", true, false],
      ["gx/gamma-2b", false, true],
    ],
  );
  assert.deepEqual(rows[2].choice, { provider: "gx", model: null }); // a provider's default is sent as its default
  assert.deepEqual(rows[3].choice, { provider: "gx", model: "gamma-2b" });
  // following the environment default: its row is the current one
  assert.equal(pickerRows({ ...choices, current: null }, blocked, MODELS).find((r) => r.current)?.key, "default");
  // a search keeps the matching models, by id or provider, and drops the default row
  assert.deepEqual(pickerRows(choices, blocked, MODELS, "GAMMA").map((r) => r.key), ["gx/gamma-2b"]);
  assert.deepEqual(pickerRows(choices, blocked, MODELS, "box").map((r) => r.key), ["local/alpha-local"]);
  // a graph on one provider alone: no default row
  assert.equal(pickerRows({ ...choices, defaultLabel: null }, blocked, MODELS)[0].key, "local/alpha-local");
});

// ── a model's window and quirks ──────────────────────────────────────────────────────────────────────

test("the window's source: the provider's reading, the PO's own, or unknown; a number typed becomes the PO's", () => {
  const read = { context: 32768, context_source: "provider" as const };
  assert.equal(windowSource(read), "provider");
  assert.equal(windowSource(read, 32768), "provider"); // the same number: still the provider's
  assert.equal(windowSource(read, 16384), "po"); // typed: the PO's once saved
  assert.equal(windowSource(read, null), "unknown"); // emptied: read again at the next « Test »
  assert.equal(windowSource({ context: 32768, context_source: "po" }), "po");
  assert.equal(windowSource({ context: null, context_source: null }), "unknown");
});

test("an unknown window is flagged on an enabled chat model only", () => {
  assert.equal(unknownWindow({ context: null, enabled: true }), true);
  assert.equal(unknownWindow({ context: 8192, enabled: true }), false);
  assert.equal(unknownWindow({ context: null, enabled: false }), false); // a disabled model cannot refuse a turn
});

test("the assignments warn a graph that fits its window when its model's is unknown, never before the catalog is read", () => {
  const catalog = [
    { id: "local/alpha-local", context: null },
    { id: "gx/beta-7b", context: 32768 },
  ];
  assert.equal(windowWarning({ window: true }, "local/alpha-local", catalog), true);
  assert.equal(windowWarning({ window: true }, "gx/beta-7b", catalog), false);
  assert.equal(windowWarning({ window: true }, "gx/not-in-catalog", catalog), true); // no catalog entry: no window
  assert.equal(windowWarning({ window: false }, "local/alpha-local", catalog), false); // it does not fit its calls
  assert.equal(windowWarning({}, "local/alpha-local", catalog), false); // an API older than the window need
  assert.equal(windowWarning({ window: true }, "local/alpha-local", undefined), false); // not read yet
});

test("the quirk boxes: the registry's in its order with their help, then the model's own it does not list", () => {
  const known = [
    { name: "strip_thought", stage: "stream", help: "removes a thought block" },
    { name: "recover_tool_calls", stage: "answer", help: "reads a tool call written as text" },
  ];
  assert.deepEqual(quirkRows(known, ["recover_tool_calls"]), [
    { name: "strip_thought", help: "removes a thought block" },
    { name: "recover_tool_calls", help: "reads a tool call written as text" },
  ]);
  assert.deepEqual(quirkRows(known, ["retired_quirk"]).at(-1), { name: "retired_quirk", help: null });
  // before the list loads: the model's own, so a quirk set on it is never hidden
  assert.deepEqual(quirkRows(undefined, ["recover_tool_calls"]), [{ name: "recover_tool_calls", help: null }]);
  assert.deepEqual(quirkRows(undefined, []), []);
});
