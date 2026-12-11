// « Results »' pure helpers (lib/bench-results.ts): colours by model, the headline with the PO's grades, what keeps a
// pass from being whole, the rows of each chart, the selection. `node --test` strips the types; no network, no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  anyRunning,
  gradeCounts,
  gradeMean,
  gradeParts,
  incompleteLines,
  missRows,
  modelColors,
  parseSessionIds,
  percent,
  secs,
  sourceLine,
  speedRows,
  tiles,
  trendRows,
  unansweredLine,
  type GradeStats,
  type GradeStep,
  type ModelRef,
  type Rates,
  type Results,
} from "./bench-results.ts";

const GEMMA = "local:vendor/gemma-test";
const MEDIUM = "mistral:mistral-medium-test";
const SCALE: GradeStep[] = [
  { value: 1, label: "Wrong" },
  { value: 2, label: "Partial" },
  { value: 3, label: "OK, could do better" },
  { value: 4, label: "OK" },
  { value: 5, label: "Excellent" },
];
const NO_GRADES: GradeStats = { answered: 0, graded: 0, mean: null, counts: {}, good_share: null };

function model(key: string): ModelRef {
  const [provider, full] = key.split(":");
  return { key, provider, model: full, name: full.split("/").pop() as string, variants: ["v2.3"] };
}

function rates(passed: number, partial: number, failed: number, notAnswered = 0, running = 0, grades = NO_GRADES): Rates {
  const judged = passed + partial + failed;
  return {
    tally: { passed, partial, failed, unscored: running, unchecked: 0, not_answered: notAnswered ? { provider: notAnswered } : {} },
    asked: judged + notAnswered + running,
    answered: judged,
    judged,
    pass_rate: judged ? passed / judged : null,
    pass_or_partial_rate: judged ? (passed + partial) / judged : null,
    grades,
  };
}

