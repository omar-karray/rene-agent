/**
 * What the kit's pages show, computed in plain functions (ADR-121): a fold's or a tick's toggle, a provider card's
 * state, « Add a provider »'s presets and checks, the catalog filtered by provider and query, a model's key
 * parameters, its window (unknown, or where it came from), its quirk boxes, where it is used and whether its provider
 * serves it now, « Add models »'s provider, tab and typed ids, a provider's served ids against the catalog, and the
 * rows of the assignment picker and its window warning. No DOM, no network: `node --test` covers them.
 */
import type { CatalogModel, CatalogProvider, Connection, ConnectionStatus, ProbeStep, Quirk, QuirkInfo, ServedId } from "./api";
import {
  baseUrlRefusal,
  blockedReason,
  catalogId,
  EMPTY_PROVIDER,
  envNameRefusal,
  formatTokens,
  idFromName,
  providerIdRefusal,
  type ProviderDraft,
  type ProviderPreset,
} from "./catalog";

export const PROBE_STEPS: readonly ProbeStep[] = ["tool_call", "tool_loop", "json_schema"];

/** `set` with `id` flipped: added when absent, removed when present (a folded card, a ticked id). */
export function toggled(set: ReadonlySet<string>, id: string): Set<string> {
  const next = new Set(set);
  if (!next.delete(id)) next.add(id);
  return next;
}

// ── a provider's card ────────────────────────────────────────────────────────────────────────────────

/** The dot of a provider's card: what the PO reads before unfolding it. `idle`: not tested this session. */
export type CardTone = "ok" | "degraded" | "down" | "idle" | "off";

/** A provider's connection in a word: answered its last read, being read, not read yet, failing, or disabled. */
export type ConnectionState = "connected" | "checking" | "not_tested" | "failing" | "disabled";

/** What a page knows of a provider's connection: its status, « checking » while the first read runs, or nothing. */
export type ReadStatus = ConnectionStatus | "checking" | null;

/**
 * The status of one connection read, from its query: the answer when there is one; `unreachable` when the read
 * itself failed (the API did not answer: the PO cannot use the provider either); `checking` while it runs.
 */
export function readStatus(q: { data?: { status: ConnectionStatus }; error: unknown; isFetching: boolean }): ReadStatus {
  if (q.data) return q.data.status;
  if (q.error) return "unreachable";
  return q.isFetching ? "checking" : null;
}

/** A card's state: its dot, its word, and its key when it matters (a cloud provider's, or one that is set). */
export type CardState = { tone: CardTone; state: ConnectionState; key: "set" | "none" | null };

const CONNECTION_TONE: Record<ConnectionStatus, CardTone> = {
  ok: "ok",
  not_openai: "degraded",
  refused: "down",
  unreachable: "down",
};

/**
 * A provider's card state. Disabled first; failing when the API says it cannot run (its refusal) or its last read
 * did not answer ok; connected when it did; checking while the first read runs; else not tested. Its key is named
 * when set, or when a cloud provider has none (a self-hosted server without a key is normal, so nothing is said).
 */
export function cardState(
  provider: Pick<CatalogProvider, "enabled" | "key" | "refusal" | "masked">,
  connection: ReadStatus = null,
): CardState {
  const key = provider.key.set ? "set" : provider.masked ? "none" : null;
  if (!provider.enabled) return { tone: "off", state: "disabled", key };
  if (provider.refusal) return { tone: "down", state: "failing", key };
  if (connection === null) return { tone: "idle", state: "not_tested", key };
  if (connection === "checking") return { tone: "idle", state: "checking", key };
  return { tone: CONNECTION_TONE[connection], state: connection === "ok" ? "connected" : "failing", key };
}

// ── « Add a provider » ───────────────────────────────────────────────────────────────────────────────

export type KeyMode = "key" | "env" | "none";

/** « Your own server »'s card: any OpenAI-compatible server the admin runs (self-hosted). */
export const OWN_SERVER = "";

/** The modal's values but the key itself (a key never sits in shared state longer than its field). `pick`: the card
 * chosen, a preset's name or `OWN_SERVER`; null until one is. */
