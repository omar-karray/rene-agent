/**
 * The analysis run as Analyse follows it (TT.8): its status (`GET /analysis/run`) and the report its trace's `done`
 * event carries. Same `request()` as every product call. The console starts runs (app/console/_lib/api.ts).
 */
import { request } from "./api";
import type { RunStatus } from "./product";
import type { ProviderLimitView } from "./provider-limit";

/** The `done` report of an analysis run, the fields Analyse reads (api/app/analysis/graphs/runner.py `AnalysisReport`). */
export type AnalyzeReport = {
  pending: number;
  extracted: number;
  /** Ids of the themes this run created. */
  themes: number[];
  /** Theme id → feedback that joined that existing theme this run. */
  joined: Record<string, number>;
  stopped: string | null;
  /** The provider's rate limit or quota when that stopped it (rev 3); absent from an older API. */
  stopped_limit?: ProviderLimitView | null;
};

export const analysisRuns = {
  /** Whether an analysis runs now, and its id. */
  status: () => request<RunStatus>("/analysis/run"),
};

/** The analysis report from a trace's `done` event, or null (an `error` end, or an older API). */
export function analyzeReport(report: Record<string, unknown>): AnalyzeReport | null {
  if (!Array.isArray(report.themes) || typeof report.extracted !== "number") return null;
  return report as unknown as AnalyzeReport;
}
