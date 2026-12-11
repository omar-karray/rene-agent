/**
 * Invented catalog data for the kit's tests: two providers (one from `.env`, one added in the console), their models
 * in every verification state, and what a provider serves. No real key, host or company.
 */
import type { CatalogModel, CatalogProvider, Connection } from "./api";

export function provider(over: Partial<CatalogProvider> & { id: string }): CatalogProvider {
  return {
    label: over.id,
    protocol: "openai_compatible",
    base_url: "https://models.example.test/v1",
    privacy: "third_party",
    masked: true,
    concurrency: 1,
    source: "console",
    enabled: true,
    key: { set: true, via: "console", env_name: null, set_by: null, set_at: null },
    models: 0,
    refusal: null,
    ...over,
  };
}

export function model(over: Partial<CatalogModel> & { provider_id: string; served_id: string }): CatalogModel {
  return {
    id: `${over.provider_id}/${over.served_id}`,
    provider_label: over.provider_id,
    masked: true,
    label: "",
    context: null,
    context_source: null,
    max_output: null,
    capabilities: [],
    params: {},
    quirks: [],
    price_in: null,
    price_out: null,
    currency: "USD",
    scope: "product",
    enabled: true,
    status: "never",
    verified_at: null,
    passed: [],
    ...over,
  };
}

export const LOCAL = provider({
  id: "local",
  label: "Box",
  privacy: "self_hosted",
  masked: false,
  source: "env",
  key: { set: false, via: null, env_name: null, set_by: null, set_at: null },
  models: 1,
});
export const GATEWAY = provider({ id: "gx", label: "Gateway X", models: 3 });

export const MODELS: CatalogModel[] = [
  model({ provider_id: "gx", served_id: "beta-7b", provider_label: "Gateway X", status: "passed", verified_at: "2026-12-11T09:00:00Z", passed: ["tool_call", "tool_loop", "json_schema"], capabilities: ["tools", "json_schema"], price_in: "0.1", price_out: "0.4" }),
  model({ provider_id: "gx", served_id: "gamma-2b", provider_label: "Gateway X", status: "failed", verified_at: "2026-12-10T09:00:00Z", passed: ["json_schema"] }),
  model({ provider_id: "gx", served_id: "delta-1b", provider_label: "Gateway X", enabled: false }),
  model({ provider_id: "local", served_id: "alpha-local", provider_label: "Box", masked: false, label: "Alpha" }),
];

export const SERVED: Connection = {
  provider: "gx",
  status: "ok",
  latency_ms: 42,
  detail: "",
  served: [
    { id: "zeta-9b", in_catalog: false },
    { id: "beta-7b", in_catalog: true },
    { id: "eta-3b", in_catalog: false },
  ],
};
