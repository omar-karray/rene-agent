/**
 * The console kit's charts, the pure part (dataviz method: form first, thin marks, one axis): the form a category chart
 * takes for its room, clean ticks, names wrapped on their band, the geometry of grouped columns and bars, a stacked
 * column's parts and the places of the labels beside it. No DOM, no React: `node --test` runs chart-model.test.ts.
 */

export type ChartForm = "columns" | "bars";

/** Room a category needs for its name under a column, and how many columns a chart holds before it turns to bars. */
export const MIN_BAND = 76;
export const MAX_COLUMNS = 12;
export const AXIS = 40; // the value axis's ticks, left of the columns
const AXIS_ROOM = 48; // the axis and its gap, when deciding the form

/** Columns while each category has room for its name (≥ 76 px) and there are twelve or fewer; bars otherwise, where
 * long names read on one line at the left. An unmeasured chart (width 0, a static render) draws columns. */
export function chartForm({ count, width, form }: { count: number; width: number; form?: ChartForm }): ChartForm {
  if (form) return form;
  if (count > MAX_COLUMNS) return "bars";
  if (width <= 0) return "columns";
  return (width - AXIS_ROOM) / Math.max(count, 1) >= MIN_BAND ? "columns" : "bars";
}

/** Clean ticks from zero: a fixed domain in quarters (a rate, 0 to 100), else steps of 1, 2, 3 or 5 × 10ⁿ, about four
 * of them, the last at or past `max`. */
export function niceTicks(max: number, domain?: readonly [number, number]): number[] {
  if (domain) {
    const step = (domain[1] - domain[0]) / 4;
    return [0, 1, 2, 3, 4].map((i) => domain[0] + i * step);
  }
  if (!(max > 0)) return [0, 1];
  const raw = max / 4;
  const power = 10 ** Math.floor(Math.log10(raw));
  const step = Math.max(1, ([1, 2, 3, 5, 10].map((m) => m * power).find((s) => s >= raw) ?? 10 * power));
  const top = Math.ceil(max / step) * step;
  const ticks: number[] = [];
  for (let t = 0; t <= top + step / 2; t += step) ticks.push(Math.round(t * 1000) / 1000);
  return ticks;
}

/** A name on lines of `maxChars`, word by word, at most `maxLines`; what does not fit ends the last line with « … ». */
export function wrapLabel(text: string, maxChars: number, maxLines = 3): string[] {
  const cut = (s: string) => (s.length > maxChars ? `${s.slice(0, maxChars).trimEnd()}…` : s);
  const words = text.split(/\s+/).filter(Boolean);
  const lines: string[] = [];
  let i = 0;
  while (i < words.length && lines.length < maxLines) {
    if (lines.length === maxLines - 1) {
      lines.push(cut(words.slice(i).join(" ")));
      break;
    }
    let line = words[i++];
    if (line.length > maxChars) {
      lines.push(cut(line));
      break;
    }
    while (i < words.length && line.length + 1 + words[i].length <= maxChars) line += ` ${words[i++]}`;
    lines.push(line);
  }
  return lines;
}

/** Grouped columns: each category a band; in it, one column per series, ≤ 24 px (20 px for two or more), 2 px apart,
 * 12 px of air at least, the group centred. `x(i, s)`: the left of category i's column for series s. */
export function columnLayout({ width, count, series, axis = AXIS }: { width: number; count: number; series: number; axis?: number }) {
  const band = (width - axis) / Math.max(count, 1);
  const max = series === 1 ? 24 : 20;
  const bar = Math.max(2, Math.min(max, Math.floor((band - 12 - (series - 1) * 2) / series)));
  const group = series * bar + (series - 1) * 2;
  return { band, bar, group, x: (i: number, s: number) => axis + i * band + (band - group) / 2 + s * (bar + 2) };
}

/** Bars: a name column at the left (≤ 200 px), a row per category, one 12 px bar per series, 2 px apart, 14 px of air.
 * `y(i, s)`: the top of category i's bar for series s. */
export function barLayout({ width, count, series }: { width: number; count: number; series: number }) {
  const bar = 12;
  const row = series * bar + (series - 1) * 2 + 14;
  const names = Math.min(200, Math.round(width * 0.3));
  return { bar, row, names, height: count * row, y: (i: number, s: number) => i * row + 7 + s * (bar + 2) };
}

/** A stacked column's parts, the first on the baseline: heights by share of the whole over `height` less the 2 px gaps;
 * a part at zero draws nothing. `y` from the top of the plot; `top`: the part whose end is rounded. */
export function stackParts<K extends string>(items: readonly { key: K; value: number }[], height: number, gap = 2) {
  const kept = items.filter((x) => x.value > 0);
  const total = kept.reduce((n, x) => n + x.value, 0);
  const room = height - gap * Math.max(kept.length - 1, 0);
  let bottom = height;
  return kept.map((x, i) => {
    const h = (x.value / total) * room;
    const part = { key: x.key, value: x.value, height: h, y: bottom - h, top: i === kept.length - 1 };
    bottom -= h + gap;
    return part;
  });
}

/** Label centres beside a stack: each at its part's centre when they fit, else pushed apart by `minGap`, kept inside
 * [lo, hi] (half a label's height from each end). Centres in ascending order. */
export function placeLabels(centers: readonly number[], minGap: number, lo = -Infinity, hi = Infinity): number[] {
  const min = lo + minGap / 2;
  const max = hi - minGap / 2;
  const out = [...centers];
  for (let i = 0; i < out.length; i++) out[i] = Math.max(out[i], min, i > 0 ? out[i - 1] + minGap : -Infinity);
  for (let i = out.length - 1; i >= 0; i--) out[i] = Math.min(out[i], max, i < out.length - 1 ? out[i + 1] - minGap : Infinity);
  return out;
}
