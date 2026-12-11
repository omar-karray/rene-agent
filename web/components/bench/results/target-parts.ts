/**
 * What the system under test draws itself in Results, across several groups at once (ADR-120): its gates with a column
 * per model, what code refused on the way (per model, per area), and the tools each side of the comparison ran. The
 * renderer port draws one group (`Summary`); these draw the old Results tab's multi-column tables, so they are handed
 * to `BenchResults` by the page that plugs the target in (René's: `app/console/bench/rene/results-parts.tsx`). Left
 * out, Results draws the target's one-group `Summary` per model and per side instead.
 */
import type { ComponentType, ReactNode } from "react";
import type { Results } from "@/lib/bench-results";
import type { SideKey, Versus } from "@/lib/bench-versus";

export type ResultsParts = {
  /** Beside « By layer »: the target's gates, one column per model. */
  Gates?: ComponentType<{ results: Results }>;
  /** After « Why it missed »: what code did on the answers' way, one column per model and one row per area. */
  CodeGates?: ComponentType<{ results: Results; onOpen: (session: number, question: string | null) => void }>;
  /** In the comparison, under « What changed »: what each side's answers did (René: tools, routes, refusals), one
   * column per side (`keys`: two to four, in slot order). */
  VersusTools?: ComponentType<{ versus: Versus; keys: readonly SideKey[]; sideName: (side: SideKey) => ReactNode }>;
};
