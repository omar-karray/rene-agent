/**
 * The live-demo simulator (TS.4, api/app/simulate_routes.py) and the two runs Insights chains after it: the agent's
 * own ingest and analysis, started the way the console starts them. Same `request()` as every product call.
 */
import { jsonBody, request } from "./api";
import type { RunStatus } from "./product";

/** A signal the simulator can play, and what it writes (shown in the dialog before the click). */
export type SimSignal = {
  id: string;
  /** French, as the theme the analysis should find. */
  label: string;
  intake: number;
  inapp: number;
  accounts: string[];
};
export type SimulateStatus = { enabled: boolean; signals: SimSignal[] };
/** `written`: created by this click; `already`: found in place and left untouched (a second click writes nothing). */
export type InjectReport = { signal: string; written: { intake: number; inapp: number }; already: number };
/** The `done` report of an analysis run, the fields Insights reads (api/app/graphs/analyze.py `AnalyzeReport`). */
export type AnalyzeReport = {
  pending: number;
  extracted: number;
  /** Ids of the themes this run created. */
  themes: number[];
  /** Theme id → feedback that joined that existing theme this run. */
  joined: Record<string, number>;
  stopped: string | null;
};

export const simulate = {
  status: () => request<SimulateStatus>("/simulate"),
  /** 403 when off, 409 while a run goes on, 422 for an unknown signal. */
  inject: (signal: string) => request<InjectReport>("/simulate/inject", jsonBody("POST", { signal })),
  /** No model: pulls the four channels; 409 while an ingest runs. */
  runIngest: () => request<{ run_id: number }>("/ingest/run", { method: "POST" }),
  ingestStatus: () => request<RunStatus>("/ingest/run"),
  /** Model calls on the new feedback only; 409 while an analysis or a prioritize run goes on. */
  runAnalysis: () => request<{ run_id: number }>("/analysis/run", { method: "POST" }),
  analysisStatus: () => request<RunStatus>("/analysis/run"),
};

/** The analysis report from a trace's `done` event, or null (an `error` end, or an older API). */
export function analyzeReport(report: Record<string, unknown>): AnalyzeReport | null {
  if (!Array.isArray(report.themes) || typeof report.extracted !== "number") return null;
  return report as unknown as AnalyzeReport;
}
