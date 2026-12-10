import assert from "node:assert/strict";
import { test } from "node:test";
import { citesText, ExpectedError, figuresText, parseExpected } from "./expected-text";

const EXPECTED = {
  figures: [{ label: "retours du thème", value: "16" }],
  cites: [{ type: "theme", ids: [72, 73], label: "thème « Journal d'audit »" }],
  decoys: ["FB-3"],
};

test("the expected facts round-trip through the two fields, decoys kept", () => {
  assert.equal(figuresText(EXPECTED), "retours du thème = 16");
  assert.equal(citesText(EXPECTED), "theme 72, 73 | thème « Journal d'audit »");
  assert.deepEqual(parseExpected(figuresText(EXPECTED), citesText(EXPECTED), EXPECTED.decoys), EXPECTED);
});

test("a module is cited by its name alone, blank lines are skipped, the last = splits a figure", () => {
  assert.deepEqual(parseExpected("\n a = b = 3 \n", "module | Gantt"), {
    figures: [{ label: "a = b", value: "3" }],
    cites: [{ type: "module", ids: [], label: "Gantt" }],
    decoys: [],
  });
});

test("a line the fields cannot read is refused with how to write it", () => {
  assert.throws(() => parseExpected("sixteen", ""), new ExpectedError("figure « sixteen »: write label = value"));
  assert.throws(() => parseExpected("", "theme 72"), /write type ids \| label/);
  assert.throws(() => parseExpected("", "theme x | Audit"), /ids are numbers/);
});
