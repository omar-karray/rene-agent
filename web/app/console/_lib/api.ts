/** Typed client for the console endpoints of copilot-api (same origin: Traefik routes /api to the API). */
import { ApiError, jsonBody, request } from "@/lib/api";
import { idPath } from "@/lib/llm-catalog";

export type Status = "ok" | "degraded" | "down" | "planned";
export type Layer = "edge" | "apps" | "data" | "integrations" | "ai";

export type Component = {
  id: string;
  name: string;
  layer: Layer;
  role: string;
  status: Status;
  latency_ms: number | null;
  version: string | null;
  url: string | null;
  details: Record<string, string>;
};

export type Overview = { components: Component[]; active_llm: string; counts: Record<Status, number> };

export type GraphEdge = { source: string; target: string; conditional: boolean };
export type GraphView = { name: string; summary: string; nodes: string[]; edges: GraphEdge[]; mermaid: string };
/** One node of a run, from the step recorder (TC.3). Runs recorded before TC.3 have no `steps`. */
export type StepStats = { node: string; runs: number; seconds: number; llm_calls: number; errors: number };
export type RunView = {
  id: number;
  graph: string;
  provider: string | null;
  model: string | null;
  started_at: string;
  finished_at: string | null;
  seconds: number | null;
  stats: Record<string, unknown> & { steps?: StepStats[] };
};
export type ThemeView = { id: number; label: string; summary: string; size: number };
export type DataView = {
  feedback: number;
  processed: number;
  embedded: number;
  flagged: number;
  by_channel: Record<string, number>;
  by_kind: Record<string, number>;
  in_themes: number;
  themes: ThemeView[];
};

/** One model call of a run, as the provider received it and as it answered (TC.4). */
export type CallView = {
  id: number;
  seq: number;
  node: string;
  model: string | null;
  system_sha: string | null;
  messages: { role: string; content: string }[];
  response: string | null;
  error: string | null;
  input_tokens: number | null;
  output_tokens: number | null;
  seconds: number;
  /** The prompt files the call used (TC.8): its node's instructions, then any sent as a message (the retry). */
  prompts?: string[];
};
export type CallsPage = { graph?: string | null; total: number; calls: CallView[] };
/** The instructions of a call as rendered and sent, stored once per distinct text (TC.4). */
export type SystemPromptView = { sha: string; text: string };

/** One logged model call, with what the Runs tab needs to open it (TC.8). */
export type CallRef = { call_id: number; run_id: number; graph: string; node: string; seq: number; at: string };
/** A prompt file and where it is used (api/app/console/prompt_usage.py), with its calls from the call log. */
export type PromptSummary = {
  name: string;
  version: string | null; // null: the retry, sent as is (no header)
  history: string[];
  scope: "graph" | "shared" | "eval";
  graph: string | null;
  nodes: string[];
  sent_as: "instructions" | "message";
  schema_name: string | null;
  note: string;
  matched_by: "node" | "message" | null; // null: outside the call log (the eval baseline)
  calls: number | null;
  last_call: CallRef | null;
};
export type SlotView = {
  name: string;
  part: "system" | "user";
  untrusted: boolean; // in the user part: data, never instructions (rule 11)
  customer: boolean; // customer text, or text written from it
  source: string | null;
  delimiter: string | null; // the tag it sits in, or "message" when it is the whole message
};
export type PromptDetail = PromptSummary & {
  system: string | null;
  user: string;
  slots: SlotView[];
  output_schema: Record<string, unknown> | null;
  recent_calls: CallRef[];
};

/** Where the Runs tab opens a run (and one node's calls): `/console/runs?run=61&node=read_feedback`. */
export function runHref(run: number, node?: string): string {
  const query = new URLSearchParams({ run: String(run) });
  if (node) query.set("node", node);
  return `/console/runs?${query}`;
}

/** Where the Prompts page opens a prompt: `/console/prompts?name=read_feedback`. */
export function promptHref(name: string): string {
  return `/console/prompts?name=${encodeURIComponent(name)}`;
}

export type IngestChannel = "email" | "intake" | "comment" | "inapp";
export type ChannelStats = {
  fetched: number;
  new: number;
  skipped: number;
  failed: number;
  archived: number;
  error: string | null;
};
/** An ingest run's report: the `done` event of its trace (`POST /ingest/run` answers 202 with the run id at once). */
export type IngestReport = {
  run_id: number;
  channels: Record<IngestChannel, ChannelStats>;
  total: ChannelStats;
  relayed: number; // staff messages linked to the one account they name (TT.3, ADR-040)
  seconds: number;
};

