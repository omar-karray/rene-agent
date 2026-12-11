// The workbench's selection bar (lib/bench-selection.ts, TC.34 part 2): cells ticked, ordered, written back in the
// bar's syntax, split per pane, each pane's presets met, the skipped cells in a line. `node --test` strips the types.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  counts,
  keysOf,
  mergePresets,
  onlyOf,
  orderedCells,
  presetCells,
  presetCount,
  skippedLine,
  splitSyntax,
  syntaxOf,
  toggled,
  withoutSlot,
  type CellRef,
} from "./bench-selection.ts";

const IDS = ["q01", "q02", "q03"];
const cell = (question: string, slot: "a" | "b"): CellRef => ({ question, slot });

test("ticked cells come back in the set's order, pane A first, and untick", () => {
  let selected = keysOf([cell("q03", "b")]);
  selected = toggled(selected, cell("q01", "b"));
  selected = toggled(selected, cell("q01", "a"));
  selected = toggled(selected, cell("q99", "a")); // a question the set no longer holds
  assert.deepEqual(orderedCells(selected, IDS), [cell("q01", "a"), cell("q01", "b"), cell("q03", "b")]);
  assert.deepEqual(orderedCells(toggled(selected, cell("q01", "a")), IDS), [cell("q01", "b"), cell("q03", "b")]);
});

test("the selection is written back as the bar's syntax, both panes once; one pane shown says no pane", () => {
  assert.equal(syntaxOf([cell("q01", "a"), cell("q01", "b"), cell("q03", "b")]), "q01 q03:b");
  assert.equal(syntaxOf([cell("q01", "a")], ["a"]), "q01:a");
  assert.equal(syntaxOf([]), "");
});

test("each pane's session gets its own questions", () => {
  const cells = [cell("q01", "a"), cell("q01", "b"), cell("q03", "b")];
  assert.equal(onlyOf(cells, "a"), "q01");
  assert.equal(onlyOf(cells, "b"), "q01 q03");
  assert.deepEqual(counts(cells), { total: 3, a: 1, b: 2 });
});

test("the typed syntax is split per pane: a suffix names one, none means every pane shown", () => {
  assert.deepEqual(splitSyntax("q01:a q05 q07-q09, fail:b", ["a", "b"]), { a: "q01 q05 q07-q09", b: "q05 q07-q09 fail" });
  assert.deepEqual(splitSyntax("fail q02:b", ["a"]), { a: "fail" });
  assert.deepEqual(splitSyntax("  ", ["a", "b"]), {});
});

test("each pane's presets meet as one menu, counted per pane or for both", () => {
  const merged = mergePresets({
    a: [{ name: "fail", label: "fail", questions: ["q01"], pending: 0 }],
    b: [{ name: "fail", label: "fail", questions: ["q02", "q03"], pending: 1 }],
  });
  assert.equal(merged.length, 1);
  const [fail] = merged;
  assert.equal(fail.pending, 1);
  assert.equal(presetCount(fail, null), 3);
  assert.equal(presetCount(fail, "b"), 2);
  assert.deepEqual(presetCells(fail, "a"), [cell("q01", "a")]);
});

test("the skipped cells read in a line, the first four named", () => {
  assert.equal(skippedLine([]), null);
  const why = "running: not queued twice";
  const many = ["q01", "q02", "q03", "q04", "q05"].map((q) => ({ ...cell(q, "a"), why }));
  assert.equal(skippedLine(many.slice(0, 1)), `1 skipped: q01:a ${why}`);
  assert.match(skippedLine(many) ?? "", /^5 skipped: q01:a .*; and 1 more$/);
});

test("a pane's relaunch clears its cells only", () => {
  const both = keysOf([cell("q01", "a"), cell("q01", "b"), cell("q03", "a")]);
  assert.deepEqual([...withoutSlot(both, "a")], ["q01:b"]);
  assert.deepEqual([...withoutSlot(both, "b")].sort(), ["q01:a", "q03:a"]);
});