function coverage(answered: number, notAnswered = 0, running = 0, unasked = 0) {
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

const GRADED: GradeStats = { answered: 10, graded: 8, mean: 3.875, counts: { "5": 2, "4": 5, "1": 1 }, good_share: 0.875 };

function session(id: number, setId: string, area: string) {
  return {
    session_id: id,
    set_id: setId,
    name: `gemma-test-${id}`,
    description: null,
    model: GEMMA,
    area,
    source: "golden:knowledge",
    version: 3,
    created_at: "2026-12-08T10:00:00Z",
  };
}

function results(extra: Partial<Results> = {}): Results {
  return {
    selection: {
      mode: "default",
      line: "golden v3 · latest session of each model on each area",
      sessions: [session(112, "qs-a", "wiki et docs"), session(113, "qs-b", "comptages")],
      missing: [],
    },
    models: [model(GEMMA), model(MEDIUM)],
    summary: {
      [GEMMA]: { ...rates(8, 1, 1, 0, 0, GRADED), model: GEMMA, timeouts: 0 },
      [MEDIUM]: { ...rates(5, 0, 1, 4), model: MEDIUM, timeouts: 0 },
    },
    areas: [
      { session_id: 112, set_id: "qs-a", area: "wiki et docs", version: 3, models: { [GEMMA]: rates(4, 1, 0), [MEDIUM]: rates(1, 0, 0, 4) } },
      { session_id: 113, set_id: "qs-b", area: "comptages", version: 3, models: { [GEMMA]: rates(4, 0, 1), [MEDIUM]: rates(4, 0, 1) } },
    ],
    layers: [],
    why: {
      [GEMMA]: [
        { check: "figures", count: 2, questions: [{ session_id: 113, question_id: "q02", answer_id: 9, area: "comptages", verdict: "fail" }] },
        { check: "tool", count: 1, questions: [] },
      ],
      [MEDIUM]: [{ check: "tool", count: 3, questions: [] }],
    },
    speed: {
      [GEMMA]: { answers: 10, p50: 12.34, p95: 40, mean: 15, timeouts: 0, input_tokens: 12000, output_tokens: 900, input_per_answer: 1200, output_per_answer: 90 },
      [MEDIUM]: { answers: 6, p50: 3.2, p95: 8, mean: 4, timeouts: 0, input_tokens: null, output_tokens: null, input_per_answer: null, output_per_answer: null },
    },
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

test("a model keeps its colour by provider, never by its rank in the selection", () => {
  const both = modelColors([model(GEMMA), model(MEDIUM)]);
  const alone = modelColors([model(MEDIUM)]);
  assert.equal(both.get(GEMMA), "model-1");
  assert.equal(both.get(MEDIUM), "model-2");
  assert.equal(alone.get(MEDIUM), "model-2");
  const three = modelColors([model(GEMMA), model("local:other-local"), model(MEDIUM)]);
  assert.equal(three.get("local:other-local"), "model-other");
  assert.equal(three.get(MEDIUM), "model-2");
});

test("rates and seconds read plainly, a dash when there is nothing", () => {
  assert.equal(percent(0.8333), "83%");
  assert.equal(percent(null), "—");
  assert.equal(secs(12.345), "12.3 s");
  assert.equal(secs(null), "—");
});

test("the headline tile per model: rate over judged, answered x/y, median, tokens per answer, the PO's grade", () => {
  const [gemma, medium] = tiles(results(), SCALE);
  assert.deepEqual(
    [gemma.name, gemma.passRate, gemma.passLine, gemma.answered, gemma.median, gemma.tokens, gemma.grade],
    ["gemma-test", "80%", "8 of 10 judged", "10/10", "12.3 s", "1,200 in · 90 out per answer", "3.9"],
  );
  assert.deepEqual(gemma.grades, {
    graded: "graded 8 of 10",
    counts: [
      { value: 5, label: "Excellent", count: 2 },
      { value: 4, label: "OK", count: 5 },
      { value: 1, label: "Wrong", count: 1 },
    ],
    share: "88% at 4+",
  });
  assert.deepEqual([medium.passRate, medium.answered, medium.notAnswered, medium.tokens, medium.grade, medium.grades], [
    "83%",
    "6/10",
    4,
    "tokens not reported",
    "—",
    null,
  ]);
});

test("the grades read from the API's scale: best first, each with its word, grades never given left out", () => {
  assert.deepEqual(
    gradeCounts(GRADED, SCALE).map((g) => [g.value, g.label, g.count]),
    [
      [5, "Excellent", 2],
      [4, "OK", 5],
      [1, "Wrong", 1],
    ],
  );
  assert.equal(gradeMean(GRADED), "3.9");
  assert.equal(gradeParts(NO_GRADES, SCALE), null);
  // The scale not read yet: the counts wait, the rest is said.
  assert.deepEqual(gradeParts(GRADED, []), { graded: "graded 8 of 10", counts: [], share: "88% at 4+" });
});

test("the banner names how many were not answered, the cause and what to do", () => {
  assert.equal(
    unansweredLine(results()),
    "4 answers not answered: mistral-medium-test out of credits (402); ask them again from the workbench",
  );
  assert.equal(unansweredLine(results({ unanswered: [] })), null);
  const two = results({
    unanswered: [
      { model: MEDIUM, kind: "provider", cause: "out of credits (402)", count: 4, questions: [] },
      { model: GEMMA, kind: "timeout", cause: "timed out", count: 1, questions: [] },
    ],
  });
  assert.match(unansweredLine(two) ?? "", /^5 answers not answered: 4 mistral-medium-test out of credits \(402\), 1 gemma-test timed out;/);
});

test("an incomplete pass says what is missing beside what was not answered", () => {
  const r = results({
    selection: { ...results().selection, missing: ["classement"] },
    coverage: { [GEMMA]: { sessions: [112, 113], missing: [] }, [MEDIUM]: { sessions: [112], missing: [113] } },
    completeness: [
      { session_id: 112, area: "wiki et docs", models: { [GEMMA]: coverage(4, 0, 1) } },
      { session_id: 113, area: "comptages", models: { [GEMMA]: coverage(3, 0, 0, 2) } },
    ],
  });
  assert.deepEqual(incompleteLines(r), [
    "No session yet on classement",
    "mistral-medium-test has no session on the set of #113",
    "2 questions never asked to a model",
    "1 answer still running",
  ]);
  assert.equal(anyRunning(r), true);
  assert.deepEqual(incompleteLines(results()), []);
  assert.equal(anyRunning(results()), false);
});

test("why it missed: checks across models, the most failed first, named by the target's labels", () => {
  const rows = missRows(results(), { tool: "tool choice", figures: "figures stated" });
  assert.deepEqual(
    rows.map((r) => [r.check, r.label, r.total, r.counts[GEMMA] ?? 0, r.counts[MEDIUM] ?? 0]),
    [
      ["tool", "tool choice", 4, 1, 3],
      ["figures", "figures stated", 2, 2, 0],
    ],
  );
  assert.equal(rows[1].questions[GEMMA][0].question_id, "q02");
  assert.equal(missRows(results())[0].label, "tool"); // no label: its own name
});

test("speed: the median and p95 groups, one value per model", () => {
  const [p50, p95] = speedRows(results());
  assert.deepEqual([p50.stat, p50.values[GEMMA], p50.values[MEDIUM]], ["p50", 12.34, 3.2]);
  assert.deepEqual([p95.stat, p95.values[MEDIUM]], ["p95", 8]);
});

test("the trend: one row per version, a model's percent where it has a point, none elsewhere", () => {
  const point = (version: number, rate: number | null, partial = false) => ({
    version,
    pass_rate: rate,
    passed: 0,
    judged: 0,
    sessions: [],
    partial,
    missing: partial ? ["comptages"] : [],
  });
  const rows = trendRows(
    results({
      trend: [
        { model: GEMMA, points: [point(1, 0.5), point(3, 0.8125, true)] },
        { model: MEDIUM, points: [point(3, 0.9)] },
      ],
    }),
  );
  assert.deepEqual(
    rows.map((r) => [r.label, r.values[GEMMA], r.values[MEDIUM]]),
    [
      ["v1", 50, null],
      ["v3", 81.3, 90],
    ],
  );
  assert.equal(rows[1].points[GEMMA].partial, true);
  assert.deepEqual(trendRows(results({ trend: undefined })), []);
});

test("session ids are read from a typed list, refused when one is not an id", () => {
  assert.deepEqual(parseSessionIds("112, 113 114,112"), [112, 113, 114]);
  assert.equal(parseSessionIds("112, abc"), null);
  assert.equal(parseSessionIds("138:a"), null); // a deck is no side any more (ADR-120)
  assert.deepEqual(parseSessionIds("  "), []);
});

test("the source line says how the sessions were chosen and names them", () => {
  assert.equal(
    sourceLine(results()),
    "golden v3 · latest session of each model on each area · reads 2 sessions (gemma-test-112 #112, gemma-test-113 #113) · every number counted by code from the stored answers",
  );
});