/** The seed's targets, in `make seed`'s order (api/app/seed/load.py `TARGETS`): the seed run's "nodes". */
export const SEED_TARGETS = ["accounts", "storage", "mailpit", "plane"] as const;
export type SeedTarget = (typeof SEED_TARGETS)[number];
export type SeedTargetReport = {
  target: SeedTarget;
  counts: { what: string; created: number; kept: number }[];
  created: number;
  kept: number;
  seconds: number;
  error: string | null;
};
/** A seed run's report: the `done` event of its trace (`POST /console/seed/run`, api/app/console/seed.py). */
export type SeedReport = {
  run_id: number;
  targets: SeedTargetReport[];
  created: number;
  kept: number;
  failed: SeedTarget[];
  seconds: number;
};

/** `GET /…/run`: the last run of that kind this API process started, and whether it still runs. */
export type RunStatus = { run_id: number | null; running: boolean };
type Started = { run_id: number };

// ── Reset analysis (TC.9, api/app/console/reset.py, domain/reset.py) ────────────────────────────────

/** `grouping`: clear what René grouped and built, keep his readings; `reading`: his readings and vectors too. */
export type ResetScope = "grouping" | "reading";
/** What the dialog chose: the scope, and whether the PO's decisions are forgotten too (ADR-065, off by default). */
export type ResetChoice = { scope: ResetScope; forgetPo: boolean };
export const DEFAULT_RESET: ResetChoice = { scope: "grouping", forgetPo: false };
export type ResetLine = { what: string; count: number | null }; // null: unknown (Plane could not be read)
/** `GET /console/reset?scope=&forget_po=`: the dialog's preview; nothing is changed to build it. */
export type ResetPreview = {
  scope: ResetScope;
  forget_po: boolean;
  clears: ResetLine[];
  keeps: ResetLine[];
  next_analysis: string;
  plane_error: string | null;
};
/** The reset run's "nodes": Plane first (René's own work items), then the database in one transaction. */
export const RESET_NODES = ["plane", "database"] as const;
/** A reset run's report: the `done` event of its trace (`POST /console/reset`). */
export type ResetReport = {
  run_id: number;
  scope: ResetScope;
  forget_po: boolean;
  plane_deleted: string[]; // external ids, `story-12`
  cleared: Record<string, number>;
  seconds: number;
};

// ── Knowledge index (TU.4 lane B1, ADR-052, api/app/console/knowledge.py) ────────────────────────────

/** The rebuild's steps (`NODES` there): the pages read and cut, the new or changed sections embedded, one transaction. */
export const KNOWLEDGE_NODES = ["read_sections", "embed_sections", "save_sections"] as const;
/** A rebuild's report: the `done` event of its trace (`POST /console/knowledge/run`). */
export type KnowledgeReport = {
  run_id: number;
  pages: number;
  chunks: number;
  added: number;
  updated: number; // changed sections (embedded again) and moved ones (vector kept)
  removed: number;
  unchanged: number;
  embedded: number;
  seconds: number;
};
/** The index against its sources now: what a rebuild would do, read without the model (`IndexState`). */
export type KnowledgeIndexCounts = {
  pages: number;
  sections: number; // what the sources give now
  rows: number; // what the table holds
  stale: number; // changed, or only moved
  missing: number;
  orphan: number;
  to_embed: number; // vectors a rebuild would compute
};
/** `GET /console/knowledge/status` (TU.4 B1.1): the Knowledge card's status and its last rebuild, whoever ran it. */
export type KnowledgeIndexStatus = {
  state: "up_to_date" | "stale" | "unavailable";
  index: KnowledgeIndexCounts | null; // null when unavailable
  detail: string | null; // unavailable: why (sources not mounted, table not migrated, database down)
  last: RunView | null;
};

// ── Checks (TC.9, api/app/console/checks.py): the same code as the make targets ─────────────────────

export type CheckName = "model" | "connectors" | "storage" | "database" | "knowledge" | "privacy";
/** `required: false`: shown for information (an inactive provider or backend), never fails the check. */
export type CheckLineView = { name: string; ok: boolean; detail: string; seconds: number | null; required: boolean };
export type CheckReport = {
  check: CheckName;
  target: string; // the make target running the same code
  ok: boolean;
  at: string;
  seconds: number;
  lines: CheckLineView[];
};

