/**
 * The console kit's words (ADR-121; the console is English only, ADR-025): every string of the providers, models,
 * model, key and assignment components, in one place. A host words only what is its own (`HostWords`: whom the
 * product scope serves); the rest is the kit's.
 */
import type { Scope } from "./api";

/** What only the host can say: whom a model's scope serves (René: « René's graphs and the lab »). */
export type HostWords = { scopes: Record<Scope, string> };

export const DEFAULT_HOST_WORDS: HostWords = {
  scopes: {
    product: "product: the app's graphs and the lab",
    lab: "lab: the generators and the bench only",
  },
};

export const COMMON = {
  cancel: "Cancel",
  close: "Close",
  save: "Save",
  saving: "Saving…",
  delete: "Delete",
  deleting: "Deleting…",
  edit: "Edit",
  enable: "Enable",
  disable: "Disable",
  disabled: "disabled",
  notSet: "not set",
  none: "—",
};

export const PROVIDERS = {
  title: "Providers",
  intro: {
    lead: "Where each model runs, its key and whether it can run now. The catalog of models is on ",
    models: "Models",
    middle: "; which model each graph calls, on ",
    assignments: "Assignments",
    end: ".",
  },
  protocol: { mistral: "Mistral API", openai_compatible: "OpenAI-compatible" },
  source: { env: ".env", console: "console" },
  facts: {
    baseUrl: "Base URL",
    privacy: "Privacy",
    key: "Key",
    inCatalog: "In the catalog",
    concurrency: "Concurrency",
  },
  models: (n: number) => `${n} model${n === 1 ? "" : "s"}`,
  atATime: (n: number) => `${n} at a time`,
  cannotRun: (why: string) => `Cannot run now: ${why}`,
  canRun: "Can run",
  test: "Test connection",
  testing: "Testing…",
  envReadOnly: "read-only: it comes from .env, edited there (then restart the API)",
  key: {
    set: "set",
    inEnv: (name: string | null) => `in .env${name ? ` (${name})` : ""}`,
    sealed: "sealed in the console",
  },
  privacy: {
    selfHosted: "self-hosted · not masked: the text stays on a server we run",
    thirdParty: (masked: boolean) => `third-party · ${masked ? "masked" : "not masked"}`,
  },
  confirmDelete: (id: string, models: number) =>
    `Delete ${id}, ${models === 0 ? "its key" : `its ${models} model${models === 1 ? "" : "s"} and its key`}? A graph assigned one of them blocks it.`,
};

export const CONNECTION = {
  served: (n: number, inCatalog: number) => `${n} models served · ${inCatalog} in the catalog`,
  inCatalog: "in the catalog",
};

export const PROVIDER_FORM = {
  addTitle: "Add a provider",
  editTitle: (id: string) => `Edit ${id}`,
  add: "Add provider",
  adding: "Adding…",
  presetHint: "fills the form; add its key",
  id: "Id",
  idHint: (max: number) => `lowercase, up to ${max} characters; it names its models (id/model)`,
  label: "Label",
  protocol: "Protocol",
  baseUrl: "Base URL",
  baseUrlHint: "without a key in it: the key goes below",
  privacy: "Privacy",
  thirdParty: "Third-party: every call masked",
  selfHosted: "Self-hosted: a server we run",
  confirmSelfHosted: "I confirm this server is ours: the text never leaves it, so its calls are not masked (rule 12).",
  key: "Key",
  keyModes: {
    key: "Type it here (sealed)",
    env: "Name it in .env",
    none: "None (a server without a key)",
  },
  concurrency: "Concurrency",
  concurrencyHint: "calls at a time",
  concurrencyRange: "1 to 32",
};

export const KEY_FIELD = {
  replace: "Replace key",
  set: "Set key",
  save: "Save key",
  placeholder: "New key",
  label: (id: string) => `New key of ${id}`,
  sealed: "Sealed with SECRETS_KEY at once; never shown again.",
};