export type NewProvider = { pick: string | null; draft: ProviderDraft; keyMode: KeyMode; keyEnv: string; confirmed: boolean };
export const NEW_PROVIDER: NewProvider = { pick: null, draft: EMPTY_PROVIDER, keyMode: "key", keyEnv: "", confirmed: false };

/**
 * A card picked. A preset fills the form. « Your own server » makes it self-hosted and keeps what was typed, unless
 * a preset had filled it (its values go). The key's mode is kept; the confirmation is asked again.
 */
export function pickPreset(form: NewProvider, pick: string, presets: readonly ProviderPreset[]): NewProvider {
  const preset = presets.find((p) => p.name === pick);
  if (preset) return { ...form, pick, draft: preset.draft, confirmed: false };
  const fromPreset = form.pick !== null && form.pick !== OWN_SERVER;
  const draft = fromPreset ? EMPTY_PROVIDER : form.draft;
  return { ...form, pick: OWN_SERVER, draft: { ...draft, privacy: "self_hosted" }, confirmed: false };
}

/** What the id's note says: its rule while empty, the prefix it gives its models once valid, else its refusal. */
export type IdNote = { kind: "rule" } | { kind: "prefix"; id: string } | { kind: "refusal"; why: string };

export function idNote(id: string, refusal: string | null): IdNote {
  if (id === "") return { kind: "rule" };
  return refusal ? { kind: "refusal", why: refusal } : { kind: "prefix", id };
}

/** A required field still empty, named in « Add provider »'s hint line. */
export type MissingField = "label" | "id" | "baseUrl" | "key" | "keyEnv" | "confirm";

/** What « Add provider » waits for: a typed field's refusal (shown under it), the fields still empty, whether it can go. */
export type NewProviderCheck = {
  id: string | null;
  baseUrl: string | null;
  keyEnv: string | null;
  missing: MissingField[];
  ready: boolean;
};

/**
 * The form checked as the admin types: a field says what is wrong once something is typed in it; an empty required
 * field only holds « Add provider » back. « Type it » needs a key; « None » is the explicit choice of a server without one.
 */
export function checkNewProvider(form: NewProvider, keyTyped: boolean): NewProviderCheck {
  const { draft } = form;
  const id = draft.id === "" ? null : providerIdRefusal(draft.id, idFromName(draft.label));
  const baseUrl = draft.base_url.trim() === "" ? null : baseUrlRefusal(draft.base_url);
  const keyEnv = form.keyMode === "env" ? envNameRefusal(form.keyEnv) : null;
  const wanted: [MissingField, boolean][] = [
    ["label", draft.label.trim() === ""],
    ["id", draft.id === ""],
    ["baseUrl", draft.base_url.trim() === ""],
    ["key", form.keyMode === "key" && !keyTyped],
    ["keyEnv", form.keyMode === "env" && form.keyEnv === ""],
    ["confirm", draft.privacy === "self_hosted" && !form.confirmed],
  ];
  const missing = wanted.filter(([, empty]) => empty).map(([field]) => field);
  return { id, baseUrl, keyEnv, missing, ready: missing.length === 0 && !id && !baseUrl && !keyEnv };
}

/** Over this, a server that answered ok is « slow » on the test line. */
export const SLOW_MS = 1000;

/** The test line's reading of a connection test: not run, running, or what the server answered. */
export type TestReading =
  | { kind: "idle" }
  | { kind: "testing" }
  | { kind: "ok" | "slow"; served: number; ms: number }
  | { kind: "refused" | "unreachable" | "not_openai" };

/**
 * A connection test's query read for the test line: running while it fetches, else its answer (ok turns slow past
 * `SLOW_MS`), `unreachable` when the read itself failed, idle when it never ran.
 */
export function testReading(q: { data?: Connection; error: unknown; isFetching: boolean }): TestReading {
  if (q.isFetching) return { kind: "testing" };
  if (q.data) {
    const { status, latency_ms, served } = q.data;
    if (status !== "ok") return { kind: status };
    const ms = latency_ms ?? 0;
    return { kind: ms > SLOW_MS ? "slow" : "ok", served: served.length, ms };
  }
  return q.error ? { kind: "unreachable" } : { kind: "idle" };
}

// ── the catalog ──────────────────────────────────────────────────────────────────────────────────────

