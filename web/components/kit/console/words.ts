/**
 * The console kit's words (ADR-121; the console is English only, ADR-025): every string of the providers, models,
 * model, key and assignment components, in one place. A host words only what is its own (`HostWords`: whom the
 * product scope serves, what it assumes of a window it does not know); the rest is the kit's.
 */
import type { Capability, ConnectionStatus, ProbeStep, Scope } from "./api";
import type { ConnectionState } from "./views";

/**
 * What only the host can say: whom a model's scope serves (René: « René's graphs and the lab »), and what it does with
 * a chat model whose window is unknown (the Models page's line on such a model, the assignments page's warning).
 */
export type HostWords = {
  scopes: Record<Scope, string>;
  /** The scope's help line where it is edited: what each scope does for the host. */
  scopeHelp: string;
  unknownWindow: string;
};

export const DEFAULT_HOST_WORDS: HostWords = {
  scopes: {
    product: "product: the app's graphs and the lab",
    lab: "lab: the generators and the bench only",
  },
  scopeHelp: "product: the app uses it once verified; lab: the bench only",
  unknownWindow: "Window unknown: the app assumes a default and may refuse every turn. Set it or test the provider.",
};

const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;

export const COMMON = {
  cancel: "Cancel",
  close: "Close",
  saving: "Saving…",
  delete: "Delete",
  enable: "Enable",
  disable: "Disable",
  disabled: "disabled",
  notSet: "not set",
  none: "—",
  more: (what: string) => `Actions of ${what}`,
  readOnly: "Read-only: an admin changes this",
  setInEnv: "Set in .env",
};

