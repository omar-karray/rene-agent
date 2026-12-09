/** Typed client for the feedback generator's endpoints (TC.7, api/app/seedgen/routes.py): `/console/generate/*`. */
import { jsonBody, request } from "@/lib/api";

export type Channel = "email" | "intake" | "comment" | "inapp";
export const CHANNELS: readonly Channel[] = ["email", "intake", "comment", "inapp"];
export type Kind = "feature_request" | "bug" | "question" | "praise" | "ux" | "churn_risk";
export const KINDS: readonly Kind[] = ["feature_request", "bug", "question", "praise", "ux", "churn_risk"];

/** What the PO asks for. `null` mixes mean "auto": the frozen dataset's. Mixes are weights, not counts. */
export type GenerateSettings = {
  count: number;
  channels: Partial<Record<Channel, number>> | null;
  kinds: Partial<Record<Kind, number>> | null;
  new_company_share: number;
  modules: string[];
  injections: number;
  window_days: number;
  seed: number;
  /** The PO's free instruction for the batch (≤ 500 characters): it steers the model's words, never the plan. */
  instruction: string | null;
};

export type ModuleOption = { id: string; name: string; status: string };
export type Options = {
  modules: ModuleOption[];
  channels: Record<Channel, number>;
  kinds: Record<Kind, number>;
  max_items: number;
  max_injections: number;
  max_window_days: number;
  defaults: GenerateSettings;
  cloud_configured: boolean;
  model: string;
  running: boolean;
};

export const NODES = ["plan", "context", "invent_companies", "draft", "check", "write"] as const;
export type Node = (typeof NODES)[number];
export type JobStep = {
  node: Node;
  status: "waiting" | "running" | "done" | "skipped";
  done: number;
  total: number;
  rounds: number;
  seconds: number;
};
export type Job = {
  running: boolean;
  batch: string | null;
  settings: GenerateSettings | null;
  started_at: string | null;
  seconds: number | null;
  steps: JobStep[];
  error: string | null;
};

export type ReviewStatus = "pending" | "accepted" | "rejected";
export type Labels = {
  id: string;
  channel: Channel;
  account_id: string;
  segment: string;
  author_email: string;
  days_ago: number;
  kind: Kind;
  expected_outcome: string;
  backlog_match: string | null;
  flags: string[];
  sentiment: number;
  urgency: number;
  module: string;
  need: string;
};
export type GenAuthor = { name: string; email: string; role: string; persona: string | null; new: boolean };
export type GenItem = {
  id: string;
  channel: Channel;
  account_id: string;
  account_name: string;
  new_account: boolean;
  author: GenAuthor;
  subject: string | null;
  body: string;
  comment_on: string | null;
  comment_on_title: string | null;
  days_ago: number;
  time: string;
  words: [number, number];
  labels: Labels;
  warnings: string[];
  redrafted: boolean;
  review: { status: ReviewStatus; edited: boolean; at: string | null };
  loaded_at: string | null;
};
export type GenAccount = {
  id: string;
  name: string;
  domain: string;
  industry: string;
  city: string;
  plan: string;
  seats: number;
  segment: string;
  mrr: number;
  contacts: { name: string; role: string; email: string }[];
};
export type Batch = {
  batch: string;
  tag: string;
  created_at: string;
  settings: GenerateSettings;
  provider: string;
  model: string;
  prompts: Record<string, string>;
  usage: { calls: number; input_tokens: number | null; output_tokens: number | null };
  seconds: number;
  accounts: GenAccount[];
  items: GenItem[];
  dropped: { id: string; channel: Channel; kind: Kind; reasons: string[] }[];
};
export type BatchSummary = {
  batch: string;
  created_at: string;
  model: string;
  items: number;
  accepted: number;
  rejected: number;
  pending: number;
  loaded: number;
  dropped: number;
  new_accounts: number;
};
export type Count = { written: number; already: number };
/** The ingest a load starts by itself (TC.13): its run to follow, or why none started. */
export type IngestStart = { run_id: number | null; refused: string | null };
export type LoadReport = {
  batch: string;
  accounts: Count;
  email: Count;
  intake: Count;
  comment: Count;
  inapp: Count;
  loaded: string[];
  next: string;
  ingest: IngestStart;
};
export type ReviewUpdate = { status: ReviewStatus; subject?: string; body?: string };

const base = "/console/generate";

export const generateApi = {
  options: () => request<Options>(`${base}/options`),
  start: (settings: GenerateSettings) => request<{ batch: string }>(base, jsonBody("POST", settings)),
  job: () => request<Job>(`${base}/job`),
  batches: () => request<BatchSummary[]>(`${base}/batches`),
  batch: (id: string) => request<Batch>(`${base}/batches/${encodeURIComponent(id)}`),
  review: (batch: string, item: string, update: ReviewUpdate) =>
    request<GenItem>(
      `${base}/batches/${encodeURIComponent(batch)}/items/${encodeURIComponent(item)}`,
      jsonBody("PUT", update),
    ),
  load: (batch: string) =>
    request<LoadReport>(`${base}/batches/${encodeURIComponent(batch)}/load`, { method: "POST" }),
};
