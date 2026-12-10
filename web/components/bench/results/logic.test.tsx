/** Results' pure helpers, ported from lib/bench-results.test.ts and lib/bench-versus.test.ts (a side is now a session):
 * colours by provider, the headline, what keeps a pass from being whole, each chart's rows, the selection, the
 * comparison's wording and its picker. */
import assert from "node:assert/strict";
import { test } from "node:test";
import { SCALE } from "../fixtures";
import { modelColors, sideColors } from "./colors";
import { GEMMA, MEDIUM, coverage, grades, model, results, tally, versus } from "./fixtures";
import { gradeCounts, gradesLine, percent, secs } from "./format";
import { anyRunning, incompleteLines, missRows, parseSessionIds, sourceLine, speedRows, tiles, trendRows, unansweredLine } from "./pass";
import { changedIn, chartRows, diffLine, groupDiff, parseSide, rate, sideVerdicts, tallyLine, verdictsLine, versusArgs } from "./versus";

test("a model keeps its colour by provider, never by its rank in the selection", () => {
  const both = modelColors([model(GEMMA), model(MEDIUM)]);
  assert.equal(both.get(GEMMA), "model-1");
  assert.equal(both.get(MEDIUM), "model-2");
  assert.equal(modelColors([model(MEDIUM)]).get(MEDIUM), "model-2");
  const three = modelColors([model(GEMMA), model("local:other-local"), model(MEDIUM)]);
  assert.equal(three.get("local:other-local"), "model-other");
  assert.equal(three.get(MEDIUM), "model-2");
});

test("rates, seconds and grades read plainly, a dash or nothing when there is nothing", () => {
  assert.equal(percent(0.8333), "83%");
  assert.equal(percent(null), "—");
  assert.equal(secs(12.345), "12.3 s");
  assert.equal(secs(null), "—");
  assert.equal(gradesLine(grades(5, 3.8, 10)), "mean 3.8 · 80 % at 4+ · graded 5 of 10");
  assert.equal(gradesLine(grades()), null);
  assert.equal(gradeCounts(grades(5, 3.8), SCALE), "😞 0 · 😕 0 · 😐 1 · 🙂 4 · 🤩 0");
});

test("the headline tile per model: rate over judged, answered x/y, median, tokens per answer, the PO's grades", () => {
  const [gemma, medium] = tiles(results());
  assert.deepEqual(
    [gemma.name, gemma.passRate, gemma.passLine, gemma.answered, gemma.median, gemma.tokens, gemma.variants],
    ["gemma-test", "80%", "8 of 10 judged", "10/10", "12.3 s", "1,200 in · 90 out", ["v2.6"]],
  );
  assert.equal(gemma.grades.mean, 3.8);
  assert.deepEqual([medium.passRate, medium.answered, medium.notAnswered, medium.tokens], ["83%", "6/10", 4, null]);
});