// ── Compared with the previous run (TC.9, api/app/console/outcomes.py, domain/run_outcome.py) ───────

export type RunCost = { model_calls: number; retries: number; failed: number; seconds: number };
export type RankedTitle = { rank: number; title: string; rice: number; moscow: string };
export type AnalysisOutcome = {
  graph: "analyze";
  themes: number;
  requests: Record<string, number>;
  bugs_by_severity: Record<string, number>;
  read: number;
  unthemed: number;
  cost: RunCost;
};
export type PrioritizeOutcome = {
  graph: "prioritize";
  lens: string | null;
  candidates: number;
  ranked: number;
  unscored: number;
  set_aside: number;
  top: RankedTitle[];
  cost: RunCost;
};
export type Change = { name: string; before: number | null; after: number | null; delta: number | null };
export type Move = {
  title: string;
  status: "new" | "left" | "moved" | "same";
  rank_before: number | null;
  rank_after: number | null;
  rice_before: number | null;
  rice_after: number | null;
};
export type RunRef = { id: number; started_at: string; finished_at: string };
export type GraphComparison = {
  graph: "analyze" | "prioritize";
  latest: RunRef | null;
  previous: RunRef | null;
  state: "no_run" | "first" | "no_summary" | "compared";
  without_summary: number[];
  outcome: AnalysisOutcome | PrioritizeOutcome | null;
  comparison: { changes: Change[]; ranking: Move[]; lens_changed: boolean } | null;
};

// ── One model per graph (ADR-062, TC.14, `api/app/console/models.py`) ───────────────────────────────────

/** The environment's providers (`LLM_PROVIDER`); a console provider (ADR-121) is any other catalog id. */
export type ModelProvider = "local" | "mistral";
/** A graph's choice: a provider and one of its models (null: its default); `null` as a whole: the environment's. */
export type ModelChoice = { provider: string; model: string | null };
/** A kept eval run's headline rate (0 to 1), as the eval's own code computed it (`api/app/console/eval_scores.py`). */
export type EvalScore = {
  metric: string;
  provider: string;
  model: string | null;
  value: number;
  n: number | null;
  date: string;
  prompt: string | null;
  source: string;
};
export type GraphModel = {
  graph: string;
  /** What its next run uses: an environment provider or a console provider's id. */
  provider: string;
  /** The model chosen in the console; null: the provider's default (`ProviderChoice.model`). */
  model: string | null;
  source: "console" | "default";
  /** What the graph's evals measure; empty: no eval covers it (show nothing). */
  metrics: string[];
  /** The latest run per metric, provider and model; a model absent from it is not measured. */
  scores: EvalScore[];
  /** Runs on this provider alone, with these models (the feedback generator: Mistral, lab models included). */
  only?: ProviderChoice | null;
  /** It needs a model that passed the tool steps of its verification (ADR-121); absent from an older API. */
  tools?: boolean;
  /** It needs a model that passed the JSON step. */
  json_schema?: boolean;
  /** Catalog id (`provider/model`) → why this graph cannot take it; the picker greys those. Empty without the catalog. */
  blocked?: Record<string, string>;
};
export type ProviderChoice = {
  /** An environment provider or a console provider's id. */
  provider: string;
  /** Where it runs, as the console names it (« Mac mini »: `LOCAL_LLM_LABEL`, TC.21); absent from an older API. */
  label?: string;
  /** The default model ("" when unset). */
  model: string;
  /** The models that may be chosen (`MISTRAL_MODELS`; the self-hosted server: its one). */
  models: string[];
  refusal: string | null;
};
export type ModelsView = { default: ModelProvider; providers: ProviderChoice[]; graphs: GraphModel[] };

