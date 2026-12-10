/** Typed client for Results (api/app/bench/routes/results.py): the pass across sets, and the comparison. */
import { request } from "@/lib/api";
import type { Results, Versus, VersusArgs } from "./types";

const BENCH = "/console/bench";

function sessionsQuery(ids: readonly number[] | null): string {
  return ids?.length ? `?${new URLSearchParams({ sessions: ids.join(",") })}` : "";
}

export function compareQuery(args: VersusArgs): string {
  if ("a" in args) return `?${new URLSearchParams({ a: String(args.a), b: String(args.b) })}`;
  return sessionsQuery(args.sessions);
}

export const resultsApi = {
  /** The sessions given, or (null) the target's default pass. */
  results: (ids: readonly number[] | null) => request<Results>(`${BENCH}/results${sessionsQuery(ids)}`),
  compare: (args: VersusArgs) => request<Versus>(`${BENCH}/results/compare${compareQuery(args)}`),
};
