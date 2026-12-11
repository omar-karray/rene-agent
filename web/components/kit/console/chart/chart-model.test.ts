// The console kit's charts, the pure part (chart-model.ts): the form a chart takes for its room, the ticks, the
// wrapped names, the column and bar geometry, the stacked column's parts and their labels' places. No DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import { barLayout, chartForm, columnLayout, niceTicks, placeLabels, stackParts, wrapLabel } from "./chart-model";

test("columns while each category has room for its name, bars past twelve or when the room is short", () => {
  assert.equal(chartForm({ count: 6, width: 900 }), "columns");
  assert.equal(chartForm({ count: 11, width: 1180 }), "columns"); // 1440: about 103 px each
  assert.equal(chartForm({ count: 11, width: 860 }), "bars"); // 1024: under 76 px each after the axis
  assert.equal(chartForm({ count: 15, width: 1600 }), "bars"); // many areas: names read on one line at the left
  assert.equal(chartForm({ count: 4, width: 0 }), "columns"); // not measured yet (a static render)
  assert.equal(chartForm({ count: 4, width: 900, form: "bars" }), "bars"); // asked
});

test("ticks are clean numbers from zero, a fixed domain kept", () => {
  assert.deepEqual(niceTicks(11), [0, 3, 6, 9, 12]);
  assert.deepEqual(niceTicks(70.02), [0, 20, 40, 60, 80]);
  assert.deepEqual(niceTicks(1), [0, 1]);
  assert.deepEqual(niceTicks(0), [0, 1]);
  assert.deepEqual(niceTicks(100, [0, 100]), [0, 25, 50, 75, 100]);
});

test("a long name wraps on its band, at most three lines, the last one ended by an ellipsis", () => {
  assert.deepEqual(wrapLabel("comptages", 14), ["comptages"]);
  assert.deepEqual(wrapLabel("objets et chemin de l'analyse", 14), ["objets et", "chemin de", "l'analyse"]);
  assert.deepEqual(wrapLabel("classement et tri des bugs les plus anciens", 12), ["classement", "et tri des", "bugs les plu…"]);
  assert.deepEqual(wrapLabel("supercalifragilistic", 8), ["supercal…"]);
});

test("columns: at most 24 px, 20 px for two or more series, 2 px apart, 12 px of air, centred in their band", () => {
  const one = columnLayout({ width: 440, count: 4, series: 1 });
  assert.equal(one.bar, 24);
  assert.equal(one.band, 100); // (440 − 40 axis) / 4
  assert.equal(one.x(0, 0), 40 + 38);
  const four = columnLayout({ width: 440, count: 4, series: 4 });
  assert.equal(four.bar, 20);
  assert.equal(four.x(1, 1), 40 + 100 + (100 - 86) / 2 + 22);
  const tight = columnLayout({ width: 340, count: 6, series: 4 });
  assert.equal(tight.bar, 8); // the band's room minus its 16 px of air, shared
});

test("bars: a name column, rows of one bar per series, 2 px apart", () => {
  const b = barLayout({ width: 900, count: 3, series: 2 });
  assert.equal(b.bar, 12);
  assert.equal(b.row, 12 * 2 + 2 + 14);
  assert.equal(b.names, 200);
  assert.equal(b.height, 3 * b.row);
  assert.equal(b.y(1, 1), b.row + 7 + 14);
});

test("a stacked column: parts in order, zero parts drawn none, 2 px between, heights by share", () => {
  const parts = stackParts([{ key: "pass", value: 91 }, { key: "partial", value: 18 }, { key: "fail", value: 0 }, { key: "x", value: 6 }], 160);
  assert.deepEqual(parts.map((p) => p.key), ["pass", "partial", "x"]);
  const total = parts.reduce((n, p) => n + p.height, 0) + 2 * (parts.length - 1);
  assert.equal(Math.round(total), 160);
  assert.ok(parts[0].y > parts[1].y); // the first part sits on the baseline
  assert.equal(parts[2].top, true);
  assert.deepEqual(stackParts([{ key: "pass", value: 0 }], 160), []);
});

test("labels beside a stack keep their centres when they fit, pushed apart by their height when not", () => {
  assert.deepEqual(placeLabels([20, 80, 140], 14), [20, 80, 140]);
  assert.deepEqual(placeLabels([150, 154, 158], 14, 0, 160), [125, 139, 153]);
  assert.deepEqual(placeLabels([2, 4], 14, 0, 160), [7, 21]);
});