/** The small marks every page shares: key, verification, capabilities. */
export const MARKS = {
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

/** A provider's connection state in a word, on its card and in « Add models ». */
export const STATE = {
  connected: "connected",
  checking: "checking…",
  not_tested: "not tested",
  failing: "failing",
  disabled: "disabled",
} as Record<ConnectionState, string>;

export const PROVIDERS = {
  title: "Providers",
  intro: {
    lead: "Where each model runs, its key and whether it answers now. The catalog of models is on ",
    models: "Models",
    middle: "; which model each graph calls, on ",
    assignments: "Assignments",
    end: ".",
  },
  sections: {
    inference: { title: "Inference", lead: "The servers and APIs that answer the graphs' calls." },
    embeddings: {
      title: "Embeddings",
      lead: "Text turned into vectors for search: in process or self-hosted, never a cloud API.",
    },
  },
  protocol: { mistral: "Mistral API", openai_compatible: "OpenAI-compatible" },
  privacy: { masked: "Cloud: every call masked (rule 12)", selfHosted: "Self-hosted: its calls are not masked" },
  facts: {
    protocol: "Protocol",
    privacy: "Privacy",
    baseUrl: "Base URL",
    key: "Key",
    concurrency: "Concurrency",
    lastTest: "Last read",
    catalog: "Catalog",
  },
  defaultModel: "default model",
  noDefault: "no default model",
  inCatalog: (n: number) => `${plural(n, "model")} in the catalog`,
  atATime: (n: number) => `${n} at a time`,
  cannotRun: (why: string) => `Cannot run now: ${why}`,
  toggleCard: (label: string) => `Show or hide the details of ${label}`,
  notTested: "Not read yet: « Test » reads the models it serves.",
  notReadDisabled: "Not read: the provider is disabled.",
  reading: "Reading the models it serves…",
  test: "Test",
  testing: "Testing…",
  testHint: "Reads again the models it serves (GET /models, read on open, kept a minute); no text is sent",
  addModels: "Add models…",
  addModelsHint: "Pick what it serves, or type the ids",
  addModelsOff: "Enable the provider to add its models",
  envReadOnly: "From .env: edited there, then restart the API",
  edit: "Edit",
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
  deleteAction: "Delete provider",
  deleting: "Deleting…",
};

/** « Test »'s answer, in a card's facts and in « Add models ». */
export const CONNECTION = {
  status: { ok: "ok", not_openai: "not OpenAI-compatible", refused: "refused", unreachable: "unreachable" } as Record<
    ConnectionStatus,
    string
  >,
  latency: (ms: number) => `${ms} ms`,
  counts: (served: number, inCatalog: number, added: number) =>
    `${served} served · ${inCatalog} in the catalog · ${added} new`,
};

/** The test line: a connection test's reading in a few words, and its button. */
export const TEST_LINE = {
  idle: "Not tested yet",
  reads: "reads /models, sends no text",
  testing: "Testing…",
  answers: "Answers",
  slowly: "Answers slowly",
  served: (n: number) => `${plural(n, "model")} served`,
  ms: (ms: number) => (ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(1)} s`),
  refused: ["Refused", "check the key"],
  unreachable: ["Unreachable", "check the base URL"],
  not_openai: ["Not OpenAI-compatible", "check the base URL"],
  test: "Test",
  again: "Test again",
};

/** « Replace key » of a console provider, in a small modal. */
export const KEY_MODAL = {
  replaceTitle: (label: string) => `Replace the key of ${label}`,
  setTitle: (label: string) => `Set the key of ${label}`,
  lead: "Sealed with SECRETS_KEY at once; never shown again, not even to an admin.",
  label: "New key",
  save: "Save key",
  empty: "Type the new key",
  show: "Show the key",
  hide: "Hide the key",
};

/** « Add a provider » and « Edit »: one modal, the same fields. */
export const PROVIDER_FORM = {
  addTitle: "Add a provider",
  addLead: "Pick a starting point, then check that it answers.",
  editTitle: (id: string) => `Edit ${id}`,
  editLead: "Only what you change is sent. Its key is replaced from its card.",
  add: "Add provider",
  adding: "Adding…",
  save: "Save provider",
  startFrom: "Start from",
  ownServer: "Your own server",
  ownServerLine: "Any OpenAI-compatible server",
  presetLine: (protocol: string, selfHosted: boolean) => `${protocol} · ${selfHosted ? "self-hosted" : "cloud"}`,
  groups: { identity: "Identity", connection: "Connection", privacy: "Privacy" },
  id: "Id",
  idHint: (max: number) => `Lowercase, up to ${max} characters.`,
  idPrefix: (id: string) => `Prefixes its models: ${id}/…`,
  fixed: "Set when it was added.",
  label: "Name",
  labelPlaceholder: "My server",
  idPlaceholder: "my-server",
  protocol: "Protocol",
  baseUrl: "Base URL",
  baseUrlHint: "Without a key in it: the key has its own field.",
  privacy: "Privacy",
  privacyOptions: { third_party: "Cloud", self_hosted: "Self-hosted" },
  privacyLine: {
    third_party: "Cloud: every call is pseudonymised on the way out.",
    self_hosted: "Self-hosted: the text stays on your server, so calls are not masked.",
  },
  confirmSelfHosted: "This server is ours.",
  key: "Key",
  keyModes: { key: "Paste", env: ".env", none: "None" },
  keyPlaceholder: "Paste the key",
  keyModeLabel: "How the key is given",
  keyLine: {
    key: "Sealed at once, never shown again.",
    env: "The API reads it from .env; restart it after setting the name there.",
    none: "A server that asks for no key.",
  },
  concurrency: "Concurrency",
  concurrencyHint: "Calls at a time, 1 to 32.",
  concurrencyRange: "1 to 32",
  toFill: (fields: string[]) => `To fill: ${fields.join(", ")}`,
  field: {
    label: "name",
    id: "id",
    baseUrl: "base URL",
    key: "key",
    keyEnv: ".env name",
    confirm: "the self-hosted confirmation",
    concurrency: "concurrency",
  },
  fixFields: "Fix the fields marked in red",
  /** The test line while « Add a provider » has no draft test (the API tests a saved provider only). */
  testAfterAdd: "once added, « Test » on its card reads /models",
  nothingChanged: "Nothing changed yet",
};

export const MODELS = {
  title: "Models",
  intro: {
    lead: "The catalog the graphs choose from: each model, what it is set to, where it is used and whether its provider serves it now. A graph takes a model once its verification passed what the graph needs (",
    assignments: "Assignments",
    end: ").",
  },
  sections: {
    inference: { title: "Inference", lead: "The models a graph may be given." },
    embeddings: { title: "Embeddings", lead: "The model that turns text into vectors; not chosen per graph." },
  },
  add: "Add models",
  search: "Search models",
  provider: "Provider",
  allProviders: "All providers",
  state: "Verification state",
  states: { "": "All states", passed: "Verified", never: "Not verified", failed: "Failed" } as Record<"" | "passed" | "never" | "failed", string>,
  clear: "Clear",
  clearFilters: "Clear filters",
  empty: "No model in the catalog yet.",
  emptyHint: "« Add models » lists what a provider serves, or takes the ids you type.",
  noMatch: "No model matches these filters.",
  shown: (shown: number, all: number) => (shown === all ? plural(all, "model") : `${shown} of ${plural(all, "model")}`),
  head: {
    model: "Model",
    provider: "Provider",
    scope: "Scope",
    capabilities: "Capabilities",
    verification: "Verification",
    usedBy: "Used by",
    details: "Details",
    actions: "Actions",
  },
  params: {
    context: (tokens: string) => `ctx ${tokens}`,
    maxOutput: (tokens: string) => `out ${tokens}`,
    defaults: "provider defaults",
    defaultsHint: "Nothing set on this model: the provider's own defaults apply (Edit to set them)",
  },
  noCapability: "none declared",
  notAssigned: "not assigned",
  served: "served",
  notServed: "not served",
  servesIt: "serves it now",
  servesNot: "does not serve it",
  servedUnread: "not read",
  servedUnknown: "Unknown: its provider is being read, did not answer, or is disabled",
  notVerified: "not verified",
  missed: (steps: string) => `missed ${steps}`,
  verify: "Verify",
  verifying: "Verifying…",
  verifyTitle: "Runs the probe on the provider: a tool call, a tool loop, a JSON schema",
  edit: "Edit",
  remove: "Remove",
  editTitle: (id: string) => `Edit ${id}`,
  editLead: "Its label, limits, capabilities, parameters sent with each call, quirks, price, scope and whether it may run.",
  save: "Save model",
  removeTitle: (id: string) => `Remove ${id}?`,
  removeBody: "It leaves the catalog. A graph assigned it, or a model .env lists, cannot be removed: disable it instead.",
  removeAction: "Remove model",
  removing: "Removing…",
};

/** « Add models »: one modal, from a provider's card or the Models page. */
export const ADD_MODELS = {
  title: "Add models",
  lead: "Pick what a provider serves, or type the ids. A model added is never verified: verify it before a graph may take it.",
  providers: "Providers",
  noProvider: "No enabled provider: add or enable one first.",
  tabs: { provider: "From the provider", type: "Type it" },
  search: "Search served models",
  servedModels: "Served models",
  inCatalog: "in the catalog",
  windowHint: "The window the provider reports for it now: the model takes it when added",
  selectAll: (n: number) => `Select all new (${n})`,
  servesNone: "It lists no model.",
  noMatch: "No served model matches the search.",
  reading: "Reading what it serves…",
  cannotList: (why: string) => `It cannot list its models now (${why}): type their ids instead.`,
  typeLabel: "Model ids",
  typeHint: "One per line, as the provider serves them (google/gemma-3).",
  typedAlready: (ids: string) => `Already in the catalog: ${ids}`,
  scope: "Scope",
  add: (n: number) => (n === 0 ? "Add models" : `Add ${plural(n, "model")}`),
  adding: "Adding…",
  nothing: "Tick a model, or type an id, to add it",
  atMost: (n: number) => `At most ${n} at a time`,
  pickProvider: "Pick a provider on the left",
  fileTitle: "Model file",
  fileLead: "The whole catalog as YAML, to carry it from one stack to another. Never a key.",
};

export const MODEL_EDITOR = {
  label: "Name",
  labelPlaceholder: "My server",
  idPlaceholder: "my-server",
  context: "Context",
  maxOutput: "Max output",
  tokensHint: "Tokens; empty when unknown.",
  /** Where the window comes from, under the Context field. */
  window: {
    provider: "From the provider: « Test » refreshes it when the provider reports another.",
    po: "Set by you: « Test » never changes it. Empty it to take the provider's.",
    unknown: "Unknown: the provider reports none. Type it, or « Test » the provider (LM Studio: once the model is loaded).",
  },
  capabilities: "Capabilities",
  quirks: "Quirks",
  quirksReading: "Reading the quirks the API knows…",
  quirksUnread: "The quirks the API knows could not be read: only this model's own are shown.",
  priceIn: "Price in",
  priceOut: "Price out",
  priceHint: "Per million tokens.",
  currency: "Currency",
  scope: "Scope",
  params: "Parameters",
  paramsHint: "A JSON object sent with each call.",
  enabled: "Enabled",
  enabledLine: "A graph may take it once its verification passed.",
  problems: {
    count: "A whole number of tokens",
    price: "A decimal number",
    currency: "Three capital letters (USD)",
    params: "A JSON object",
  },
};

export const MODEL_FILE = {
  export: "Export model file",
  exporting: "Exporting…",
  exportHint: "models.yaml: providers and models, never a key.",
  import: "Import a model file",
  choose: "Choose a file",
  noFile: "No file chosen",
  paste: "or paste its YAML here",
  run: "Import file",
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
  windowSource: { provider: " · from the provider", po: " · set by you", unknown: "" },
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
  changeHint: (graph: string) => `Choose the model of ${graph}`,
  openModel: "Open the model",
  fromDefault: "environment default",
  setHere: "set here",
  dialog: {
    title: (name: string) => `Model of ${name}`,
    lead: (does: string) => `${does ? `${does} ` : ""}A change applies to its next run; a run in progress keeps its model.`,
    search: "Search models",
    models: "Models",
    defaultOption: "Environment default",
    defaultHint: (label: string) => `Follows the environment: ${label} and its default model`,
    defaultModel: "default",
    current: "current",
    noMatch: "No model matches the search.",
    noModel: "No model to choose: add one on the Models page.",
    use: "Use this model",
    isCurrent: "It runs on this model now",
    pick: "Pick a model",
  },
};
