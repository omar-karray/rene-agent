/**
 * Typed client for copilot-api. Same origin: Traefik routes /api to the API.
 * `request()` is shared with the developer console (app/console/_lib/api.ts); `api` holds the product endpoints.
 */
import { parseHealth, type HealthReport, type LlmHealth } from "./health";
import type {
  BugTriage,
  Feature,
  Ranking,
  RunStatus,
  ScorePatch,
  StoryAction,
  StoryOutcome,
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

const lensQuery = (lens: string | null) => (lens ? `?lens=${encodeURIComponent(lens)}` : "");

export const api = {
  /** Overall status and one row per dependency; 200 or 503 with the same body. */
  health: async (): Promise<HealthReport> => parseHealth(await request<unknown>("/health", { dataStatuses: [503] })),
  /** Active LLM provider, every provider's health and the replay store. */
  llmHealth: () => request<LlmHealth>("/health/llm"),

  /** Every theme, largest first, with its counts, its feature request and up to three quotes. */
  themes: () => request<Theme[]>("/themes"),
  /** The feature requests (a `bug` one goes to triage, never to a story). */
  features: () => request<Feature[]>("/features"),
  /** Every bug request with its severity (S1–S3) and the facts behind it, most severe first. */
  triage: () => request<BugTriage[]>("/triage"),

  /** The current ranking under a lens (none: plain account count). */
  ranking: (lens: string | null) => request<Ranking>(`/prioritize${lensQuery(lens)}`),
  /** Starts a prioritize run (model calls): 202 with its id, 409 while it or an analysis runs. */
  runPrioritize: () => request<{ run_id: number }>("/prioritize/run", { method: "POST" }),
  /** The last prioritize run and whether it still runs: follow it at `/runs/{run_id}/trace`. */
  prioritizeStatus: () => request<RunStatus>("/prioritize/run"),
  /** The PO's override of one request; answers the whole new ranking under the same lens. */
  overrideScore: (featureId: number, patch: ScorePatch, lens: string | null) =>
    request<Ranking>(`/features/${featureId}/score${lensQuery(lens)}`, jsonBody("PATCH", patch)),

  /** Drafts a story (one model call) and pauses for the PO's review: nothing is written to Plane. */
  draftStory: (featureRequestId: number) =>
    request<StoryOutcome>("/stories/draft", jsonBody("POST", { feature_request_id: featureRequestId })),
  story: (storyId: number) => request<StoryView>(`/stories/${storyId}`),
  /** The PO's decision; `story` (the edits) comes with `approve` only. Approve is the only path to Plane. */
  resumeStory: (storyId: number, action: StoryAction, story?: UserStory) =>
    request<StoryOutcome>(`/stories/${storyId}/resume`, jsonBody("POST", story ? { action, story } : { action })),
};
