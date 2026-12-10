/**
 * René's figures across several groups at once, as Results' tables draw them (TC.34a, restored from the old
 * `lib/bench-trace.ts` and `lib/bench-versus.ts`): one column per model (code's gates, the owner's gates) or per side of
 * the comparison (the tools, the intent's routes, code's refusals). Built on the one-group rows of `summary-model.ts`;
 * each group's figures are René's summary (`asSummary`), or absent (« — »). Every number is the API's; here only
 * picking and ordering. No network, no DOM.
 */
import { REFUSAL_CHECKS, type RefusalCheck } from "./trace-model";
import { codeGateRows, refusalRows, type AnswerAt, type CodeGates, type Gate, type ReneSummary, type ToolCount } from "./summary-model";
import { RESULTS } from "./results-words";
import { SUMMARY } from "./summary-words";

export type Columns = Record<string, ReneSummary | null>;

export type GateRow = { key: string; label: string; hint: string; values: Record<string, string> };

/** Code's gates: one row per figure, one column per key (the models, in `keys`' order); « — » where a key has none. */
export function codeGateTable(keys: readonly string[], columns: Columns): GateRow[] {
  const first = keys.map((k) => columns[k]).find((s): s is ReneSummary => s !== null && s !== undefined);
  if (!first) return [];
  return codeGateRows(first.code_gates).map((row) => ({
    key: row.key,
    label: row.label,
    hint: row.hint,
    values: Object.fromEntries(
      keys.map((k) => {
        const mine = columns[k] ? codeGateRows(columns[k].code_gates).find((r) => r.key === row.key) : undefined;
        return [k, mine?.value ?? SUMMARY.none];
      }),
    ),
  }));
}

export type RefusalCell = { attempts: number; answers: number; questions: AnswerAt[] };
export type RefusalTableRow = { check: RefusalCheck; label: string; hint: string; total: number; cells: Record<string, RefusalCell> };

/** Answer attempts refused per check: one row per check in code's order, zeros included, each key's attempts,
 * answers and the answers to open. */
export function refusalTable(keys: readonly string[], columns: Columns): RefusalTableRow[] {
  return REFUSAL_CHECKS.map((check) => {
    const cells: Record<string, RefusalCell> = {};
    for (const k of keys) {
      const found = columns[k] ? refusalRows(columns[k].code_gates).find((r) => r.check === check) : undefined;
      cells[k] = { attempts: found?.attempts ?? 0, answers: found?.answers ?? 0, questions: found?.questions ?? [] };
    }
    const total = Object.values(cells).reduce((n, c) => n + c.attempts, 0);
    return { check, label: SUMMARY.check[check], hint: SUMMARY.checkHint[check], total, cells };
  });
}

/** « 2 calls refused · 3 attempts refused · 1 fallback »: one model's gates in one area, in a cell; « clean » when
 * code refused nothing there; « — » with no figures. */
export function areaGateText(g: CodeGates | undefined | null): string {
  if (!g) return SUMMARY.none;
  const attempts = g.refusals.reduce((n, r) => n + r.attempts, 0);
  const parts = [];
  if (g.refused_calls) parts.push(RESULTS.callsRefused(g.refused_calls));
  if (attempts) parts.push(RESULTS.attemptsRefused(attempts));
  if (g.fallbacks) parts.push(RESULTS.fallbacks(g.fallbacks));
  return parts.length ? parts.join(" · ") : RESULTS.clean;
}

/** The owner's gates as a table: the first column's gates name the rows; each key's gate of that name in its cell. */
export function gateTable(keys: readonly string[], columns: Columns): { gate: Gate; cells: Record<string, Gate | null> }[] {
  const first = keys.map((k) => columns[k]).find((s): s is ReneSummary => s !== null && s !== undefined);
  return (first?.gates ?? []).map((gate) => ({
    gate,
    cells: Object.fromEntries(keys.map((k) => [k, columns[k]?.gates.find((g) => g.name === gate.name) ?? null])),
  }));
}

export type ToolRow = { name: string; cells: Record<string, ToolCount | null>; total: number };

/** Every tool any key called, the most used first (every key together). */
export function toolTable(keys: readonly string[], columns: Columns): ToolRow[] {
  const rows = new Map<string, ToolRow>();
  for (const k of keys) {
    for (const c of columns[k]?.tools.calls ?? []) {
      const row = rows.get(c.name) ?? { name: c.name, cells: Object.fromEntries(keys.map((x) => [x, null])), total: 0 };
      row.cells[k] = c;
      row.total += c.ran + c.refused;
      rows.set(c.name, row);
    }
  }
  return [...rows.values()].sort((x, y) => y.total - x.total || x.name.localeCompare(y.name));
}

/** « invented figure 2 · link 1 »: the answers refused per check on one side; « none ». */
export function refusedPerCheck(g: CodeGates): string {
  return (
    REFUSAL_CHECKS.map((c) => [c, g.refusals.find((r) => r.check === c)?.answers ?? 0] as const)
      .filter(([, n]) => n > 0)
      .map(([c, n]) => `${SUMMARY.check[c]} ${n}`)
      .join(" · ") || RESULTS.none
  );
}
