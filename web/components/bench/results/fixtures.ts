/**
 * Fake Results and Versus for the render checks and the logic tests: the shapes the API serves, hand-written, no
 * network. Two models on two areas, one of them partly not answered; two sides, one question whose verdicts differ.
 */
import type { GradeStats, GradeStep, ModelRef, Rates, Results } from "@/lib/bench-results";
import type { Cell, Group, SideTally, Versus, VersusQuestion } from "@/lib/bench-versus";

/** A scale as `GET /console/bench/grades` serves it (the test's own, not the API's words). */
export const SCALE: GradeStep[] = [
  { value: 1, label: "wrong" },
  { value: 2, label: "weak" },
  { value: 3, label: "fair" },
  { value: 4, label: "good" },
  { value: 5, label: "great" },
];

export const GEMMA = "local:vendor/gemma-test";
export const MEDIUM = "mistral:mistral-medium-test";

export function model(key: string, variants = ["v2.6"]): ModelRef {
  const [provider, full] = key.split(":");
  return { key, provider, model: full, name: full.split("/").pop() as string, variants };
}

export function grades(graded = 0, mean: number | null = null, answered = graded): GradeStats {
  return {
    answered,
    graded,
    mean,
    counts: graded ? { "1": 0, "2": 0, "3": 1, "4": graded - 1, "5": 0 } : {},
    good_share: graded ? (graded - 1) / graded : null,
  };
}

export function rates(passed: number, partial: number, failed: number, notAnswered = 0, running = 0, g: GradeStats = grades()): Rates {
  const judged = passed + partial + failed;
  return {
    tally: { passed, partial, failed, unscored: running, unchecked: 0, not_answered: notAnswered ? { provider: notAnswered } : {} },
    asked: judged + notAnswered + running,
    answered: judged,
    judged,
    pass_rate: judged ? passed / judged : null,
    pass_or_partial_rate: judged ? (passed + partial) / judged : null,
    grades: g,
  };
}

export function coverage(answered: number, notAnswered = 0, running = 0, unasked = 0) {
  return {
    questions: answered + notAnswered + running + unasked,
    asked: answered + notAnswered + running,
    answered,
    not_answered: notAnswered ? { provider: notAnswered } : {},
    running,
    unasked,
    complete: notAnswered + running + unasked === 0,
  };
}

const SESSION = (id: number, name: string, area: string, modelName: string) => ({
  session_id: id,
  set_id: `qs-${id}`,
  name,
  description: id === 112 ? "tool set v2.6, prompt v18" : null,
  model: modelName,
  area,
  source: "golden:knowledge",
  version: 3,
  created_at: "2026-12-08T10:00:00Z",
});

export function results(extra: Partial<Results> = {}): Results {
  return {
    selection: {
      mode: "default",
      line: "golden v3 · latest session of each model on each area",
      sessions: [SESSION(112, "gemma-wiki-3f9a", "wiki et docs", "vendor/gemma-test"), SESSION(113, "gemma-counts-77b1", "comptages", "vendor/gemma-test")],
      missing: [],
    },
    models: [model(GEMMA), model(MEDIUM, [])],
    summary: {
      [GEMMA]: { ...rates(8, 1, 1, 0, 0, grades(5, 3.8, 10)), model: GEMMA, timeouts: 0 },
      [MEDIUM]: { ...rates(5, 0, 1, 4), model: MEDIUM, timeouts: 0 },
    },
    areas: [
      { session_id: 112, set_id: "qs-112", area: "wiki et docs", version: 3, models: { [GEMMA]: rates(4, 1, 0), [MEDIUM]: rates(1, 0, 0, 4) } },
      { session_id: 113, set_id: "qs-113", area: "comptages", version: 3, models: { [GEMMA]: rates(4, 0, 1), [MEDIUM]: rates(4, 0, 1) } },
    ],
    layers: [{ layer: "objects", models: { [GEMMA]: rates(3, 0, 1), [MEDIUM]: rates(2, 0, 0, 1) } }],
    why: {
      [GEMMA]: [
        { check: "figures", count: 2, questions: [{ session_id: 113, question_id: "q02", answer_id: 9, area: "comptages", verdict: "fail" }] },
        { check: "tool", count: 1, questions: [] },
      ],
      [MEDIUM]: [{ check: "tool", count: 3, questions: [] }],
    },
    speed: {
      [GEMMA]: { answers: 10, p50: 12.34, p95: 40, mean: 15, total: 150, timeouts: 0, input_tokens: 12000, output_tokens: 900, input_per_answer: 1200, output_per_answer: 90 },
      [MEDIUM]: { answers: 6, p50: 3.2, p95: 8, mean: 4, total: 24, timeouts: 0, input_tokens: null, output_tokens: null, input_per_answer: null, output_per_answer: null },
    },
    target: { [GEMMA]: { marker: "gemma-figures" }, [MEDIUM]: null },
    completeness: [
      { session_id: 112, area: "wiki et docs", models: { [GEMMA]: coverage(5), [MEDIUM]: coverage(1, 4) } },
      { session_id: 113, area: "comptages", models: { [GEMMA]: coverage(5), [MEDIUM]: coverage(5) } },
    ],
    coverage: { [GEMMA]: { sessions: [112, 113], missing: [] }, [MEDIUM]: { sessions: [112, 113], missing: [] } },
    complete: false,
    unanswered: [{ model: MEDIUM, kind: "provider", cause: "out of credits (402)", count: 4, questions: [] }],
    trend: [],
    trend_note: null,
    ...extra,
  };
}

