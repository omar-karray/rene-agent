/**
 * The step evals as the console reads them (TC.32, ADR-095): the shapes of `/console/evals/*` (api/app/evalruns/) and
 * the pure helpers of the Utilities page. Every number shown is the API's (computed by the eval's code); here only
 * formatting, grouping, the launch body and the console's own refusal before asking.
 */

export type EvalProvider = "local" | "mistral";
export type EvalStatus = "running" | "done" | "failed" | "stopped" | "interrupted";
export type EvalSource = "make" | "console" | "import";
export type Unit = "rate" | "number" | "ratio";
export type Better = "higher" | "lower";
export type Change = "gained" | "lost" | "same" | "new" | "gone" | "unscored";

export type HeadlineValue = {
  key: string;
  label: string;
  unit: Unit;
  better: Better | null;
  /** A ratio's found / total; null: the run does not hold it. */
  value: number | null;
  /** A ratio as written: [found, total]. */
  pair?: number[] | null;
};

export type RunSummary = {
  id: number;
  kind: string;
  provider: EvalProvider | null;
  model: string | null;
  prompts: string[];
  params: Record<string, unknown>;
  source: EvalSource;
  status: EvalStatus;
  started_at: string;
  finished_at: string | null;
  seconds: number | null;
  revision: string | null;
  usage: Record<string, unknown>;
  error: string | null;
  export: string | null;
  headlines: HeadlineValue[];
  cases: number;
};

/** One case over a run's rounds: `ok` of `of` scored rounds (a failed call is scored in none). */
export type CaseOutcome = { id: string; ok: number; of: number; rounds: number };

export type RunDetail = RunSummary & {
  summary: Record<string, unknown>;
  results: Record<string, unknown>[];
  outcomes: CaseOutcome[];
};

export type HeadlineDelta = {
  key: string;
  label: string;
  unit: Unit;
  better: Better | null;
  before: number | null;
  after: number | null;
  delta: number | null;
  reading: "better" | "worse" | "same" | null;
};

export type CaseChange = { id: string; before: CaseOutcome | null; after: CaseOutcome | null; change: Change };

export type Comparison = {
  kind: string;
  before: RunSummary;
  after: RunSummary;
  prompts_changed: boolean;
  model_changed: boolean;
  headlines: HeadlineDelta[];
  cases: CaseChange[];
};

export type EvalKind = {
  id: string;
  group: string;
  title: string;
  measures: string;
  cost: string;
  calls_per_case: number;
  /** Empty: the kind calls no chat model. */
  providers: EvalProvider[];
  repeat: boolean;
  limit: boolean;
  default_limit: number | null;
  cases_file: string | null;
  /** null: measured on the live data. */
  cases: number | null;
  /** With its local provider (or always, embeddings only): the one-local-job rule applies. */
  loads_local: boolean;
  make: string;
  exports: string;
  headlines: string[];
  latest: RunSummary | null;
};

export type CaseNote = { id: string; why: string; sample: boolean };
export type CaseList = { kind: string; file: string | null; cases: CaseNote[] };
export type LocalJobs = { jobs: string[]; refusal: string | null };

/** What the Run form holds: text inputs as typed, read by `launchBody`. */
export type LaunchForm = { provider: EvalProvider | null; repeat: string; limit: string };
export type LaunchBody = { kind: string; provider?: EvalProvider; repeat?: number; limit?: number | "all" };

/** The kinds by group, in the catalogue's order (the API's). */
export function groupKinds(kinds: EvalKind[]): { group: string; kinds: EvalKind[] }[] {
  const groups: { group: string; kinds: EvalKind[] }[] = [];
  for (const kind of kinds) {
    const last = groups.at(-1);
    if (last?.group === kind.group) last.kinds.push(kind);
    else groups.push({ group: kind.group, kinds: [kind] });
  }
  return groups;
}

export function defaultForm(kind: EvalKind): LaunchForm {
  return { provider: kind.providers[0] ?? null, repeat: "1", limit: "" };
}

/**
 * The body of `POST /console/evals/runs`: only what the kind takes, a default left out (one round, every case), so
 * the run records the parameters the PO chose and nothing else. A field that is not a number is an error, said.
 */
