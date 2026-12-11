/** Typed client for Results (api/app/bench/routes/results.py): the pass across sets, and the comparison; the PO's
 * grade scale as the API serves it (never redeclared here). */
import { request } from "@/lib/api";
import type { Results } from "@/lib/bench-results";
import type { Versus, VersusArgs } from "@/lib/bench-versus";

const BENCH = "/console/bench";

function sessionsQuery(ids: readonly number[] | null): string {
  return ids?.length ? `?${new URLSearchParams({ sessions: ids.join(",") })}` : "";
}

/** Two to four sessions go as the API's `sides`, packed in slot order (A first); model against model as `sessions`. */
export function compareQuery(args: VersusArgs): string {
  if ("sides" in args) return `?${new URLSearchParams({ sides: args.sides.join(",") })}`;
  return sessionsQuery(args.sessions);
}

export const resultsApi = {
  /** The sessions given, or (null) the target's default pass. */
  results: (ids: readonly number[] | null) => request<Results>(`${BENCH}/results${sessionsQuery(ids)}`),
  compare: (args: VersusArgs) => request<Versus>(`${BENCH}/results/compare${compareQuery(args)}`),
};

/** The PO's scale, the grading module's (one query key for the whole page). */
export { useGradeScale } from "../grading/scale";