test("the banner names how many were not answered, the cause and where to ask them again", () => {
  assert.equal(unansweredLine(results()), "4 answers not answered: mistral-medium-test out of credits (402); ask them again from their session");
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
      { session_id: 112, area: "wiki et docs", models: { [GEMMA]: coverage(4, 0, 1), [MEDIUM]: coverage(3, 0, 0, 2) } },
      { session_id: 113, area: "comptages", models: { [GEMMA]: coverage(5), [MEDIUM]: coverage(0, 0, 0, 5) } },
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

test("why it missed: checks across models, the most failed first, labelled by the target when it can", () => {
  const rows = missRows(results(), { tool: "tool choice" });
  assert.deepEqual(
    rows.map((r) => [r.check, r.label, r.total, r.counts[GEMMA] ?? 0, r.counts[MEDIUM] ?? 0]),
    [
      ["tool", "tool choice", 4, 1, 3],
      ["figures", "figures", 2, 2, 0],
    ],
  );
  assert.equal(rows[1].questions[GEMMA][0].question_id, "q02");
});

test("speed: the median and p95 groups, one value per model", () => {
  const [p50, p95] = speedRows(results());
  assert.deepEqual([p50.stat, p50.label, p50.values[GEMMA], p50.values[MEDIUM]], ["p50", "median (p50)", 12.34, 3.2]);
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

test("session ids are read from a typed list or the URL, refused when one is not an id", () => {
  assert.deepEqual(parseSessionIds("112, 113 114,112"), [112, 113, 114]);
  assert.deepEqual(parseSessionIds("7,9"), [7, 9]);
  assert.equal(parseSessionIds("112, abc"), null);
  assert.deepEqual(parseSessionIds("  "), []);
  assert.deepEqual(parseSessionIds(null), []);
});

test("the source line says how the sessions were chosen and which", () => {
  assert.equal(
    sourceLine(results()),
    "golden v3 · latest session of each model on each area · reads 2 sessions (#112, #113) · every number counted by code from the stored answers",
  );
});

// ── The comparison ──

test("each side wears its model's token, by provider; one provider takes both tokens in order", () => {
  assert.deepEqual(sideColors([{ provider: "local" }, { provider: "mistral" }]), { a: "model-1", b: "model-2" });
  assert.deepEqual(sideColors([{ provider: "mistral" }, { provider: "local" }]), { a: "model-2", b: "model-1" });
  assert.deepEqual(sideColors([{ provider: "local" }, { provider: "local" }]), { a: "model-1", b: "model-2" });
  assert.deepEqual(sideColors([{ provider: "mistral" }, { provider: null }]), { a: "model-1", b: "model-2" });
});

test("the difference reads side B against side A, the counts that moved only", () => {
  assert.equal(diffLine({ passed: 5, partial: 0, failed: -3, not_answered: 0 }), "+5 pass, −3 fail");
  assert.equal(diffLine({ passed: 0, partial: 0, failed: 0, not_answered: 0 }), "no difference");
  assert.equal(tallyLine(tally(8, 2, 1, 1)), "8 pass · 2 partial · 1 fail · 1 not answered");
  assert.equal(groupDiff(versus().groups[0]), "−1 pass, +1 fail");
});

test("the chart draws a pass rate per side and group, none where a side judged nothing", () => {
  const rows = chartRows(versus());
  assert.deepEqual(
    rows.map((r) => [r.name, r.a, r.b]),
    [
      ["comptages", 100, 50],
      ["wiki", null, 100],
    ],
  );
  assert.equal(rate(rows[0].group.b), "50%");
  assert.equal(rate(rows[1].group.a), "—");
  assert.deepEqual(
    changedIn(rows[0].group).map((q) => q.label),
    ["q02"],
  );
});

test("a side is a plain session id; the old `138:a` form is refused", () => {
  assert.equal(parseSide(" #138 "), 138);
  assert.equal(parseSide("138"), 138);
  assert.equal(parseSide("138:a"), null);
  assert.equal(parseSide("gemma"), null);
});

test("model against model follows the top selection; two runs asks nothing until both sides are chosen", () => {
  assert.deepEqual(versusArgs("models", null, { a: 1, b: 2 }), { sessions: null });
  assert.deepEqual(versusArgs("models", [], null), { sessions: null });
  assert.deepEqual(versusArgs("models", [12, 14], null), { sessions: [12, 14] });
  assert.equal(versusArgs("runs", [12, 14], null), null);
  assert.deepEqual(versusArgs("runs", [12, 14], { a: 7, b: 9 }), { a: 7, b: 9 });
});

test("two sides' verdicts read side by side with their letters, never as a before and an after", () => {
  const moved = versus().changed[0];
  assert.deepEqual(sideVerdicts(moved), [
    { side: "a", verdict: "pass" },
    { side: "b", verdict: "fail" },
  ]);
  assert.equal(verdictsLine(moved), "A pass / B fail");
  assert.equal(verdictsLine({ ...moved, b: null }), "A pass / B —");
});