export const MODELS = {
  title: "Models",
  intro: {
    lead: "The catalog: each model a provider serves that the console may use, its capabilities, price and last verification. A graph is given a model once its verification passed what the graph needs (",
    assignments: "Assignments",
    end: ").",
  },
  addFromProvider: "Add from provider",
  modelFile: "Model file",
  empty: "No model in the catalog yet: « Add from provider » lists what a provider serves.",
  head: {
    model: "Model",
    capabilities: "Capabilities",
    priceIn: "In / M tokens",
    priceOut: "Out / M tokens",
    scope: "Scope",
    verification: "Verification",
    actions: "Actions",
  },
  masked: "masked",
  passed: (steps: string) => `passed: ${steps || "none"}`,
  verify: "Verify",
  verifying: "Verifying…",
  verifyTitle: "Runs the probe on the provider: a tool call, a tool loop, a JSON schema",
  confirmDelete: (id: string) => `Delete ${id} from the catalog?`,
};

export const ADD_FROM_PROVIDER = {
  title: "Add from provider",
  choose: "Choose a provider…",
  provider: "Provider",
  servedIds: "Served ids",
  servesNone: "It serves no model it lists.",
  scope: "Scope",
  atMost: (n: number) => `At most ${n} at a time`,
  adding: "Adding…",
  add: (n: number) => `Add ${n || ""} model${n === 1 ? "" : "s"}`,
  added: (added: number, already: number) =>
    `Added ${added}${already > 0 ? `, ${already} already in the catalog` : ""}. Verify each before a graph may take it.`,
};

export const MODEL_EDITOR = {
  label: "Label",
  limits: "Limits",
  context: "context",
  maxOutput: "max output",
  tokens: "tokens",
  capabilities: "Capabilities",
  quirks: "Quirks",
  quirkHelp: { strip_thought: "drops a reasoning model's <think> block before reading the answer" },
  price: "Price / M tokens",
  in: "in",
  out: "out",
  currency: "Currency",
  scope: "Scope",
  params: "Parameters",
  problems: {
    context: "context: a whole number of tokens",
    maxOutput: "max output: a whole number of tokens",
    priceIn: "price in: a decimal number",
    priceOut: "price out: a decimal number",
    currency: "currency: three capital letters (USD)",
    params: "parameters: a JSON object",
  },
};

export const MODEL_FILE = {
  title: "Model file",
  export: "Export model file",
  exporting: "Exporting…",
  exportHint: "models.yaml: providers and models, never a key",
  import: "Import a model file",
  paste: "or paste its YAML here",
  run: "Import",
  running: "Importing…",
  tooBig: "Over 256 kB: the API refuses it.",
  hint: "Adds and updates; never deletes. Environment providers keep their .env definition.",
  nothing: "Nothing to change: the catalog already holds this file.",
  lines: {
    providersAdded: "Providers added",
    providersUpdated: "Providers updated",
    providersSkipped: "Providers kept as in .env",
    modelsAdded: "Models added",
    modelsUpdated: "Models updated",
  },
};

export const MODEL_DETAIL = {
  back: "Models",
  facts: {
    provider: "Provider",
    servedId: "Served id",
    capabilities: "Capabilities",
    context: "Context",
    maxOutput: "Max output",
    price: "Price / M tokens",
    scope: "Scope",
    enabled: "Enabled",
    quirks: "Quirks",
    params: "Parameters",
  },
  masked: " · masked",
  price: (priceIn: string, priceOut: string) => `in ${priceIn} · out ${priceOut}`,
  yes: "yes",
  no: "no",
  verification: "Verification",
  steps: { tool_call: "Tool call", tool_loop: "Tool loop", json_schema: "JSON schema" },
  passed: "passed",
  failed: "failed",
  never: "Never verified: no graph may take it until it passes.",
  usedBy: "Used by",
  unused: "No graph is assigned to it.",
  assignments: "Assignments",
};

export const ASSIGNMENTS = {
  needs: (needs: string[], blocked: number) =>
    `Needs: ${needs.length > 0 ? needs.join(" · ") : "nothing verified"}${blocked > 0 ? ` · ${blocked} model${blocked > 1 ? "s" : ""} greyed` : ""}`,
  tools: "tool calls",
  json: "JSON schema",
};
