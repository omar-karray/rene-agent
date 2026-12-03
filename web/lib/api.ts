/**
 * Typed client for copilot-api. Same origin: Traefik routes /api to the API.
 * `request()` is shared with the developer console (app/console/_lib/api.ts); `api` holds the product endpoints.
 */
import { parseHealth, type HealthReport, type LlmHealth } from "./health";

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
  const detail =
    typeof body === "object" && body !== null && "detail" in body && typeof body.detail === "string"
      ? body.detail
      : `HTTP ${response.status}${isData ? " (invalid JSON)" : ""}`;
  throw new ApiError(response.status, detail);
}

export const api = {
  /** Overall status and one row per dependency; 200 or 503 with the same body. */
  health: async (): Promise<HealthReport> => parseHealth(await request<unknown>("/health", { dataStatuses: [503] })),
  /** Active LLM provider, every provider's health and the replay store. */
  llmHealth: () => request<LlmHealth>("/health/llm"),
};