/** Settings → Providers (TC.21, ADR-078): what configures each provider, read-only. Never a value of a key. */
export type KeyState = {
  /** The canonical `.env` name. */
  name: string;
  set: boolean;
  /** A key or token: shown as « set » at most. */
  secret: boolean;
  /** The legacy name that sets it (`LMSTUDIO_URL`); null: its own name, or unset. */
  via: string | null;
};
export type HealthStatus = "ok" | "unreachable" | "misconfigured" | "model_missing";
export type ProviderView = {
  id: ModelProvider;
  label: string;
  kind: "self-hosted" | "cloud";
  keys: KeyState[];
  /** Without credentials, query or fragment; null when unset. */
  base_url: string | null;
  model: string;
  models: string[];
  /** The lab's extra models (`MISTRAL_LAB_MODELS`, TC.30): the generators and the question workbench only. */
  lab_models: string[];
  configured: boolean;
  /** Its calls are pseudonymised on the way out (every cloud call, rule 12). */
  masked: boolean;
  concurrency: number;
  refusal: string | null;
};
export type EmbeddingsView = {
  backend: "server" | "local";
  model: string;
  /** Whose server answers: its own (`EMBEDDINGS_URL`) or the self-hosted LLM's; null in process. */
  server: "own" | "local" | null;
  base_url: string | null;
  keys: KeyState[];
};
export type ProvidersView = { providers: ProviderView[]; embeddings: EmbeddingsView; apply: string };
export type ProviderCheck = {
  id: ModelProvider;
  status: HealthStatus;
  latency_ms: number | null;
  detail: string;
  /** Every model id the server lists, sorted. */
  served: string[];
  models: { model: string; default: boolean; lab: boolean; served: boolean }[];
  /** `local` with the server backend only. */
  embeddings: {
    model: string;
    server: "own" | "local";
    status: HealthStatus;
    latency_ms: number | null;
    detail: string;
    served: boolean;
  } | null;
};

// ── Providers and the model catalog (ADR-121, lane P, `api/app/kit/console/routes.py`) ────────────────────

