/**
 * The console kit's typed client (ADR-121): the provider and model routes of `api/app/kit/console/routes.py`, under
 * `/console/llm`, and their shapes. A key goes in a request body only, never in a URL or a query key.
 */
import { ApiError, jsonBody, request } from "@/lib/api";
import { idPath } from "./catalog";

export type ProviderProtocol = "openai_compatible" | "mistral";
export type Privacy = "self_hosted" | "third_party";
export type Capability = "tools" | "json_schema" | "vision" | "reasoning";
export const CAPABILITIES: readonly Capability[] = ["tools", "json_schema", "vision", "reasoning"];
/** A quirk's name, as the API's registry knows it (`GET /console/llm/quirks`: the list and its help live there). */
export type Quirk = string;
/** One quirk of the registry: its name, the stage it works at, its help line (English: the console's). */
export type QuirkInfo = { name: Quirk; stage: string; help: string };
/** Who set a model's window: its provider (read at entry and at « Test ») or the PO (never overwritten). */
export type ContextSource = "provider" | "po";
export type Scope = "product" | "lab";
export type ProbeStep = "tool_call" | "tool_loop" | "json_schema";
export type ConnectionStatus = "ok" | "unreachable" | "refused" | "not_openai";

/** A provider's key: whether one is set and where, never its value; who and when for an admin only. */
export type KeyOut = {
  set: boolean;
  via: "console" | "env" | null;
  /** The `.env` name that holds it (an environment key). */
  env_name: string | null;
  set_by: string | null;
  set_at: string | null;
};
export type CatalogProvider = {
  id: string;
  label: string;
  protocol: ProviderProtocol;
  /** Without credentials, query or fragment. */
  base_url: string | null;
  privacy: Privacy;
  /** Its calls are pseudonymised on the way out (third-party, rule 12). */
  masked: boolean;
  concurrency: number;
  /** `env`: edited in `.env`, read-only here. */
  source: "env" | "console";
  enabled: boolean;
  key: KeyOut;
  /** Catalog models of this provider. */
  models: number;
  /** Why it cannot run now; null: it can. */
  refusal: string | null;
};
/** `POST /console/llm/providers`: a key, or the `.env` name of one, never both; the key is sealed at once. */
export type AddProvider = {
  id: string;
  label: string;
  protocol: ProviderProtocol;
  base_url: string;
  privacy: Privacy;
  self_hosted_confirmed: boolean;
  concurrency?: number;
  key?: string;
  key_env?: string;
};
export type EditProvider = Partial<{
  label: string;
  base_url: string;
  concurrency: number;
  enabled: boolean;
  privacy: Privacy;
  self_hosted_confirmed: boolean;
}>;
/** A served id; its window as the provider reports it (`context`: what a call gets now; `max_context`: the most). */
export type ServedId = { id: string; in_catalog: boolean; context?: number | null; max_context?: number | null };
/**
 * « Test connection »: `GET {base}/models` with the provider's key; no text sent. It brings the catalog's windows up to
 * date with the provider's (never the PO's own): `refreshed` lists the models whose window moved.
 */
export type Connection = {
  provider: string;
  status: ConnectionStatus;
  latency_ms: number | null;
  detail: string;
  served: ServedId[];
  refreshed?: string[];
};
export type ProbeStepOut = { name: ProbeStep; passed: boolean; detail: string; reply: string; seconds: number };
/** Prices are decimals per million tokens, sent as strings. */
export type CatalogModel = {
  /** `provider/served_id`. */
  id: string;
  provider_id: string;
  provider_label: string;
  masked: boolean;
  served_id: string;
  label: string;
  /** The context window in tokens; null: unknown (the host falls back on a default). */
  context: number | null;
  /** Who set the window; null when it is unknown. */
  context_source: ContextSource | null;
  max_output: number | null;
  capabilities: Capability[];
  params: Record<string, unknown>;
  quirks: Quirk[];
  price_in: string | number | null;
  price_out: string | number | null;
  currency: string;
  scope: Scope;
  enabled: boolean;
  status: "passed" | "failed" | "never";
  verified_at: string | null;
  passed: ProbeStep[];
};
export type CatalogModelDetail = CatalogModel & { steps: ProbeStepOut[]; used_by: string[] };
export type EditModel = Partial<{
  label: string | null;
  context: number | null;
  max_output: number | null;
  capabilities: Capability[];
  params: Record<string, unknown>;
  quirks: Quirk[];
  price_in: string | null;
  price_out: string | null;
  currency: string;
  scope: Scope;
  enabled: boolean;
}>;
export type AddedModels = { added: string[]; already: string[] };
/** `DELETE …/providers/{id}`: the provider and the catalog ids of the models that went with it. */
export type DeletedProvider = { provider: string; models: string[] };
export type ModelFileImport = {
  providers_added: string[];
  providers_updated: string[];
  /** Environment providers: their models were imported, not their definition. */
  providers_skipped: string[];
  models_added: string[];
  models_updated: string[];
};

const LLM = "/console/llm";
const provider = (id: string) => `${LLM}/providers/${encodeURIComponent(id)}`;
const catalogModel = (id: string) => `${LLM}/models/${idPath(id)}`;

/** The console's provider and model routes. A key goes in a request body only, never in a URL or a query key. */
export const llmApi = {
  providers: () => request<CatalogProvider[]>(`${LLM}/providers`),
  addProvider: (body: AddProvider) => request<CatalogProvider>(`${LLM}/providers`, jsonBody("POST", body)),
  editProvider: (id: string, body: EditProvider) => request<CatalogProvider>(provider(id), jsonBody("PATCH", body)),
  setKey: (id: string, key: string) => request<KeyOut>(`${provider(id)}/key`, jsonBody("PUT", { key })),
  /** A console provider, its models and its key; 409 while a graph runs on one of its models. */
  deleteProvider: (id: string) => request<DeletedProvider>(provider(id), { method: "DELETE" }),
  connection: (id: string) => request<Connection>(`${provider(id)}/connection`),
  models: () => request<CatalogModel[]>(`${LLM}/models`),
  model: (id: string) => request<CatalogModelDetail>(catalogModel(id)),
  addModels: (providerId: string, servedIds: string[], scope: Scope) =>
    request<AddedModels>(
      `${LLM}/models`,
      jsonBody("POST", { provider_id: providerId, served_ids: servedIds, scope }),
    ),
  editModel: (id: string, body: EditModel) => request<CatalogModelDetail>(catalogModel(id), jsonBody("PATCH", body)),
  /** 409 while a graph runs on it, or while `.env` lists it. */
  deleteModel: (id: string) => request<{ model: string }>(catalogModel(id), { method: "DELETE" }),
  verify: (id: string) => request<CatalogModelDetail>(`${catalogModel(id)}/verify`, { method: "POST" }),
  /** Every quirk the API's registry knows, its stage and help, in the registry's order (the model editor's boxes). */
  quirks: () => request<QuirkInfo[]>(`${LLM}/quirks`),
  /** The catalog as YAML (`models.yaml`): text, not JSON. */
  exportModelFile: async (): Promise<string> => {
    const response = await fetch(`/api${LLM}/model-file`, { cache: "no-store" });
    if (!response.ok) throw new ApiError(response.status, `HTTP ${response.status}`);
    return response.text();
  },
  /** The YAML imported as the raw body: an upsert that never deletes. */
  importModelFile: (yaml: string) =>
    request<ModelFileImport>(`${LLM}/model-file`, {
      method: "POST",
      headers: { "Content-Type": "application/yaml" },
      body: yaml,
    }),
};
