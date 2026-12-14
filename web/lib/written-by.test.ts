// Who wrote the words shown now (lib/written-by.ts): the API's `title_by` and `statement_by`, read the same way on
// every screen.
import assert from "node:assert/strict";
import { test } from "node:test";
import { statementBase, statementByPo, titleByPo } from "./written-by.ts";

test("the assistant's proposal applied as written keeps its mark, though the PO's column holds it", () => {
  assert.equal(titleByPo({ title_by: "rene" }), false);
  assert.equal(statementByPo({ statement_by: "rene" }), false);
});

test("the PO's own words, or the proposal they edited before applying, carry the PO's mark", () => {
  assert.equal(titleByPo({ title_by: "po" }), true);
  assert.equal(statementByPo({ statement_by: "po" }), true);
});

test("the analysis's own words, an object not loaded, or an API that does not say: never the PO's mark", () => {
  assert.equal(titleByPo({ title_by: null }), false);
  assert.equal(titleByPo({}), false);
  assert.equal(titleByPo(undefined), false);
  assert.equal(statementByPo({}), false);
  assert.equal(statementByPo(null), false);
});

test("the marked edit's base: the sentence when not the PO's, the assistant's last words while the PO's stand", () => {
  assert.equal(statementBase({ statement: "Exporter vers Pennylane", statement_by: "rene" }), "Exporter vers Pennylane");
  assert.equal(statementBase({ statement: "Exporter vers Pennylane", statement_by: null }), "Exporter vers Pennylane");
  const edited = { statement: "Exporter vers Sage", statement_by: "po" as const, statement_rene: "Exporter vers Pennylane" };
  assert.equal(statementBase(edited), "Exporter vers Pennylane");
  assert.equal(statementBase({ statement: "Relancer par SMS", statement_by: "po", statement_rene: null }), "", "the PO's own need");
});