/** A verification state the Models page filters on ("": any). */
export type StateFilter = "" | CatalogModel["status"];

/**
 * The Models page's filter: a query, one provider ("": all), which a provider card's link sets in the URL, and one
 * verification state ("": any; `state` may be left out).
 */
export type CatalogFilter = { query: string; provider: string; state?: StateFilter };
export const NO_FILTER: CatalogFilter = { query: "", provider: "", state: "" };

/** Whether a filter keeps everything (no query, provider or state): the page offers « Clear » otherwise. */
export function isFiltered(filter: CatalogFilter): boolean {
  return filter.query.trim() !== "" || filter.provider !== "" || (filter.state ?? "") !== "";
}

/** The models the filter keeps: its provider, its state, and the query in the id, label or provider (any case). */
export function filterModels(models: readonly CatalogModel[], filter: CatalogFilter): CatalogModel[] {
  const query = filter.query.trim().toLowerCase();
  const state = filter.state ?? "";
  return models.filter(
    (m) =>
      (filter.provider === "" || m.provider_id === filter.provider) &&
      (state === "" || m.status === state) &&
      (query === "" || [m.id, m.label, m.provider_label].some((text) => text.toLowerCase().includes(query))),
  );
}

/** The probe steps a model did not pass at its last verification (none when never verified). */
export function failedSteps(model: Pick<CatalogModel, "status" | "passed">): ProbeStep[] {
  if (model.status === "never") return [];
  return PROBE_STEPS.filter((s) => !model.passed.includes(s));
}

/** A model's key parameters as its row shows them: its limits in short tokens, then each parameter sent with a call. */
export type KeyParams = { context: string | null; maxOutput: string | null; params: [string, string][] };

/** The usual call parameters by their short names in a row; any other keeps its own name. */
const SHORT_PARAM: Record<string, string> = { temperature: "temp", max_tokens: "max", presence_penalty: "presence", frequency_penalty: "frequency" };

export function keyParams(model: Pick<CatalogModel, "context" | "max_output" | "params">): KeyParams {
  return {
    context: model.context === null ? null : formatTokens(model.context),
    maxOutput: model.max_output === null ? null : formatTokens(model.max_output),
    params: Object.entries(model.params).map(([name, value]) => [
      SHORT_PARAM[name] ?? name,
      typeof value === "string" ? value : JSON.stringify(value),
    ]),
  };
}

/** Whether a row has nothing of its own set: then the provider's defaults apply, and the row says so. */
export function usesDefaults(k: KeyParams): boolean {
  return k.context === null && k.maxOutput === null && k.params.length === 0;
}

// ── a model's window and quirks ──────────────────────────────────────────────────────────────────────

/** Where a model's window comes from: its provider's reading, the PO's own value, or nowhere yet (unknown). */
export type WindowSource = "provider" | "po" | "unknown";

/**
 * Where the window comes from, as the model editor says it under the field. `typed`: the number in the field (null
 * when empty); while it differs from the stored window, it is the PO's once saved (empty: unknown, read again from the
 * provider at its next « Test »).
 */
export function windowSource(model: Pick<CatalogModel, "context" | "context_source">, typed?: number | null): WindowSource {
  if (typed !== undefined && typed !== model.context) return typed === null ? "unknown" : "po";
  if (model.context === null) return "unknown";
  return model.context_source === "provider" ? "provider" : "po";
}

/** Whether a chat model may run with no window known: the host then assumes its default, which may be too small. */
export function unknownWindow(model: Pick<CatalogModel, "context" | "enabled">): boolean {
  return model.enabled && model.context === null;
}

/**
 * Whether the assignments page warns on a graph: it fits each call in its model's window (`window`, from the API's
 * needs) and the model it runs on has none known, or is not in the catalog. Nothing while the catalog is not read.
 */
export function windowWarning(
  graph: { window?: boolean },
  modelId: string | undefined,
  catalog: readonly Pick<CatalogModel, "id" | "context">[] | undefined,
): boolean {
  if (!graph.window || !modelId || catalog === undefined) return false;
  const model = catalog.find((m) => m.id === modelId);
  return model === undefined || model.context === null;
}

