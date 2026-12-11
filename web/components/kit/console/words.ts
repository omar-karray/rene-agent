/**
 * The console kit's words (ADR-121; the console is English only, ADR-025): every string of the providers, models,
 * model, key and assignment components, in one place. A host words only what is its own (`HostWords`: whom the
 * product scope serves); the rest is the kit's.
 */
import type { Capability, ConnectionStatus, ProbeStep, Scope } from "./api";

/** What only the host can say: whom a model's scope serves (René: « René's graphs and the lab »). */
export type HostWords = { scopes: Record<Scope, string> };

export const DEFAULT_HOST_WORDS: HostWords = {
  scopes: {
    product: "product: the app's graphs and the lab",
    lab: "lab: the generators and the bench only",
  },
};

const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;

export const COMMON = {
  cancel: "Cancel",
  close: "Close",
  save: "Save",
  saving: "Saving…",
  delete: "Delete",
  deleting: "Deleting…",
  enable: "Enable",
  disable: "Disable",
  disabled: "disabled",
  notSet: "not set",
  none: "—",
  more: (what: string) => `Actions of ${what}`,
  readOnly: "Read-only: an admin changes this",
  resize: "Drag to resize",
};

/** The small marks every page shares: privacy, key, verification, capabilities. */
export const MARKS = {
  masked: "masked",
  selfHosted: "self-hosted",
  maskedHint: "Third-party: every call is pseudonymised on the way out (rule 12)",
  selfHostedHint: "Self-hosted: the text stays on a server we run, so its calls are not masked",
  keySet: "key set",
  noKey: "no key",
  verified: (date: string) => `verified ${date}`,
  failed: "failed",
  never: "never verified",
  failedHint: (steps: string, date: string) => `Did not pass ${steps} on ${date}`,
  neverHint: "Not verified yet: « Verify » runs the probe (a tool call, a tool loop, a JSON schema)",
  passedHint: (date: string) => `Passed the tool call, the tool loop and the JSON schema on ${date}`,
  step: { tool_call: "a tool call", tool_loop: "the tool loop", json_schema: "the JSON schema" } as Record<ProbeStep, string>,
  capability: { tools: "tools", json_schema: "JSON", vision: "vision", reasoning: "reasoning" } as Record<Capability, string>,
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
    key: "Key",
    inCatalog: "In the catalog",
    concurrency: "Concurrency",
  },
  models: (n: number) => plural(n, "model"),
  atATime: (n: number) => `${n} at a time`,
  cannotRun: (why: string) => `Cannot run now: ${why}`,
  canRun: "Can run",
  toggleCard: (label: string) => `Show or hide the details of ${label}`,
  status: {
    enabled: "enabled",
    disabled: "disabled",
    lastTest: (status: string) => `last test: ${status}`,
  },
  test: "Test connection",
  testing: "Testing…",
  testHint: "Reads the models it serves (GET /models); no text is sent",
  envReadOnly: "From .env: edited there, then restart the API",
  editProvider: "Edit provider",
  replaceKey: "Replace key",
  setKey: "Set key",
  key: {
    set: "set",
    inEnv: (name: string | null) => `in .env${name ? ` (${name})` : ""}`,
    sealed: "sealed in the console",
  },
  deleteTitle: (id: string) => `Delete ${id}?`,
  deleteBody: (models: number) =>
    `${models === 0 ? "Its key goes with it" : `Its ${plural(models, "model")} and its key go with it`}. A graph assigned one of its models blocks the deletion: reassign it first.`,
};

/** « Test connection »'s answer, in a card and in « Add from provider ». */
export const CONNECTION = {
  status: { ok: "ok", not_openai: "not OpenAI-compatible", refused: "refused", unreachable: "unreachable" } as Record<
    ConnectionStatus,
    string
  >,
  counts: (served: number, inCatalog: number, added: number) =>
    `${served} served · ${inCatalog} in the catalog · ${added} new`,
  addModels: "Add models…",
  addModelsHint: "Choose which of the new ids join the catalog",
};

