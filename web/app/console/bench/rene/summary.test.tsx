/** René's figures over a group, rendered on fake data: the gates, the eval's figures, code's gates with the answers
 * each refusal was, tool use and routes; an older shape falls back to the JSON. */
import assert from "node:assert/strict";
import { test } from "node:test";
import { renderToStaticMarkup } from "react-dom/server";
import { GEMMA, MEDIUM, results } from "@/components/bench/results/fixtures";
import { TargetFigures } from "@/components/bench/results/bench-results";
import { TargetProvider } from "@/components/bench/target";
import { RENE } from "./renderer";
import { ReneSummary } from "./summary";
import { reneFigures } from "./summary-fixtures";
import { codeGateRows, countText, metricRows, refusalRows, routesLine, share, toolCell } from "./summary-model";

test("counts and shares read plainly, a dash with nothing to count over", () => {
  assert.equal(share(3, 40), "3 (8%)");
  assert.equal(share(0, 40), "0");
  assert.equal(share(1, 0), "—");
  assert.equal(countText([8, 10]), "8/10");
  assert.equal(countText([0, 0]), "—");
});

test("the eval's figures leave out what had nothing to count, never the answered line", () => {
  const rows = metricRows(reneFigures().metrics);
  const keys = rows.map((r) => r.key);
  assert.ok(keys.includes("answered") && keys.includes("off_topic"));
  assert.ok(!keys.includes("leaks") && !keys.includes("identity"));
  assert.equal(rows.find((r) => r.key === "tokens")?.value, "12,000 · not reported");
});

test("code's gates: each figure over its own denominator; refusals per check in code's order, zeros included", () => {
  const g = reneFigures().code_gates;
  const rows = Object.fromEntries(codeGateRows(g).map((r) => [r.key, r.value]));
  assert.equal(rows.calls, "24 (3 by code)");
  assert.equal(rows.refused_calls, "2 in 1 answer");
  assert.equal(rows.recorded, "8 of 10");
  assert.equal(rows.retried, "1 (13%)");
  assert.deepEqual(
    refusalRows(g).map((r) => [r.check, r.attempts]),
    [
      ["invented_figure", 3],
      ["computing", 0],
      ["link", 0],
      ["story_form", 0],
      ["other", 0],
    ],
  );
});

test("tools and routes, in words", () => {
  const [themes, simulate] = reneFigures().tools.calls;
  assert.equal(toolCell(themes), "12 ran · 3 by code · 1 empty");
  assert.equal(toolCell(simulate), "1 ran · 2 refused");
  assert.equal(routesLine({ simulation: 2, agent: 8 }), "code's simulation 2 · the agent loop 8");
  assert.equal(routesLine({}), "no route recorded");
});

test("the summary draws its four parts, the refused answers listed by session and question", () => {
  const html = renderToStaticMarkup(<ReneSummary figures={reneFigures()} />);
  for (const part of ["Gates", "René&#x27;s figures", "Code&#x27;s gates", "Tools"]) assert.match(html, new RegExp(`aria-label="${part}"`));
  assert.match(html, /✗ 80%/);
  assert.match(html, /invented figure/);
  assert.match(html, /#112 q04 · #113 q07/);
  assert.match(html, /get_themes/);
  assert.match(html, /objects 5\/6 · simulation 3\/4/);
});

test("Results draws René's summary in each model's column through his renderer", () => {
  const r = results({ target: { [GEMMA]: reneFigures(), [MEDIUM]: null } });
  const html = renderToStaticMarkup(
    <TargetProvider renderer={RENE}>
      <TargetFigures r={r} />
    </TargetProvider>,
  );
  assert.match(html, /René&#x27;s figures/);
  assert.match(html, /aria-label="Code&#x27;s gates"/);
  assert.match(html, /No figure for this model/);
});

test("no figures say so; figures of another shape show as JSON", () => {
  assert.match(renderToStaticMarkup(<ReneSummary figures={null} />), /No figure/);
  assert.match(renderToStaticMarkup(<ReneSummary figures={{ other: 1 }} />), /&quot;other&quot;: 1/);
});
