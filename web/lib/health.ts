/**
 * The health contracts of copilot-api and how the product UI reads them.
 *
 * Pure functions only (no React, no fetch, no path aliases): parsing, tones and the model badge live here, so they can
 * be checked without a browser. Words come from the dictionaries in ./i18n.
 */
import type { ChatChoice } from "./chat-choice";
import type { Dictionary } from "./i18n/fr";
import { DICTIONARIES, formatLatency, type Locale } from "./i18n/locale";

// ── GET /api/health ─────────────────────────────────────────────────────────────────────────────────────────────────

export type OverallStatus = "ok" | "degraded" | "down";
export type CheckStatus = OverallStatus | "disabled";
export type ActiveLlm = "local" | "mistral" | "replay";

export type Check = {
  id: string;
  label: string;
  /** "unknown" when the API sends a value this UI does not know yet. */
  status: CheckStatus | "unknown";
  required: boolean;
  latency_ms: number | null;
  detail: string | null;
};

/** `/api/health` as the UI uses it. Every field the API may omit is nullable, so an older API never crashes the page. */
export type HealthReport = {
  status: OverallStatus | "unknown";
  version: string | null;
  checkedAt: string | null;
  llm: { active: ActiveLlm; model: string | null } | null;
  /** null: the API answered without per-check details (liveness-only body). */
  checks: Check[] | null;
};

const OVERALL_STATUSES: readonly string[] = ["ok", "degraded", "down"];
const CHECK_STATUSES: readonly string[] = ["ok", "degraded", "down", "disabled"];
const ACTIVE_LLMS: readonly string[] = ["local", "mistral", "replay"];

type Json = Record<string, unknown>;
const isObject = (value: unknown): value is Json => typeof value === "object" && value !== null && !Array.isArray(value);
const str = (value: unknown): string | null => (typeof value === "string" && value !== "" ? value : null);
const num = (value: unknown): number | null => (typeof value === "number" && Number.isFinite(value) ? value : null);

function parseCheck(raw: unknown): Check | null {
  if (!isObject(raw)) return null;
  const id = str(raw.id);
  if (!id) return null;
  return {
    id,
    label: str(raw.label) ?? id,
    status: CHECK_STATUSES.includes(raw.status as string) ? (raw.status as CheckStatus) : "unknown",
    required: raw.required === true,
    latency_ms: num(raw.latency_ms),
    detail: str(raw.detail),
  };
}

/** Reads any `/api/health` body defensively: the full contract, the old liveness body, or garbage. */
export function parseHealth(raw: unknown): HealthReport {
  const body = isObject(raw) ? raw : {};
  const llm = isObject(body.llm) && ACTIVE_LLMS.includes(body.llm.active as string)
    ? { active: body.llm.active as ActiveLlm, model: str(body.llm.model) }
    : null;
  const checks = Array.isArray(body.checks)
    ? body.checks.map(parseCheck).filter((check): check is Check => check !== null)
    : null;
  return {
    // The old liveness body says "ok" without checks: it proves the API is up, not that its dependencies are.
    status: checks !== null && OVERALL_STATUSES.includes(body.status as string) ? (body.status as OverallStatus) : "unknown",
    version: str(body.version),
    checkedAt: str(body.checked_at),
    llm,
    checks,
  };
}

// ── GET /api/health/llm (LLMRouter.health() in api/app/core/llm.py) ─────────────────────────────────────────────────

/** A provider a graph, or the PO's chat, can run on (ADR-062); replay is a switch over all of them. */
export type ChatModel = "local" | "mistral";

export type ProviderHealth = {
  provider: ChatModel;
  status: "ok" | "unreachable" | "misconfigured" | "model_missing";
  /** Where it runs, as the UIs name it (TC.21: `LOCAL_LLM_LABEL`, « Mistral »). Absent from an older API. */
  label?: string;
  /** The default model, the one `status` checks as served. */
  model: string;
  /** The models that may be chosen (TC.14: `MISTRAL_MODELS`; the self-hosted server: its one). Absent from an older API. */
  models?: string[];
  latency_ms: number | null;
  detail: string;
  /** Refused by the app whatever its health: the cloud provider until PII masking exists (TT.1). */
  locked: boolean;
  /** Why it cannot be chosen now (Mistral without its key), English, from the API; null: it can. */
  refusal: string | null;
};

export type LlmHealth = {
  /** Replay while its switch is on, else `default`: what a graph with no choice of its own runs on. */
  active: ActiveLlm;
  /** The environment default (`LLM_PROVIDER`). */
  default: ChatModel;
  /** René's chat until the PO chooses: the console's choice for it, else the default. */
  chat_default: ChatModel;
  /** Its model: the console's model for the chat, else that provider's default. Absent from an older API. */
  chat_default_model?: string;
  providers: ProviderHealth[];
  replay: { recordings: number; recording: boolean; on: boolean };
};

/**
 * The provider René's chat answers on (ADR-062): replay while its switch is on (then he does not converse), else the
 * PO's own choice when it can answer, else the console's choice for the chat. `choice`: what this browser keeps.
 */
export function chatProvider(llm: LlmHealth, choice: ChatChoice | null): ActiveLlm {
  if (llm.replay.on) return "replay";
  return usableChoice(llm, choice)?.provider ?? llm.chat_default;
}

/** A provider's allowed models (an older API sends none: its default alone). */
export function allowedModels(health: ProviderHealth): string[] {
  return health.models?.length ? health.models : [health.model].filter(Boolean);
}

/**
 * The PO's choice if its provider can answer now (a key removed since it was made: back to the console's). A model the
 * API no longer lists is dropped, the provider kept: the chat then answers on that provider's default.
 */