/** One quirk box of the model editor: its name and help line (null: a quirk the registry's list does not hold). */
export type QuirkRow = { name: Quirk; help: string | null };

/**
 * The model editor's quirk boxes: the API registry's, in its order, with their help; then any quirk of the model's own
 * the list does not hold, by name. Before the list loads (or when it cannot), the model's own alone, so a quirk set on
 * it is never hidden.
 */
export function quirkRows(known: readonly QuirkInfo[] | undefined, own: readonly Quirk[]): QuirkRow[] {
  const listed: QuirkRow[] = (known ?? []).map((q) => ({ name: q.name, help: q.help }));
  const names = new Set(listed.map((q) => q.name));
  return [...listed, ...own.filter((q) => !names.has(q)).map((name) => ({ name, help: null }))];
}

/** Where each catalog model is used: catalog id → the names of the graphs assigned it, in the order given. */
export function usedByIndex(assigned: readonly { name: string; model: string }[]): Map<string, string[]> {
  const index = new Map<string, string[]>();
  for (const { name, model } of assigned) {
    if (model === "") continue;
    const names = index.get(model);
    if (names) {
      if (!names.includes(name)) names.push(name);
    } else index.set(model, [name]);
  }
  return index;
}

export type Served = "served" | "not_served";

/** Whether the provider served this id at its last « Test »; null when not read, or when it did not answer ok. */
export function servedState(servedId: string, connection: Connection | undefined): Served | null {
  if (!connection || connection.status !== "ok") return null;
  return connection.served.some((s) => s.id === servedId) ? "served" : "not_served";
}

// ── « Add models » ───────────────────────────────────────────────────────────────────────────────────

/** The provider « Add models » opens on: the one asked when it is enabled, else the first enabled one, else none. */
export function addTarget(providers: readonly Pick<CatalogProvider, "id" | "enabled">[], preferred = ""): string {
  const enabled = providers.filter((p) => p.enabled);
  return (enabled.find((p) => p.id === preferred) ?? enabled[0])?.id ?? "";
}

export type AddTab = "provider" | "type";
/** What reading a provider's models gave: its list, a failure (an error, or not an ok answer), or nothing yet. */
export type Listing = "listed" | "failed" | "pending";

/** The tab shown: the one the PO chose, else « Type it » for a provider that cannot list its models, else its list. */
export function addTab(chosen: AddTab | null, listing: Listing): AddTab {
  return chosen ?? (listing === "failed" ? "type" : "provider");
}

/** The ids typed in « Type it », one per line (or comma), trimmed, once each: the new ones and those already in the catalog. */
export function typedIds(text: string, inCatalog: ReadonlySet<string>): { fresh: string[]; already: string[] } {
  const ids = [...new Set(text.split(/[\n,]+/).map((s) => s.trim()).filter(Boolean))];
  return { fresh: ids.filter((id) => !inCatalog.has(id)), already: ids.filter((id) => inCatalog.has(id)) };
}

export type ServedCounts = { served: number; inCatalog: number; added: number };

/** The served ids the search keeps (any case), the ones already in the catalog first. */
export function servedRows(served: readonly ServedId[], query: string): ServedId[] {
  const q = query.trim().toLowerCase();
  const kept = served.filter((s) => q === "" || s.id.toLowerCase().includes(q));
  return [...kept.filter((s) => s.in_catalog), ...kept.filter((s) => !s.in_catalog)];
}

/** How many ids the provider serves, how many are in the catalog, how many could be added. */
export function servedCounts(served: readonly ServedId[]): ServedCounts {
  const inCatalog = served.filter((s) => s.in_catalog).length;
  return { served: served.length, inCatalog, added: served.length - inCatalog };
}

/** The ids « Select all » ticks or unticks: the shown ones not yet in the catalog. */
export function selectable(rows: readonly ServedId[]): string[] {
  return rows.filter((s) => !s.in_catalog).map((s) => s.id);
}

/** « Select all » on the shown rows: all ticked → none of them; else all of them, the others kept. */
export function toggleAll(picked: ReadonlySet<string>, rows: readonly ServedId[]): Set<string> {
  const ids = selectable(rows);
  const next = new Set(picked);
  const all = ids.length > 0 && ids.every((id) => picked.has(id));
  for (const id of ids) {
    if (all) next.delete(id);
    else next.add(id);
  }
  return next;
}

