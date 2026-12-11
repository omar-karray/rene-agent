/**
 * The console kit's model catalog in plain functions (ADR-121): a catalog id and its address, the kit's pages (the
 * Models page filtered on a provider), a price per million tokens, a token count in short, a verification in words, the provider id and base URL rules, the presets, and whether a
 * graph may take a model. Computed here, never in a component, so `node --test` covers them (no DOM, no network).
 */

/** The kit's pages in the console (Settings → Providers, Models, Assignments). */
export const PAGES = {
  providers: "/console/settings/providers",
  models: "/console/settings/models",
  assignments: "/console/settings/assignments",
} as const;

/** The API's provider id rule (`kit/llm/catalog.py` `PROVIDER_ID`): 1 to 16 lowercase letters, digits, inner dashes. */
const PROVIDER_ID = /^[a-z0-9](?:[a-z0-9-]{0,14}[a-z0-9])?$/;
export const PROVIDER_ID_MAX = 16;

/** The example a wrong id's refusal gives when there is no name to derive one from. */
const ID_EXAMPLE = "google-ai-studio";

/**
 * Why `id` cannot name a provider, or null. The API checks it again; this only spares the round trip. `example` is the
 * right id the refusal suggests (the one derived from the name typed, `idFromName`); a fixed one when none.
 */
export function providerIdRefusal(id: string, example: string = ID_EXAMPLE): string | null {
  if (id === "") return "an id is required";
  if (id.length > PROVIDER_ID_MAX) return `at most ${PROVIDER_ID_MAX} characters`;
  if (!PROVIDER_ID.test(id)) return `lowercase letters, digits and inner dashes only (${example || ID_EXAMPLE})`;
  return null;
}

/** The id a name gives (« Gateway lab » → `gateway-lab`): lowercase, runs of anything else as one dash, at most
 * `PROVIDER_ID_MAX` characters, no dash at either end; "" when nothing is left. */
export function idFromName(name: string): string {
  const dashed = name
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+/, "");
  return dashed.slice(0, PROVIDER_ID_MAX).replace(/-+$/, "");
}

/** The `.env` name rule of `key_env` (the API's pattern). */
const ENV_NAME = /^[A-Z][A-Z0-9_]{0,63}$/;
export function envNameRefusal(name: string): string | null {
  return name === "" || ENV_NAME.test(name) ? null : "an upper-case .env name (GOOGLE_AI_STUDIO_KEY)";
}

/** Why `url` cannot be a provider's base URL, or null: http(s), a host, no credentials, query or fragment. */
export function baseUrlRefusal(url: string): string | null {
  const trimmed = url.trim();
  if (trimmed === "") return "a base URL is required";
  if (!/^https?:\/\/[^\s/]+\S*$/.test(trimmed)) return "an http:// or https:// address (https://…/v1)";
  if (/[@?#]/.test(trimmed)) return "no credentials, query or fragment in it: the key has its own field";
  return null;
}

/** A catalog model's id: its provider's id, a slash, the id the provider serves it under. */
export function catalogId(provider: string, served: string): string {
  return `${provider}/${served}`;
}

/** A catalog id as path segments, each encoded: served ids may hold slashes too (`google/gemma-3`). */
export function idPath(id: string): string {
  return id.split("/").map(encodeURIComponent).join("/");
}

/** The model's page in the console: `/console/settings/models/local/gemma-test`. */
export function modelHref(id: string): string {
  return `${PAGES.models}/${idPath(id)}`;
}

/** The Models page's query parameter that filters it on one provider (`?provider=local`). */
export const PROVIDER_PARAM = "provider";

/** The Models page, filtered on one provider when given: a provider card's « N models in the catalog » link. */
export function modelsHref(provider = ""): string {
  return provider === "" ? PAGES.models : `${PAGES.models}?${PROVIDER_PARAM}=${encodeURIComponent(provider)}`;
}

/** A token count in short: 32768 → « 32k », 128000 → « 128k », 512 → « 512 ». */
export function formatTokens(n: number): string {
  if (n < 1000) return String(n);
  if (n % 1000 === 0) return `${n / 1000}k`;
  return n % 1024 === 0 ? `${n / 1024}k` : `${Math.round(n / 1000)}k`;
}

/** The catch-all route's segments back to the catalog id (Next hands them encoded or decoded: both read the same). */
export function idFromSegments(segments: readonly string[]): string {
  return segments.map((s) => safeDecode(s)).join("/");
}

function safeDecode(segment: string): string {
  try {
    return decodeURIComponent(segment);
  } catch {
    return segment;
  }
}

/** A price per million tokens as the API sends it (a decimal string or a number); « — » when unknown. */
export function formatPrice(value: string | number | null, currency: string): string {
  if (value === null || value === "") return "—";
  const n = typeof value === "number" ? value : Number(value);
  if (!Number.isFinite(n)) return "—";
  if (n === 0) return "free";
  const digits = n < 1 ? 3 : 2;
  return `${n.toFixed(digits).replace(/0+$/, "").replace(/\.$/, "")} ${currency}`;
}

export type Verification = "passed" | "failed" | "never";

/** « passed 2026-12-11 », « failed 2026-12-10 », « never verified ». */
export function verificationLabel(status: Verification, at: string | null): string {
  if (status === "never" || at === null) return "never verified";
  return `${status} ${at.slice(0, 10)}`;
}

/** Why a graph cannot take `model` of `provider` (`GraphModel.blocked`, keyed by catalog id), or null. */
export function blockedReason(
  blocked: Readonly<Record<string, string>> | undefined,
  provider: string,
  model: string,
): string | null {
  if (!blocked || model === "") return null;
  return blocked[catalogId(provider, model)] ?? null;
}

/** Items grouped by their provider, in the order each provider first appears. */
export function groupByProvider<T extends { provider_id: string }>(items: readonly T[]): [string, T[]][] {
  const groups = new Map<string, T[]>();
  for (const item of items) {
    const group = groups.get(item.provider_id);
    if (group) group.push(item);
    else groups.set(item.provider_id, [item]);
  }
  return [...groups];
}

/** The « Add a provider » form's values (no key here: a key never sits in shared state longer than its field). */
export type ProviderDraft = {
  id: string;
  label: string;
  protocol: "openai_compatible" | "mistral";
  base_url: string;
  privacy: "third_party" | "self_hosted";
};

export const EMPTY_PROVIDER: ProviderDraft = {
  id: "",
  label: "",
  protocol: "openai_compatible",
  base_url: "",
  privacy: "third_party",
};

/** Google AI Studio's OpenAI-compatible endpoint: a third-party provider, its calls masked. */
export const GOOGLE_AI_STUDIO: ProviderDraft = {
  id: "google-ai-studio",
  label: "Google AI Studio",
  protocol: "openai_compatible",
  base_url: "https://generativelanguage.googleapis.com/v1beta/openai",
  privacy: "third_party",
};

/** A preset fills « Add a provider » (« Google AI Studio »); the key is still the admin's to give. */
export type ProviderPreset = { name: string; draft: ProviderDraft };
export const DEFAULT_PRESETS: readonly ProviderPreset[] = [{ name: "Google AI Studio", draft: GOOGLE_AI_STUDIO }];

/** A whole number from a form field, null when empty; NaN when it is not one (the form says so). */
export function parseCount(text: string): number | null {
  const trimmed = text.trim();
  if (trimmed === "") return null;
  return /^\d+$/.test(trimmed) ? Number(trimmed) : Number.NaN;
}
