/**
 * What the kit's pages show, computed in plain functions (ADR-121): a fold's or a tick's toggle, a provider card's
 * status line, « Add a provider »'s presets and checks, the catalog filtered and grouped by provider, a verification in a word and its reason, a provider's
 * served ids against the catalog, and a graph's model options in the assignment modal. No DOM, no network: `node
 * --test` covers them.
 */
import type { CatalogModel, CatalogProvider, ConnectionStatus, ProbeStep, ServedId } from "./api";
import {
  baseUrlRefusal,
  blockedReason,
  catalogId,
  EMPTY_PROVIDER,
  envNameRefusal,
  providerIdRefusal,
  type ProviderDraft,
  type ProviderPreset,
} from "./catalog";

export const PROBE_STEPS: readonly ProbeStep[] = ["tool_call", "tool_loop", "json_schema"];

/** `set` with `id` flipped: added when absent, removed when present (a folded section, a ticked id). */
export function toggled(set: ReadonlySet<string>, id: string): Set<string> {
  const next = new Set(set);
  if (!next.delete(id)) next.add(id);
  return next;
}

// ── a provider's card ────────────────────────────────────────────────────────────────────────────────

/** The dot of a provider's card, folded or not: what the PO reads before unfolding it. */
export type CardTone = "ok" | "degraded" | "down" | "off";

const CONNECTION_TONE: Record<ConnectionStatus, CardTone> = {
  ok: "ok",
  not_openai: "degraded",
  refused: "down",
  unreachable: "down",
};

/** A provider's status line: enabled or not, its key set or not, its last « Test connection » when known. */
export type CardStatus = { tone: CardTone; enabled: boolean; keySet: boolean; connection: ConnectionStatus | null };

/**
 * The status line of a provider's card. Its dot: off when disabled; down when the API says it cannot run (its
 * refusal); else the last connection's tone when one was tested this session; else ok.
 */
export function cardStatus(
  provider: Pick<CatalogProvider, "enabled" | "key" | "refusal">,
  connection: ConnectionStatus | null = null,
): CardStatus {
  const tone: CardTone = !provider.enabled
    ? "off"
    : provider.refusal
      ? "down"
      : connection
        ? CONNECTION_TONE[connection]
        : "ok";
  return { tone, enabled: provider.enabled, keySet: provider.key.set, connection };
}

// ── « Add a provider » ───────────────────────────────────────────────────────────────────────────────

export type KeyMode = "key" | "env" | "none";
/** The « Custom » tile: no preset, the form empty. */
export const CUSTOM = "";

/** The dialog's values but the key itself (a key never sits in shared state longer than its field). */
export type NewProvider = { pick: string; draft: ProviderDraft; keyMode: KeyMode; keyEnv: string; confirmed: boolean };
export const NEW_PROVIDER: NewProvider = { pick: CUSTOM, draft: EMPTY_PROVIDER, keyMode: "key", keyEnv: "", confirmed: false };

/** A tile picked: its preset fills the form (« Custom » empties it); the key's mode is kept, the confirmation asked again. */
export function pickPreset(form: NewProvider, pick: string, presets: readonly ProviderPreset[]): NewProvider {
  const preset = presets.find((p) => p.name === pick);
  return { ...form, pick: preset ? pick : CUSTOM, draft: preset?.draft ?? EMPTY_PROVIDER, confirmed: false };
}

/** A required field still empty, named in « Add »'s hint. */
export type MissingField = "label" | "id" | "baseUrl" | "key" | "keyEnv" | "confirm";

/** What « Add » waits for: a typed field's refusal (shown under it), the fields still empty, whether it can go. */
export type NewProviderCheck = {
  id: string | null;
  baseUrl: string | null;
  keyEnv: string | null;
  missing: MissingField[];
  ready: boolean;
};

/**
 * The dialog checked as the admin types: a field says what is wrong once something is typed in it; an empty required
 * field only holds « Add » back. « Type it » needs a key; « None » is the explicit choice of a server without one.
 */
export function checkNewProvider(form: NewProvider, keyTyped: boolean): NewProviderCheck {
  const { draft } = form;
  const id = draft.id === "" ? null : providerIdRefusal(draft.id);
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

// ── the catalog ──────────────────────────────────────────────────────────────────────────────────────

export type VerificationFilter = "all" | CatalogModel["status"];
export type CatalogFilter = { query: string; status: VerificationFilter };
export const NO_FILTER: CatalogFilter = { query: "", status: "all" };

/** The models the filter keeps: the query in the id, label or provider (any case), and the verification state. */
export function filterModels(models: readonly CatalogModel[], filter: CatalogFilter): CatalogModel[] {
  const query = filter.query.trim().toLowerCase();
  return models.filter(
    (m) =>
      (filter.status === "all" || m.status === filter.status) &&
      (query === "" || [m.id, m.label, m.provider_label].some((text) => text.toLowerCase().includes(query))),
  );
}

/** A provider's group of the catalog: its header's facts and its models. */
export type CatalogGroup = {
  provider: string;
  label: string;
  masked: boolean;
  /** Its key is set (sealed or in `.env`); null: the providers are not read yet. */
  keySet: boolean | null;
  enabled: boolean;
  models: CatalogModel[];
};

/** The models by provider, in the providers' order (the environment's first), then any provider not listed. */
export function catalogGroups(models: readonly CatalogModel[], providers: readonly CatalogProvider[] = []): CatalogGroup[] {
  const order = new Map(providers.map((p, i) => [p.id, i]));
  const groups = new Map<string, CatalogGroup>();
  for (const m of models) {
    let group = groups.get(m.provider_id);
    if (!group) {
      const p = providers.find((x) => x.id === m.provider_id);
      group = {
        provider: m.provider_id,
        label: m.provider_label,
        masked: m.masked,
        keySet: p ? p.key.set : null,
        enabled: p ? p.enabled : true,
        models: [],
      };
      groups.set(m.provider_id, group);
    }
    group.models.push(m);
  }
  const rank = (id: string) => order.get(id) ?? Number.MAX_SAFE_INTEGER;
  return [...groups.values()].sort((a, b) => rank(a.provider) - rank(b.provider));
}

/** The probe steps a model did not pass at its last verification (none when never verified). */
export function failedSteps(model: Pick<CatalogModel, "status" | "passed">): ProbeStep[] {
  if (model.status === "never") return [];
  return PROBE_STEPS.filter((s) => !model.passed.includes(s));
}

// ── add from provider ────────────────────────────────────────────────────────────────────────────────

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

// ── the assignment modal ─────────────────────────────────────────────────────────────────────────────

/** A provider a graph may run on, as the host lists it: its models, its default, why it cannot run now. */
export type ProviderOption = {
  provider: string;
  label: string;
  /** Its default model ("" when unset). */
  model: string;
  models: string[];
  refusal: string | null;
};

/** One model of the modal's step 2: selectable or greyed with the guard's reason, its verification beside it. */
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