/** « Add a provider » and « Edit »: one dialog, the same fields. */
export const PROVIDER_FORM = {
  addTitle: "Add a provider",
  addLead: "Start from a known provider or describe your own; its key is sealed at once.",
  editTitle: (id: string) => `Edit ${id}`,
  editLead: "Only what you change is sent. Its key is replaced from its card.",
  add: "Add provider",
  adding: "Adding…",
  startFrom: "Start from",
  custom: "Custom",
  customLine: "any OpenAI-compatible server",
  presetLine: (protocol: string, selfHosted: boolean) => `${protocol} · ${selfHosted ? "self-hosted" : "cloud"}`,
  groups: { identity: "Identity", connection: "Connection", privacy: "Privacy" },
  id: "Id",
  idHint: (max: number) => `lowercase, up to ${max} characters; it names its models (id/model)`,
  fixed: "set when it was added",
  label: "Label",
  protocol: "Protocol",
  baseUrl: "Base URL",
  baseUrlHint: "without a key in it: the key has its own field",
  privacy: "Privacy",
  privacyOptions: { third_party: "Cloud", self_hosted: "Self-hosted" },
  privacyLine: {
    third_party: "A third party runs it: every call is pseudonymised on the way out (rule 12).",
    self_hosted: "A server we run: the text never leaves it, so its calls are not masked.",
  },
  confirmSelfHosted: "I confirm this server is ours: the text never leaves it, so its calls are not masked (rule 12).",
  key: "Key",
  keyModes: { key: "Type it", env: ".env name", none: "None" },
  keyModeLabel: "How the key is given",
  keyLine: {
    key: "Sealed with SECRETS_KEY at once, never shown again.",
    env: "The API reads it from .env; restart it after setting the name there.",
    none: "A server that asks for no key.",
  },
  showKey: "Show the key",
  hideKey: "Hide the key",
  concurrency: "Concurrency",
  concurrencyHint: "calls at a time",
  concurrencyRange: "1 to 32",
  toFill: (fields: string[]) => `To fill: ${fields.join(", ")}`,
  field: {
    label: "label",
    id: "id",
    baseUrl: "base URL",
    key: "key",
    keyEnv: ".env name",
    confirm: "the self-hosted confirmation",
    concurrency: "concurrency",
  },
  nothingChanged: "Nothing changed yet",
};

export const KEY_FIELD = {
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
  search: "Search models",
  status: { all: "All states", passed: "Verified", failed: "Failed", never: "Never verified" } as Record<string, string>,
  statusLabel: "Verification state",
  empty: "No model in the catalog yet: « Add from provider » lists what a provider serves.",
  noMatch: "No model matches the search.",
  shown: (shown: number, all: number) => (shown === all ? plural(all, "model") : `${shown} of ${plural(all, "model")}`),
  head: {
    model: "Model",
    capabilities: "Capabilities",
    verification: "Verification",
    price: "In / out per M tokens",
    scope: "Scope",
    enabled: "Enabled",
    actions: "Actions",
  },
  group: (n: number) => plural(n, "model"),
  toggleGroup: (label: string) => `Show or hide the models of ${label}`,
  on: "on",
  off: "off",
  verify: "Verify",
  verifying: "Verifying…",
  verifyTitle: "Runs the probe on the provider: a tool call, a tool loop, a JSON schema",
  editParams: "Edit parameters and price",
  editTitle: (id: string) => `Edit ${id}`,
  editLead: "Its label, limits, capabilities, parameters sent with each call, quirks, prices and scope.",
  deleteTitle: (id: string) => `Delete ${id}?`,
  deleteBody: "It leaves the catalog. A graph assigned it, or a model .env lists, cannot be deleted: disable it instead.",
  fileLead: "The catalog as YAML, to carry it from one stack to another. Never a key.",
};

export const ADD_FROM_PROVIDER = {
  title: "Add from provider",
  lead: "Pick a provider: it lists the ids it serves. Those already in the catalog are ticked and cannot be added twice.",
  choose: "Choose a provider…",
  provider: "Provider",
  servedIds: "Served ids",
  search: "Search served ids",
  inCatalog: "In the catalog",
  selectAll: (n: number) => `Select all new (${n})`,
  servesNone: "It serves no model it lists.",
  noMatch: "No served id matches the search.",
  scope: "Scope",
  atMost: (n: number) => `At most ${n} at a time`,
  adding: "Adding…",
  add: (n: number) => (n === 0 ? "Add models" : `Add ${plural(n, "model")}`),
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
  head: { graph: "Graph", needs: "Needs", model: "Model", lastRun: "Last run", actions: "Actions" },
  tools: "tools",
  json: "JSON",
  nothing: "nothing verified",
  greyed: (n: number) => `${plural(n, "model")} greyed for it`,
  change: "Change",
  changeHint: (graph: string) => `Choose the provider and model of ${graph}`,
  fromDefault: "environment default",
  setHere: "set here",
  dialog: {
    title: (name: string) => `Model of ${name}`,
    lead: "Applies to the graph's next run; a run in progress keeps its model.",
    provider: "1 · Provider",
    model: "2 · Model",
    pickProvider: "Pick a provider to list its models.",
    defaultOption: "Environment default",
    defaultHint: (label: string) => `Follows the environment: ${label} and its default model`,
    defaultModel: "default model",
    noModel: "This provider lists no model.",
    summary: "Change",
    unchanged: "Nothing changes: this is what it runs on now.",
    save: "Save",
    saving: "Saving…",
  },
};