export type ProviderProtocol = "openai_compatible" | "mistral";
export type Privacy = "self_hosted" | "third_party";
export type Capability = "tools" | "json_schema" | "vision" | "reasoning";
export const CAPABILITIES: readonly Capability[] = ["tools", "json_schema", "vision", "reasoning"];
/** A quirk's name, as `GET /console/llm/quirks` serves the list (the API's registry is the one source). */
export type Quirk = string;
/** One quirk of the registry: where it acts (`stream`: the raw text; `answer`: a tool turn's answer), its help line. */
export type QuirkInfo = { name: Quirk; stage: "stream" | "answer"; help: string };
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
export type ServedId = { id: string; in_catalog: boolean };
/** « Test connection »: `GET {base}/models` with the provider's key; no text sent, nothing recorded. */
export type Connection = {
  provider: string;
  status: ConnectionStatus;
  latency_ms: number | null;
  detail: string;
  served: ServedId[];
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
  context: number | null;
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
  connection: (id: string) => request<Connection>(`${provider(id)}/connection`),
  models: () => request<CatalogModel[]>(`${LLM}/models`),
  /** Every quirk the API knows, in its registry's order: the model editor's boxes. */
  quirks: () => request<QuirkInfo[]>(`${LLM}/quirks`),
  model: (id: string) => request<CatalogModelDetail>(catalogModel(id)),
  addModels: (providerId: string, servedIds: string[], scope: Scope) =>
    request<AddedModels>(
      `${LLM}/models`,
      jsonBody("POST", { provider_id: providerId, served_ids: servedIds, scope }),
    ),
  editModel: (id: string, body: EditModel) => request<CatalogModelDetail>(catalogModel(id), jsonBody("PATCH", body)),
  verify: (id: string) => request<CatalogModelDetail>(`${catalogModel(id)}/verify`, { method: "POST" }),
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

/** What happened, and who did it (René v2 P4, ADR-064): one event of `activity_event`, as the console lists it. */
export type ActivityActor = "po" | "rene" | "pipeline" | "system";
export type ActivityEvent = {
  id: number;
  at: string;
  type: string;
  actor: ActivityActor;
  /** The signed-in person the gate passed (`Remote-User`), `local` without a gate; a run's events carry its launcher. */
  username: string;
  run_id: number | null;
  thread_id: string | null;
  /** Typed keys: « RUN-281 », « REQ-34 », « CAD-17 »… */
  refs: string[];
  /** Counts and details written by code. */
  data: Record<string, unknown>;
};
export type ActivityPage = {
  events: ActivityEvent[];
  /** The cursor of the next (older) page; null: this is the last one. */
  next_before: number | null;
  usernames: string[];
  types: string[];
  actors: ActivityActor[];
};
/** The feed's filters; each one only when set. `since` / `until`: inclusive days (YYYY-MM-DD). */
export type ActivityFilters = { username: string | null; type: string | null; since: string | null; until: string | null };

function activityQuery(filters: ActivityFilters, before: number | null, limit: number): string {
  const query = new URLSearchParams({ limit: String(limit) });
  if (filters.username) query.set("username", filters.username);
  if (filters.type) query.set("type", filters.type);
  if (filters.since) query.set("since", filters.since);
  if (filters.until) query.set("until", filters.until);
  if (before !== null) query.set("before", String(before));
  return query.toString();
}

export const api = {
  overview: () => request<Overview>("/system/overview"),
  /** The activity feed, newest first, one page from `before` (null: the newest). */
  activity: (filters: ActivityFilters, before: number | null, limit = 100) =>
    request<ActivityPage>(`/console/activity?${activityQuery(filters, before, limit)}`),
  models: () => request<ModelsView>("/console/models"),
  providers: () => request<ProvidersView>("/console/providers"),
  /** `GET {base}/models` on that provider, no customer text: a read of the provider, nothing recorded. */
  checkProvider: (id: ModelProvider) =>
    request<ProviderCheck>(`/console/providers/${encodeURIComponent(id)}/check`, { method: "POST" }),
  /** `null`: back to the environment default. Applies to the graph's next run; 409 with the reason when refused. */
  setModel: (graph: string, choice: ModelChoice | null) =>
    request<GraphModel>(`/console/models/${encodeURIComponent(graph)}`, jsonBody("PUT", choice ?? { provider: null })),
  graphs: () => request<GraphView[]>("/console/graphs"),
  runs: (limit = 30) => request<RunView[]>(`/console/runs?limit=${limit}`),
  data: () => request<DataView>("/console/data"),
  calls: (runId: number, node: string, offset: number, limit: number) =>
    request<CallsPage>(`/console/runs/${runId}/calls?node=${encodeURIComponent(node)}&offset=${offset}&limit=${limit}`),
  /** One call by its number (a line of the live run view, TC.10); null when it is not in the call log. An API older
   * than TC.10 ignores `seq` and answers the run's first call: the number is checked, so that reads as null too. */
  call: async (runId: number, seq: number): Promise<CallView | null> => {
    const page = await request<CallsPage>(`/console/runs/${runId}/calls?seq=${seq}&limit=1`);
    return page.calls.find((c) => c.seq === seq) ?? null;
  },
  systemPrompt: (sha: string) => request<SystemPromptView>(`/console/system-prompts/${sha}`),
  prompts: () => request<PromptSummary[]>("/console/prompts"),
  prompt: (name: string) => request<PromptDetail>(`/console/prompts/${encodeURIComponent(name)}`),
  startSeed: () => request<Started>("/console/seed/run", { method: "POST" }),
  startIngest: () => request<Started>("/ingest/run", { method: "POST" }),
  startAnalysis: () => request<Started>("/analysis/run", { method: "POST" }),
  startPrioritize: () => request<Started>("/prioritize/run", { method: "POST" }),
  seedStatus: () => request<RunStatus>("/console/seed/run"),
  ingestStatus: () => request<RunStatus>("/ingest/run"),
  analysisStatus: () => request<RunStatus>("/analysis/run"),
  prioritizeStatus: () => request<RunStatus>("/prioritize/run"),
  resetPreview: ({ scope, forgetPo }: ResetChoice) =>
    request<ResetPreview>(`/console/reset?${new URLSearchParams({ scope, forget_po: String(forgetPo) })}`),
  startReset: ({ scope, forgetPo }: ResetChoice) =>
    request<Started>("/console/reset", jsonBody("POST", { scope, forget_po: forgetPo })),
  resetStatus: () => request<RunStatus>("/console/reset/run"),
  startKnowledge: () => request<Started>("/console/knowledge/run", { method: "POST" }),
  knowledgeStatus: () => request<RunStatus>("/console/knowledge/run"),
  knowledgeIndex: () => request<KnowledgeIndexStatus>("/console/knowledge/status"),
  checks: () => request<Record<CheckName, CheckReport | null>>("/console/checks"),
  runCheck: (name: CheckName) => request<CheckReport>(`/console/checks/${name}`, { method: "POST" }),
  comparison: () => request<GraphComparison[]>("/console/runs/comparison"),
};
