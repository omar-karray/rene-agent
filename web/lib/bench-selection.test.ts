// The workbench's selection bar (lib/bench-selection.ts, TC.34 part 2): cells ticked, ordered, written back in the
// API's syntax, the bar's words, a preset per chat, the skipped cells in a line. `node --test` strips the types.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  keysOf,
  orderedCells,
  presetCells,
  presetCount,
  skippedLine,
  summary,
  syntaxOf,
  toggled,
  type CellRef,
  type PresetView,
} from "./bench-selection.ts";

const IDS = ["q01", "q02", "q03"];
const cell = (question: string, slot: "a" | "b"): CellRef => ({ question, slot });

test("ticked cells come back in the set's order, René A first, and untick", () => {
  let selected = keysOf([cell("q03", "b")]);
  selected = toggled(selected, cell("q01", "b"));
  selected = toggled(selected, cell("q01", "a"));
  selected = toggled(selected, cell("q99", "a")); // a question the set no longer holds
  assert.deepEqual(orderedCells(selected, IDS), [cell("q01", "a"), cell("q01", "b"), cell("q03", "b")]);
  assert.deepEqual(orderedCells(toggled(selected, cell("q01", "a")), IDS), [cell("q01", "b"), cell("q03", "b")]);
});

test("the selection is written back as the API's syntax, both chats once", () => {
  assert.equal(syntaxOf([cell("q01", "a"), cell("q01", "b"), cell("q03", "b")]), "q01 q03:b");
  assert.equal(syntaxOf([]), "");
});

test("the bar says how many turns in each chat", () => {
  assert.equal(summary([cell("q01", "a"), cell("q02", "a"), cell("q01", "b"), cell("q02", "b"), cell("q03", "b")]), "5 turns: 2 in René A, 3 in René B");
  assert.equal(summary([cell("q01", "b")]), "1 turn: 1 in René B");
  assert.equal(summary([]), "0 turns");
});

test("a preset is counted and taken per chat or for both", () => {
  const fail: PresetView = { name: "fail", label: "fail", cells: [cell("q01", "a"), cell("q02", "b"), cell("q03", "b")], pending: 1 };
  assert.equal(presetCount(fail, null), 3);
  assert.equal(presetCount(fail, "b"), 2);
  assert.deepEqual(presetCells(fail, "a"), [cell("q01", "a")]);
});

test("the skipped cells read in a line, the first four named", () => {
  assert.equal(skippedLine([]), null);
  const why = "running in René A: not queued twice";
  const many = ["q01", "q02", "q03", "q04", "q05"].map((q) => ({ ...cell(q, "a"), why }));
  assert.equal(skippedLine(many.slice(0, 1)), `1 skipped: q01:a ${why}`);
  assert.match(skippedLine(many) ?? "", /^5 skipped: q01:a .*; and 1 more$/);
});
