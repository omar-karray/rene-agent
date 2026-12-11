/** René's parts of Results on fake data: his gates and code's gates with a column per model, each side's tools in the
 * comparison, and his folded answer trace while it is read. */
import assert from "node:assert/strict";
import { test } from "node:test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { GEMMA, MEDIUM, results, versus } from "@/components/bench/results/fixtures";
import { ReneAnswerTrace } from "./answer-trace";
import { codeGateTable, gateTable, refusalTable, toolTable } from "./results-model";
import { RENE_RESULTS } from "./results-parts";
import { reneFigures } from "./summary-fixtures";

const draw = (node: ReactNode) => renderToStaticMarkup(<QueryClientProvider client={new QueryClient()}>{node}</QueryClientProvider>);
const noop = () => {};

test("the tables put each model in its column, a model with no figure as a dash", () => {
  const columns = { [GEMMA]: reneFigures(), [MEDIUM]: null };
  const keys = [GEMMA, MEDIUM];
  const gates = gateTable(keys, columns);
  assert.ok(gates.length > 0);
  assert.equal(gates[0].cells[MEDIUM], null);
  const calls = Object.fromEntries(codeGateTable(keys, columns).map((r) => [r.key, r.values]));
  assert.equal(calls.calls[GEMMA], "24 (3 by code)");
  assert.equal(calls.calls[MEDIUM], "—");
  const refused = refusalTable(keys, columns).find((r) => r.check === "invented_figure");
  assert.equal(refused?.cells[GEMMA].attempts, 3);
  assert.equal(refused?.cells[MEDIUM].attempts, 0);
  assert.ok(toolTable(["a", "b"], { a: reneFigures(), b: null }).some((r) => r.name === "get_themes"));
});

test("Results' gates and code's gates: a column per model, the refusals' counts open their answers", () => {
  const r = results({ target: { [GEMMA]: reneFigures(), [MEDIUM]: null } });
  const { Gates, CodeGates } = RENE_RESULTS;
  assert.ok(Gates && CodeGates);
  const gates = draw(<Gates results={r} />);
  assert.match(gates, /gemma-test/);
  assert.match(gates, /mistral-medium-test/);
  assert.match(gates, /✗ 80%/);
  const code = draw(<CodeGates results={r} onOpen={noop} />);
  assert.match(code, /aria-label="Code&#x27;s gates"/);
  assert.match(code, /3 \(2\)/);
  assert.match(code, /wiki et docs/);
});

test("code's gates say nothing when no model has René's figures", () => {
  const { CodeGates } = RENE_RESULTS;
  assert.ok(CodeGates);
  assert.equal(draw(<CodeGates results={results({ target: {} })} onOpen={noop} />), "");
});

test("the comparison's tools: each side's calls, routes and refusals", () => {
  const v = { ...versus(), target: { a: reneFigures(), b: null } };
  const { VersusTools } = RENE_RESULTS;
  assert.ok(VersusTools);
  const html = draw(<VersusTools versus={v} keys={["a", "b"]} sideName={(k) => <span>side {k}</span>} />);
  assert.match(html, /get_themes/);
  assert.match(html, /side a/);
  // four sessions: a column per side, in slot order
  const four = draw(<VersusTools versus={{ ...v, target: { a: reneFigures(), b: null, c: reneFigures(), d: null } }} keys={["a", "b", "c", "d"]} sideName={(k) => <span>side {k}</span>} />);
  assert.match(four, /side a[^]*side b[^]*side c[^]*side d/);
  assert.match(html, /code&#x27;s simulation 2 · the agent loop 8|simulation/);
  // the tools and the figures in one table: each side's column lines up from one to the other
  assert.equal((four.match(/<table/g) ?? []).length, 1);
  assert.match(four, /get_themes[^]*<th scope="row"[^>]*>routes the intent took<\/th>(<td[^>]*>[^<]*<\/td>){4}<\/tr>/);
});

test("René's answer trace says it is reading until the trace comes", () => {
  const html = draw(<ReneAnswerTrace answerId={9} />);
  assert.match(html, /Loading|loading|reading/i);
});