export const tally = (passed: number, partial: number, failed: number, not_answered = 0, g: GradeStats = grades()): SideTally => {
  const judged = passed + partial + failed;
  return { passed, partial, failed, not_answered, judged, pass_rate: judged ? passed / judged : null, grades: g };
};

export const cell = (session: number, question: string, verdict: Cell["verdict"], more: Partial<Cell> = {}): Cell => ({
  session_id: session,
  set_id: "qs-1",
  question_id: question,
  answer_id: session * 100 + Number(question.slice(1)),
  model: "local:gemma",
  verdict,
  not_answered: null,
  reasons: verdict === "pass" ? [] : ["figures: 16 missing"],
  grade: null,
  comment: null,
  ...more,
});

export const question = (label: string, a: Cell | null, b: Cell | null, change: string | null): VersusQuestion => ({
  key: `golden:x:${label}`,
  label,
  text: "Combien de retours au thème 72 ?",
  group: "comptages",
  a,
  b,
  change,
});

export function versus(): Versus {
  const moved = question("q02", cell(1, "q02", "pass", { grade: 4, comment: "juste" }), cell(2, "q02", "fail", { grade: 1 }), "A pass / B fail");
  const same = question("q01", cell(1, "q01", "pass"), cell(2, "q01", "pass"), null);
  const empty: Group = { name: "wiki", a: tally(0, 0, 0, 1), b: tally(1, 0, 0), questions: [], changed: [] };
  const group: Group = { name: "comptages", a: tally(2, 0, 0), b: tally(1, 0, 1), questions: [same, moved], changed: [moved.key] };
  return {
    mode: "sessions",
    line: "two sessions",
    sides: [
      { key: "a", label: "gemma-before-1a2b", description: "prompt v18", models: ["local:gemma"], provider: "local", variants: ["v2.6"], sessions: [1] },
      { key: "b", label: "gemma-after-3c4d", description: "prompt v19", models: ["local:gemma"], provider: "local", variants: ["v2.7"], sessions: [2] },
    ],
    group_by: "area",
    totals: { a: tally(2, 0, 0, 1, grades(2, 4.5)), b: tally(2, 0, 1) },
    diff: { passed: 0, partial: 0, failed: 1, not_answered: -1 },
    groups: [group, empty],
    changed: [moved],
    target: { a: { marker: "side-a-figures" }, b: null },
  };
}

/** Four sessions compared (owner, 2026-12-11: « up to 4 sessions in comparison »), as `?sides=1,2,3,4` answers: sides
 * a to d, each one's difference against A counted by the API (`diffs`), its `changed` (drops against A first) and each
 * group's; D was not asked « wiki »'s question (a null cell, its side still present). */
export function versus4(): Versus {
  const v = versus();
  const q = (label: string, group: string, verdicts: Partial<Record<"a" | "b" | "c" | "d", Cell["verdict"]>>, change: string | null): VersusQuestion => ({
    key: `golden:x:${label}`,
    label,
    text: "Combien de retours au thème 72 ?",
    group,
    change,
    ...Object.fromEntries(Object.entries(verdicts).map(([k, verdict], i) => [k, verdict === undefined ? null : cell(i + 1, label, verdict)])),
  });
  const q1 = q("q01", "comptages", { a: "pass", b: "pass", c: "pass", d: "pass" }, null);
  const q2 = q("q02", "comptages", { a: "pass", b: "pass", c: "fail", d: "partial" }, "A pass / B pass / C fail / D partial");
  const q3 = { ...q("q03", "wiki", { a: "fail", b: "pass", c: "fail" }, "A fail / B pass / C fail"), d: null };
  const none = { passed: 0, partial: 0, failed: 0, not_answered: 0, judged: 0, pass_rate: null };
  return {
    ...v,
    line: "four sessions",
    sides: (["a", "b", "c", "d"] as const).map((key, i) => ({ ...v.sides[0], key, label: `gemma-${key}-${i}f0${i}`, description: `prompt v${18 + i}`, sessions: [i + 1] })),
    totals: { a: tally(2, 0, 1), b: tally(3, 0, 0), c: tally(1, 0, 2), d: tally(1, 1, 0) },
    diff: { passed: 1, partial: 0, failed: -1, not_answered: 0 },
    diffs: {
      b: { passed: 1, partial: 0, failed: -1, not_answered: 0 },
      c: { passed: -1, partial: 0, failed: 1, not_answered: 0 },
      d: { passed: -1, partial: 1, failed: -1, not_answered: 0 },
    },
    groups: [
      { name: "comptages", a: tally(2, 0, 0), b: tally(2, 0, 0), c: tally(1, 0, 1), d: tally(1, 1, 0), questions: [q1, q2], changed: [q2.key] },
      { name: "wiki", a: tally(0, 0, 1), b: tally(1, 0, 0), c: tally(0, 0, 1), d: none, questions: [q3], changed: [q3.key] },
    ],
    changed: [q2, q3],
    target: {},
  };
}
