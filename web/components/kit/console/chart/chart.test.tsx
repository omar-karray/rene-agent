/** The console kit's charts, drawn statically (SVG from the data): columns with their caps and an absent value's
 * dash, the same data as bars, the stacked columns' words beside each part, the tooltip's order, the legend's notes,
 * the card's switch and its table view. */
import assert from "node:assert/strict";
import { test } from "node:test";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { ChartCard, ChartLegend, ChartTable, ChartTooltip } from "./chart-parts";
import { ColumnChart, type Category } from "./column-chart";
import { StackedColumns } from "./stacked-columns";

const draw = (node: ReactNode) => renderToStaticMarkup(node);
const SERIES = [
  { key: "a", label: "Alpha", color: "var(--slot-a)" },
  { key: "b", label: "Beta", color: "var(--slot-b)" },
];
const CATS: Category[] = [
  { key: "one", label: "first area", values: { a: 82, b: 58 } },
  { key: "two", label: "second area with a long name", values: { a: 71, b: null } },
];

test("columns: one mark per value in its series colour, a cap label in text ink, an en dash where a value is absent", () => {
  const html = draw(<ColumnChart label="Rates" categories={CATS} series={SERIES} domain={[0, 100]} format={(v) => `${v}%`} tooltip={() => null} />);
  assert.match(html, /data-form="columns"/);
  assert.equal((html.match(/data-series="a"/g) ?? []).length, 2);
  assert.equal((html.match(/data-series="b"/g) ?? []).length, 1);
  assert.match(html, /data-absent[^>]*>—<title>Beta: no value<\/title>/);
  assert.match(html, /fill-muted-foreground[^"]*"[^>]*>82%/); // the value wears the text ink, not the series colour
  assert.match(html, />100</); // the fixed domain's top tick
  assert.match(html, /aria-label="second area with a long name: Alpha 71%, Beta no value"/);
});

test("bars: the same values, names at the left, a value at each tip", () => {
  const html = draw(<ColumnChart label="Rates" categories={CATS} series={SERIES} domain={[0, 100]} format={(v) => `${v}%`} tooltip={() => null} form="bars" />);
  assert.match(html, /data-form="bars"/);
  assert.match(html, /text-anchor="end"[^>]*>first area/);
  assert.equal((html.match(/data-series=/g) ?? []).length, 3);
  assert.match(html, /data-absent/);
});

test("stacked columns: each part named beside it with its count and word, a part at zero drawn none", () => {
  const html = draw(
    <StackedColumns
      label="Verdicts"
      kinds={[
        { key: "pass", color: "var(--ok-dot)" },
        { key: "partial", color: "var(--warn-dot)" },
        { key: "fail", color: "var(--bad-dot)" },
      ]}
      partLabel={(k, n) => `${n} ${k}`}
      wholes={[
        { key: "a", name: "A lumen", color: "var(--slot-a)", sub: "115 judged", values: { pass: 91, partial: 18, fail: 6 } },
        { key: "b", name: "B cloud", color: "var(--slot-b)", values: { pass: 7, partial: 0, fail: 2 } },
      ]}
      tooltip={() => null}
    />,
  );
  for (const words of ["91 pass", "18 partial", "6 fail", "7 pass", "2 fail", "115 judged", "A lumen"]) assert.match(html, new RegExp(`>${words}<`));
  assert.doesNotMatch(html, />0 partial</);
  assert.equal((html.match(/data-part=/g) ?? []).length, 5);
});

test("the tooltip: the category, then per series the value first, the name after; its footer", () => {
  const html = draw(<ChartTooltip title="comptages" lang="fr" rows={[{ key: "a", color: "var(--slot-a)", value: "82%", label: "Alpha" }]} footer="click for more" />);
  assert.match(html, /bg-popover[^"]*text-popover-foreground/);
  assert.match(html, /lang="fr">comptages/);
  assert.match(html, /font-medium tabular-nums">82%<\/span><span class="min-w-0 truncate text-muted-foreground">Alpha/);
  assert.match(html, /click for more/);
});

test("the legend names each series with its note; the card opens on its chart, its switch says so", () => {
  const legend = draw(<ChartLegend label="Models" items={[{ key: "a", label: "Alpha", color: "red", note: "115 judged" }]} />);
  assert.match(legend, /Alpha<\/span><span class="text-muted-foreground tabular-nums">115 judged/);
  const card = draw(<ChartCard title="Speed" chart={<p>the chart</p>} table={<p>the table</p>} />);
  assert.match(card, /aria-label="Speed: view"/);
  assert.match(card, /aria-pressed="true"[^>]*>chart/);
  assert.match(card, /the chart/);
  assert.doesNotMatch(card, /the table/);
  const table = draw(<ChartTable head={["Area", "A"]} rows={[{ key: "x", cells: ["comptages", "82%"], onOpen: () => {}, label: "comptages" }]} />);
  assert.match(table, /tabindex="0"[^>]*aria-label="comptages"/);
});