export function usableChoice(llm: LlmHealth, choice: ChatChoice | null): ChatChoice | null {
  const health = llm.providers.find((p) => p.provider === choice?.provider);
  if (choice === null || health === undefined || health.refusal !== null) return null;
  return choice.model !== null && allowedModels(health).includes(choice.model) ? choice : { ...choice, model: null };
}

/**
 * The model René's chat answers on (TC.14), resolved as the API does: the PO's model > the console's model when the PO
 * chose the console's provider > the provider's default. Null while replay is on, or when the API does not say.
 */
export function chatModel(llm: LlmHealth, choice: ChatChoice | null): string | null {
  if (llm.replay.on) return null;
  const usable = usableChoice(llm, choice);
  const provider = usable?.provider ?? llm.chat_default;
  if (usable?.model) return usable.model;
  if (provider === llm.chat_default && llm.chat_default_model) return llm.chat_default_model;
  return llm.providers.find((p) => p.provider === provider)?.model ?? null;
}

/**
 * Where a provider runs, in a model menu (« Mac mini », « Mistral »): the API's label (TC.21, `LOCAL_LLM_LABEL`), so the
 * self-hosted server is renamed in `.env`, not in the code; the dictionary's word while the API does not say.
 */
export function hostName(llm: LlmHealth, provider: ChatModel, d: Dictionary): string {
  return llm.providers.find((p) => p.provider === provider)?.label || d.ai.hosts[provider];
}

/** A model's short readable name (« small » for `mistral-small-2603`): the dictionary's, else its family. */
export function modelName(model: string, d: Dictionary): string {
  const family = modelFamily(model);
  return d.ai.modelNames[family] ?? family;
}

// ── GET /api/health/storage (Storage.health() in api/app/core/storage.py) ───────────────────────────────────────────

export type StorageBackend = "s3" | "local";

export type BackendHealth = {
  backend: StorageBackend;
  status: "ok" | "unreachable" | "misconfigured";
  /** Bucket and endpoint, or directory: never a credential. */
  location: string;
  latency_ms: number | null;
  error: string | null;
};

export type StorageHealth = { active: StorageBackend; backends: BackendHealth[] };

// ── Tones and labels ────────────────────────────────────────────────────────────────────────────────────────────────

/** Visual tone, mapped to colours by the components. */
export type Tone = "ok" | "warn" | "bad" | "off" | "replay" | "pending";

export const OVERALL_TONE: Record<HealthReport["status"], Tone> = { ok: "ok", degraded: "warn", down: "bad", unknown: "off" };

export const CHECK_TONE: Record<Check["status"], Tone> = {
  ok: "ok",
  degraded: "warn",
  down: "bad",
  disabled: "off",
  unknown: "off",
};

/**
 * The check's name in the UI language, keyed by its id. The server's `label` is French; it is only the fallback for an
 * id this UI does not know yet. (The server's `detail` is French free text and is shown as-is.)
 */
export function checkLabel(check: Pick<Check, "id" | "label">, d: Dictionary): string {
  const labels: Record<string, string> = d.health.checks;
  return Object.hasOwn(labels, check.id) ? labels[check.id] : check.label;
}

/** "google/gemma-4-26b-a4b-qat" → "gemma-4-26b-a4b-qat": the organisation prefix adds nothing in a header. */
export function shortModel(model: string): string {
  return model.slice(model.lastIndexOf("/") + 1);
}

// The tokens after a model's family name: its size, its quantization, its channel ("26b", "a4b", "qat", "latest").
const MODEL_DETAIL = /^(\d+(\.\d+)?[bmk]|a\d+b|e\d+b|qat|latest|instruct|it|chat|gguf|mlx|fp\d+|q\d\w*|\d{4})$/i;

/** `google/gemma-4-26b-a4b-qat` → `gemma-4`, `mistral-small-latest` → `mistral-small`: the « René » chip's short name. */
export function modelFamily(model: string): string {
  const tokens = shortModel(model).split(":")[0].split("-");
  const end = tokens.findIndex((token, i) => i > 0 && MODEL_DETAIL.test(token));
  return (end === -1 ? tokens : tokens.slice(0, end)).join("-");
}

/** `value`: what follows « Modèle : » (the header shows it alone beside the dot); `text`: the full sentence. */
export type ModelBadge = { text: string; value: string; tone: Tone; title: string };

/**
 * The header badge: which model René's chat answers on right now (`chatProvider`). `failed`: the last call to
 * /api/health/llm failed. `choice`: the PO's own choice, kept by this browser.
 */
export function modelBadge(
  llm: LlmHealth | undefined,
  failed: boolean,
  locale: Locale,
  choice: ChatChoice | null = null,
): ModelBadge {
  const b = DICTIONARIES[locale].badge;
  const badge = (value: string, tone: Tone, title: string): ModelBadge => ({ text: b.text(value), value, tone, title });
  if (failed) return badge(b.apiDown, "bad", b.apiDownTitle);
  if (!llm) return badge("…", "pending", b.pendingTitle);
  const active = chatProvider(llm, choice);
  const name = b.providers[active];
  if (active === "replay") {
    return badge(`${name} · ${b.recordings(llm.replay.recordings)}`, "replay", b.replayTitle);
  }
  const provider = llm.providers.find((p) => p.provider === active);
  if (!provider) return badge(name, "off", b.unknownTitle);
  const model = chatModel(llm, choice) ?? provider.model;
  if (provider.status === "ok") {
    const latency = provider.latency_ms === null ? "" : ` (${formatLatency(provider.latency_ms, locale)})`;
    return badge(`${name} · ${shortModel(model)}`, "ok", b.responds(model + latency));
  }
  return badge(
    `${name} · ${b.problems[provider.status]}`,
    "bad",
    [provider.model, provider.detail].filter(Boolean).join(" · "),
  );
}
