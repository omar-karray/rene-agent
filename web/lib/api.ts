/**
 * Typed client for copilot-api. Same origin: Traefik routes /api to the API.
 * `request()` is shared with the developer console (app/console/_lib/api.ts); `api` holds the product endpoints.
 */
import type { ChangeVia, ChangeView, DecisionAction, ProposalView, TargetType } from "./changes";
import { parseHealth, type ActiveLlm, type HealthReport, type LlmHealth, type StorageBackend, type StorageHealth } from "./health";
import type {
  BugTriage,
  EvidencePage,
  CustomerRequest,
  FeedbackDetail,
  FeedbackItem,
  InsightsSummary,
  Ranking,
  RequestDetail,
  RunStatus,
  ScorePatch,
  StoryAction,
  StoryListItem,
  StoryOutcome,
  StoryStatus,
  StoryView,
  Theme,
  UserStory,
} from "./product";

/** A non-2xx answer (status set) or an unreadable body. Network failures stay the fetch TypeError. */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export type RequestOptions = RequestInit & {
  /**
   * Non-2xx statuses whose JSON body is an answer, not a failure. `/health` answers 503 with the full report when
   * the system is down: that report is what the page must show.
   */
  dataStatuses?: readonly number[];
};

export async function request<T>(path: string, { dataStatuses = [], ...init }: RequestOptions = {}): Promise<T> {
  const response = await fetch(`/api${path}`, { cache: "no-store", ...init });
  const body: unknown = await response.json().catch(() => undefined);
  const isData = response.ok || dataStatuses.includes(response.status);
  // A 503 without JSON is Traefik saying the API is gone, not the API's own report.
  if (isData && body !== undefined) return body as T;
  throw new ApiError(response.status, errorDetail(body) ?? `HTTP ${response.status}${isData ? " (invalid JSON)" : ""}`);
}

/** The API's `detail`: a string, or FastAPI's list of validation errors (`[{loc, msg}]`) joined in one line. */
function errorDetail(body: unknown): string | null {
  if (typeof body !== "object" || body === null || !("detail" in body)) return null;
  const { detail } = body;
  if (typeof detail === "string") return detail;
  if (!Array.isArray(detail)) return null;
  const lines = detail.map((d: { loc?: unknown[]; msg?: unknown }) =>
    [Array.isArray(d.loc) ? d.loc.slice(1).join(".") : "", typeof d.msg === "string" ? d.msg : ""]
      .filter(Boolean)
      .join(": "),
  );
  return lines.filter(Boolean).join("; ") || null;
}

