/** Typed client for the step evals (api/app/evalruns/routes.py): `/console/evals/*`, TC.32. */
import { jsonBody, request } from "@/lib/api";
import type { CaseList, Comparison, EvalKind, LaunchBody, LocalJobs, RunDetail, RunSummary } from "@/lib/eval-runs";

export const evalsApi = {
  kinds: () => request<EvalKind[]>("/console/evals/kinds"),
  cases: (kind: string) => request<CaseList>(`/console/evals/kinds/${encodeURIComponent(kind)}/cases`),
  local: () => request<LocalJobs>("/console/evals/local"),
  launch: (body: LaunchBody) => request<RunSummary>("/console/evals/runs", jsonBody("POST", body)),
  stop: (id: number) => request<RunSummary>(`/console/evals/runs/${id}/stop`, { method: "POST" }),
  runs: (kind: string) => request<RunSummary[]>(`/console/evals/runs?kind=${encodeURIComponent(kind)}`),
  run: (id: number) => request<RunDetail>(`/console/evals/runs/${id}`),
  compare: (before: number, after: number) =>
    request<Comparison>(`/console/evals/compare?before=${before}&after=${after}`),
};