// ── the assignment picker ────────────────────────────────────────────────────────────────────────────

/** A provider a graph may run on, as the host lists it: its models, its default, why it cannot run now. */
export type ProviderOption = {
  provider: string;
  label: string;
  /** Its default model ("" when unset). */
  model: string;
  models: string[];
  refusal: string | null;
};

/** One model a graph may be given: selectable or greyed with the guard's reason, its verification beside it. */
export type ModelOption = {
  model: string;
  isDefault: boolean;
  /** Why the graph cannot take it (the guard: never verified, failed its needs, disabled), or null. */
  why: string | null;
  /** Its catalog verification; null: not in the catalog the page read. */
  status: CatalogModel["status"] | null;
};

/** A provider's models for one graph: every one listed, the guard's refusals greyed with their reason. */
export function modelOptions(
  provider: ProviderOption,
  blocked: Readonly<Record<string, string>> | undefined,
  catalog: readonly Pick<CatalogModel, "id" | "status">[] = [],
): ModelOption[] {
  const models = provider.models.length > 0 ? provider.models : [provider.model].filter(Boolean);
  const status = new Map(catalog.map((m) => [m.id, m.status]));
  return models.map((model) => ({
    model,
    isDefault: model === provider.model,
    why: provider.refusal ?? blockedReason(blocked, provider.provider, model),
    status: status.get(catalogId(provider.provider, model)) ?? null,
  }));
}

/** A graph's choice: a provider and one of its models (null: its default); null as a whole: the environment default. */
export type Choice = { provider: string; model: string | null } | null;

/** Whether `next` changes what the graph runs on now (`current`): a provider's default named or not is the same. */
export function changes(current: Choice, next: Choice, providers: readonly ProviderOption[]): boolean {
  const resolve = (c: Choice) => {
    if (c === null) return "default";
    const fallback = providers.find((p) => p.provider === c.provider)?.model ?? "";
    return `${c.provider}/${c.model ?? fallback}`;
  };
  return resolve(current) !== resolve(next);
}

/** One row of the picker: a model of a provider (or the environment default), what choosing it sends, its marks. */
export type PickerRow = ModelOption & {
  key: string;
  choice: Choice;
  provider: string;
  providerLabel: string;
  /** What the graph runs on now. */
  current: boolean;
};

/** The environment default's row key (a catalog id always holds a slash). */
export const DEFAULT_ROW = "default";

/**
 * The picker's rows for one graph: the environment default first (when the graph may follow it and nothing is
 * searched), then every model the graph may take, then the ones the guard refuses, greyed with their reason. The
 * search keeps a model whose id or provider holds it (any case). The row of what it runs on now is marked current.
 */
export function pickerRows(
  choices: { providers: readonly ProviderOption[]; current: Choice; defaultLabel: string | null },
  blocked: Readonly<Record<string, string>> | undefined,
  catalog: readonly Pick<CatalogModel, "id" | "status">[],
  query = "",
): PickerRow[] {
  const { providers, current, defaultLabel } = choices;
  const q = query.trim().toLowerCase();
  const rows: PickerRow[] = providers.flatMap((p) =>
    modelOptions(p, blocked, catalog).map((o) => {
      const choice = { provider: p.provider, model: o.isDefault ? null : o.model };
      return {
        ...o,
        key: catalogId(p.provider, o.model),
        choice,
        provider: p.provider,
        providerLabel: p.label,
        current: !changes(current, choice, providers),
      };
    }),
  );
  const kept = rows.filter((r) => q === "" || r.model.toLowerCase().includes(q) || r.providerLabel.toLowerCase().includes(q));
  const ordered = [...kept.filter((r) => r.why === null), ...kept.filter((r) => r.why !== null)];
  if (defaultLabel === null || q !== "") return ordered;
  const fallback: PickerRow = {
    key: DEFAULT_ROW,
    choice: null,
    provider: "",
    providerLabel: defaultLabel,
    model: "",
    isDefault: false,
    why: null,
    status: null,
    current: current === null,
  };
  return [fallback, ...ordered];
}