/** A JSON request body with its content type. */
export function jsonBody(method: "POST" | "PATCH" | "PUT", body: unknown): RequestInit {
  return { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
}

/** `?lens=…&capacity=…`, each only when set: no lens is a plain count, no capacity is the sprint's. */
function rankingQuery(lens: string | null, capacity: number | null): string {
  const params = new URLSearchParams();
  if (lens) params.set("lens", lens);
  if (capacity !== null) params.set("capacity", String(capacity));
  const query = params.toString();
  return query ? `?${query}` : "";
}

/** What a feedback list shows: a theme's members, or the ids an evidence list cites. */
export type FeedbackFilter = { theme: number } | { ids: readonly number[] };
const MAX_IDS = 50; // the API's bound

function feedbackQuery(filter: FeedbackFilter): string {
  const params = new URLSearchParams();
  if ("theme" in filter) params.set("theme", String(filter.theme));
  else filter.ids.slice(0, MAX_IDS).forEach((id) => params.append("ids", String(id)));
  return params.toString();
}

export const api = {
  /** Overall status and one row per dependency; 200 or 503 with the same body. */
  health: async (): Promise<HealthReport> => parseHealth(await request<unknown>("/health", { dataStatuses: [503] })),
  /** Every provider's health and whether it can be chosen, the defaults, the replay switch and store. */
  llmHealth: () => request<LlmHealth>("/health/llm"),
  /** The demo fallback, for every graph and the chat at once (ADR-062); a run already started keeps its model. */
  setReplay: (on: boolean) => request<{ replay: boolean; active: ActiveLlm }>("/llm/replay", jsonBody("PUT", { on })),
  /** Both storage backends and the active one. */
  storageHealth: () => request<StorageHealth>("/health/storage"),
  /** Switches the storage backend at runtime (demo fallback). */
  setStorage: (backend: StorageBackend) =>
    request<{ active: StorageBackend }>("/storage/active", jsonBody("PUT", { backend })),

  /** Every theme, largest first, with its counts, its requests (one per kind at most) and up to three quotes. */
  themes: () => request<Theme[]>("/themes"),
  /** The requests, both kinds (a `bug` one goes to triage, never to a story). */
  requests: () => request<CustomerRequest[]>("/requests"),
  /** One theme as the list shows it, for its own page; 404 when unknown. */
  theme: (id: number) => request<Theme>(`/themes/${id}`),
  /** One request with its theme, backlog match, rank (under `lens`) or severity, and stories; 404 when unknown. */
  requestDetail: (id: number, lens: string | null) =>
    request<RequestDetail>(`/requests/${id}${lens ? `?${new URLSearchParams({ lens })}` : ""}`),
  /** One page of a request's evidence, newest first, each row with its stored quote, and the total. */
  requestEvidence: (id: number, offset: number, limit: number) =>
    request<EvidencePage>(`/requests/${id}/evidence?${new URLSearchParams({ offset: String(offset), limit: String(limit) })}`),
  /** Every bug request with its severity (S1–S3) and the facts behind it, most severe first. */
  triage: () => request<BugTriage[]>("/triage"),
  /** The counts above the theme cards and « À regarder », in the API's order. */
  insightsSummary: () => request<InsightsSummary>("/insights/summary"),
  /** One feedback, whole, with its account, themes, request and source. */
  feedback: (id: number) => request<FeedbackDetail>(`/feedback/${id}`),
  /** A theme's members or the cited ids (at most 50), newest first. */
  feedbackList: (filter: FeedbackFilter) => request<FeedbackItem[]>(`/feedback?${feedbackQuery(filter)}`),

  /** The current ranking under a lens (none: plain account count) and a capacity (none: the sprint's). */
  ranking: (lens: string | null, capacity: number | null) =>
    request<Ranking>(`/prioritize${rankingQuery(lens, capacity)}`),
  /** Starts a prioritize run (model calls): 202 with its id, 409 while it or an analysis runs. */
  runPrioritize: () => request<{ run_id: number }>("/prioritize/run", { method: "POST" }),
  /** The last prioritize run and whether it still runs: follow it at `/runs/{run_id}/trace`. */
  prioritizeStatus: () => request<RunStatus>("/prioritize/run"),
  /** The PO's override of one request; answers the whole new ranking under the same lens and capacity. */
  overrideScore: (requestId: number, patch: ScorePatch, lens: string | null, capacity: number | null) =>
    request<Ranking>(`/requests/${requestId}/score${rankingQuery(lens, capacity)}`, jsonBody("PATCH", patch)),

  /**
   * Drafts, critiques (INVEST) and estimates a story, then pauses for the PO's review: synchronous, 3 to 7 model
   * calls (about a minute). Nothing is written to Plane.
   */
  draftStory: (requestId: number) =>
    request<StoryOutcome>("/stories/draft", jsonBody("POST", { request_id: requestId })),
  /** The stories, newest first, optionally of one status; `waiting` says which wait for the PO. */
  stories: (status?: StoryStatus) =>
    request<StoryListItem[]>(status ? `/stories?status=${status}` : "/stories"),
  story: (storyId: number) => request<StoryView>(`/stories/${storyId}`),
  /** The PO's decision; `story` (the edits) comes with `approve` only. Approve is the only path to Plane. */
  resumeStory: (storyId: number, action: StoryAction, story?: UserStory) =>
    request<StoryOutcome>(`/stories/${storyId}/resume`, jsonBody("POST", story ? { action, story } : { action })),

  /** The PO's own title for a request or a theme (ADR-063): applied at once, logged, undoable. 422: title refused. */
  rename: (type: TargetType, id: number, title: string) =>
    request<ChangeView>(`/${type === "request" ? "requests" : "themes"}/${id}/rename`, jsonBody("POST", { title })),
  /** A target's change log (`REQ-34`, `TH-12`), newest first. */
  changes: (target: string) => request<ChangeView[]>(`/changes?${new URLSearchParams({ target })}`),
  /** « Annuler »: the entry's inverse, by code; 409 with the reason when it cannot be undone now. */
  undoChange: (entryId: number, via: ChangeVia = "screen") =>
    request<ChangeView>(`/changes/${entryId}/undo`, jsonBody("POST", { via })),
  /** A change René proposed in the chat. */
  proposal: (id: number) => request<ProposalView>(`/proposals/${id}`),
  /** The PO's decision on it; `title` with `edit` only. A second decision answers the first. */
  decideProposal: (id: number, action: DecisionAction, title?: string) =>
    request<ProposalView>(`/proposals/${id}/decision`, jsonBody("POST", title === undefined ? { action } : { action, title })),
};
