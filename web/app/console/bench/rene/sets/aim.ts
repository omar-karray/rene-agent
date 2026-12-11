/**
 * How René's generator form aims a set, as pure functions: the layers' counts dealt in the eval's mix, the layers the
 * picked categories serve, and the generator's job read as the shared progress view reads a run. Code-made, tested.
 */
import type { RunSummary, StepState } from "@/lib/run-trace";
import type { Category, CategoryOption, Job, Layer, LayerOption } from "./api";

/** A layer's slider goes up to this many questions. */
export const SLIDER_MAX = 10;

/** `n` questions in proportion to the eval's mix, by largest remainder (as the API deals weights). */
export function dealCounts(auto: Record<Layer, number>, n: number): Record<Layer, number> {
  const entries = Object.entries(auto) as [Layer, number][];
  const total = entries.reduce((a, [, w]) => a + w, 0);
  if (total === 0) return Object.fromEntries(entries.map(([k]) => [k, 0])) as Record<Layer, number>;
  const shares = entries.map(([k, w]) => [k, (n * w) / total] as const);
  const counts = Object.fromEntries(shares.map(([k, s]) => [k, Math.floor(s)])) as Record<Layer, number>;
  const left = n - Object.values(counts).reduce((a, b) => a + b, 0);
  [...shares]
    .sort((a, b) => b[1] - Math.floor(b[1]) - (a[1] - Math.floor(a[1])))
    .slice(0, left)
    .forEach(([k]) => (counts[k] += 1));
  return counts;
}

/** The two count maps agree on every layer of `b`. */
export const sameCounts = (a: Record<Layer, number>, b: Record<Layer, number>) =>
  (Object.keys(b) as Layer[]).every((k) => (a[k] ?? 0) === b[k]);

/** Every layer at 0: the « None » preset. */
export const noCounts = (layers: LayerOption[]) => Object.fromEntries(layers.map((l) => [l.id, 0])) as Record<Layer, number>;

/** The sum of the counts. */
export const countOf = (counts: Record<Layer, number>) => Object.values(counts).reduce((a, b) => a + b, 0);

/** The layers the picked categories' questions are dealt in; null: no category picked, every layer. */
export function servedLayers(categories: CategoryOption[], picked: Category[] | null | undefined): Set<Layer> | null {
  if (!picked) return null;
  return new Set(categories.filter((c) => picked.includes(c.id)).flatMap((c) => c.layers));
}

/** The counts with every layer the categories do not serve at 0 (the API refuses them above 0). */
export function withinServed(counts: Record<Layer, number>, served: Set<Layer> | null): Record<Layer, number> {
  if (served === null) return counts;
  return Object.fromEntries((Object.entries(counts) as [Layer, number][]).map(([k, n]) => [k, served.has(k) ? n : 0])) as Record<Layer, number>;
}

/** A picked category whose questions are follow-ups: the set then needs follow-ups above 0. */
export const needsFollowUps = (categories: CategoryOption[], picked: Category[] | null | undefined) =>
  !!picked && categories.some((c) => c.follow_ups && picked.includes(c.id));

/** Toggles one id in a picked list kept in `order`; none left is null (« all »). */
export function toggled<T extends string>(picked: readonly T[] | null, id: T, order: readonly T[]): T[] | null {
  const next = new Set(picked ?? []);
  if (next.has(id)) next.delete(id);
  else next.add(id);
  const ordered = order.filter((x) => next.has(x));
  return ordered.length ? ordered : null;
}

/** The generator's job as the shared progress view reads a run: the questions written are the progress bar. */
export function jobSummary(job: Job): RunSummary {
  const writing = job.steps.find((s) => s.node === "write_questions");
  const failed = job.error !== null && !job.running;
  return {
    graph: "questiongen",
    steps: job.steps.map((s) => {
      const state: StepState = failed && s.status === "running" ? "failed" : s.status;
      return { id: s.node, state, seconds: s.seconds, calls: 0, items: s.total > 1 ? { done: s.done, total: s.total } : null };
    }),
    progress: writing && writing.total > 0 ? { done: writing.done, total: writing.total } : null,
    calls: 0,
    failedCalls: 0,
    end: job.running
      ? null
      : job.error
        ? { type: "error", at: 0, detail: job.error }
        : job.set
          ? { type: "done", at: 0, report: {} }
          : null,
  };
}