export function launchBody(kind: EvalKind, form: LaunchForm): LaunchBody | { error: string } {
  const body: LaunchBody = { kind: kind.id };
  if (kind.providers.length > 0) {
    if (form.provider === null) return { error: "Choose a provider." };
    body.provider = form.provider;
  }
  if (kind.repeat && form.repeat.trim() !== "" && form.repeat.trim() !== "1") {
    const repeat = Number(form.repeat);
    if (!Number.isInteger(repeat) || repeat < 1 || repeat > 10) return { error: "Repeat: a whole number from 1 to 10." };
    body.repeat = repeat;
  }
  const limit = form.limit.trim();
  if (kind.limit && limit !== "") {
    if (limit === "all") body.limit = "all";
    else {
      const n = Number(limit);
      if (!Number.isInteger(n) || n < 1) return { error: "Limit: a whole number of cases, or « all »." };
      body.limit = n;
    }
  }
  return body;
}

/** The model calls a launch will make, when the cases are counted (the live-data kinds say theirs in `cost`). */
export function plannedCalls(kind: EvalKind, body: LaunchBody): number | null {
  if (kind.calls_per_case === 0) return 0;
  if (kind.cases === null) return null;
  const limit = body.limit ?? kind.default_limit ?? "all";
  const cases = limit === "all" ? kind.cases : Math.min(limit, kind.cases);
  return Math.round(kind.calls_per_case * cases * (body.repeat ?? 1));
}

/** Whether this launch would load the self-hosted server: then the one-local-job rule holds it back. */
export function loadsLocal(kind: EvalKind, provider: EvalProvider | null): boolean {
  return kind.providers.length === 0 ? kind.loads_local : kind.loads_local && provider === "local";
}

/** The console's refusal before asking (the API checks again, under its lock): null when the launch may go. */
export function localRefusal(kind: EvalKind, provider: EvalProvider | null, local: LocalJobs | undefined): string | null {
  if (!loadsLocal(kind, provider) || local === undefined || local.jobs.length === 0) return null;
  return local.refusal ?? `The self-hosted server is busy: ${local.jobs.join(", ")}.`;
}

/** A headline as read: a rate or a ratio in percent (a ratio with its found / total), a number as is. */
export function formatValue(value: number | null, unit: Unit, pair?: number[] | null): string {
  if (value === null) return "–";
  if (unit === "number") return Number.isInteger(value) ? String(value) : value.toFixed(2);
  const percent = `${(value * 100).toFixed(1)} %`;
  return unit === "ratio" && pair && pair.length === 2 ? `${percent} (${pair[0]}/${pair[1]})` : percent;
}

/** A delta in points for a rate or a ratio, in units for a number; signed. */
export function formatDelta(delta: number | null, unit: Unit): string {
  if (delta === null) return "–";
  const sign = delta > 0 ? "+" : delta < 0 ? "−" : "±";
  const size = Math.abs(delta);
  if (unit === "number") return `${sign}${Number.isInteger(size) ? size : size.toFixed(2)}`;
  return `${sign}${(size * 100).toFixed(1)} pts`;
}

/** « 12 calls · 41 s » from what the runner recorded; empty when it recorded nothing. */
export function usageLine(run: Pick<RunSummary, "usage" | "seconds">): string {
  const parts: string[] = [];
  const calls = run.usage.calls;
  if (typeof calls === "number") parts.push(`${calls} call${calls === 1 ? "" : "s"}`);
  if (run.seconds !== null) parts.push(run.seconds < 90 ? `${Math.round(run.seconds)} s` : `${(run.seconds / 60).toFixed(1)} min`);
  return parts.join(" · ");
}

/** The parameters a run was launched with, as make would say them (« repeat 3 · limit 4 »). */
export function paramsLine(params: Record<string, unknown>): string {
  return Object.entries(params)
    .map(([key, value]) => `${key.replace(/_/g, " ")} ${String(value)}`)
    .join(" · ");
}

export function isActive(status: EvalStatus): boolean {
  return status === "running";
}

/** Only a run the console started is stopped from it; one started by make stops in its terminal. */
export function canStop(run: Pick<RunSummary, "status" | "source">): boolean {
  return run.status === "running" && run.source === "console";
}

/** Two runs picked to compare: a third pick drops the oldest pick. */
export function togglePick(picked: number[], id: number): number[] {
  if (picked.includes(id)) return picked.filter((p) => p !== id);
  return [...picked, id].slice(-2);
}

/** The pair in time order (before, after), or null until two runs of the list are picked. */
export function comparePair(picked: number[], runs: RunSummary[]): { before: number; after: number } | null {
  if (picked.length !== 2) return null;
  const found = picked.map((id) => runs.find((r) => r.id === id)).filter((r): r is RunSummary => r !== undefined);
  if (found.length !== 2) return null;
  const [a, b] = found.sort((x, y) => x.started_at.localeCompare(y.started_at) || x.id - y.id);
  return { before: a.id, after: b.id };
}
