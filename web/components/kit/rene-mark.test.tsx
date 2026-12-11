/**
 * René's mark, rendered on the server: the generator draws the spec's petals (SPEC.md §1 tables), the size picks the
 * eight or the four, each motion puts its loop's class on the mark, the hero plays its entrance once, and reduced
 * motion stops every loop and entrance (globals.css). The spec: design-2/brand/motion/SPEC.md (lead's scratchpad).
 */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import { renderToStaticMarkup } from "react-dom/server";
import { EIGHT, FOUR, ReneIcon, ReneMark } from "./rene-mark";
import { ReneHero } from "./rene-hero";

const svgTag = (html: string) => html.slice(0, html.indexOf(">") + 1);
const paths = (html: string) => [...html.matchAll(/<path class="rene-petal (\w+)" style="([^"]*)" d="([^"]*)"/g)];

test("the generator draws the spec's petals: the eight's top and first diagonal, the four's first leaf", () => {
  assert.equal(EIGHT.length, 8);
  assert.equal(EIGHT[0].d, "M32.000 24.200A19.494 19.494 0 0 1 32.000 2.000A19.494 19.494 0 0 1 32.000 24.200Z");
  assert.equal(EIGHT[1].d, "M37.515 26.485A19.494 19.494 0 0 1 53.213 10.787A19.494 19.494 0 0 1 37.515 26.485Z");
  assert.equal(EIGHT[7].d, "M26.485 26.485A19.494 19.494 0 0 1 10.787 10.787A19.494 19.494 0 0 1 26.485 26.485Z");
  assert.deepEqual(EIGHT[2].origin, [39.8, 32]);
  assert.equal(FOUR.length, 4);
  assert.equal(FOUR[0].d, "M14.860 9.140A8.589 8.589 0 0 1 23.000 1.000A8.589 8.589 0 0 1 14.860 9.140Z");
  assert.equal(FOUR[3].d, "M9.140 9.140A8.589 8.589 0 0 1 1.000 1.000A8.589 8.589 0 0 1 9.140 9.140Z");
});

test("the stagger follows the clockwise order: cross and diagonals each k 0…3, the four 0…3", () => {
  assert.deepEqual(
    EIGHT.map((p) => `${p.group}${p.k}`),
    ["cross0", "diag0", "cross1", "diag1", "cross2", "diag2", "cross3", "diag3"],
  );
  assert.deepEqual(
    FOUR.map((p) => `${p.group}${p.k}`),
    ["pa0", "pb1", "pa2", "pb3"],
  );
});

test("the size picks the shape: the four at 12, 16 and 20, the eight from 24", () => {
  for (const size of [12, 16, 20]) {
    const html = renderToStaticMarkup(<ReneMark size={size} />);
    assert.match(svgTag(html), /viewBox="0 0 24 24"/);
    assert.match(svgTag(html), /data-shape="four"/);
    assert.equal(paths(html).length, 4, `${size} px`);
  }
  for (const size of [24, 32, 64]) {
    const html = renderToStaticMarkup(<ReneMark size={size} />);
    assert.match(svgTag(html), /viewBox="0 0 64 64"/);
    assert.equal(paths(html).length, 8, `${size} px`);
    assert.match(svgTag(html), new RegExp(`width="${size}" height="${size}"`));
  }
});

test("every petal scales about its own base: its transform origin and its step on the path", () => {
  const [top, right] = paths(renderToStaticMarkup(<ReneMark size={40} />));
  assert.equal(top[1], "cross");
  assert.equal(top[2], "transform-origin:32px 24.2px;--k:0");
  assert.equal(right[1], "diag");
  assert.equal(right[2], "transform-origin:37.515px 26.485px;--k:0");
});

test("each motion carries its loop: G for work, B for the wait on the eight, the wave on the four, none at rest", () => {
  const cls = (motion: "rest" | "working" | "waiting", size: number) =>
    svgTag(renderToStaticMarkup(<ReneMark size={size} motion={motion} />)).match(/class="([^"]*)"/)?.[1] ?? "";
  assert.match(cls("working", 40), /\brene-think-g\b/);
  assert.match(cls("waiting", 40), /\brene-think-b\b/);
  assert.doesNotMatch(cls("rest", 40), /rene-think|rene-wave/);
  assert.match(cls("working", 16), /\brene-wave\b/);
  assert.match(cls("waiting", 12), /\brene-wave\b/);
  assert.doesNotMatch(cls("working", 16), /rene-think/);
  assert.doesNotMatch(cls("rest", 16), /rene-wave/);
});

test("violet by default, the text colour on demand; named only when given a label, decorative otherwise", () => {
  const plain = svgTag(renderToStaticMarkup(<ReneMark />));
  assert.match(plain, /\btext-ai\b/);
  assert.match(plain, /aria-hidden="true"/);
  assert.doesNotMatch(plain, /role=/);
  const named = svgTag(renderToStaticMarkup(<ReneMark tone="current" label="Rédigé par René" />));
  assert.doesNotMatch(named, /\btext-ai\b/);
  assert.match(named, /role="img"/);
  assert.match(named, /aria-label="Rédigé par René"/);
  const icon = svgTag(renderToStaticMarkup(<ReneIcon className="size-3" />));
  assert.match(icon, /data-shape="four"/);
  assert.match(icon, /\bsize-3\b/);
  assert.doesNotMatch(icon, /\btext-ai\b/);
});

test("the hero: eight petals arriving in turn, the name, the whole tagline; once, no loop", () => {
  const html = renderToStaticMarkup(<ReneHero name="René" tagline="le copilote des Product Owners de Cadenza" />);
  const arrivals = [...html.matchAll(/<g class="rene-arrive" style="([^"]*)"/g)].map((m) => m[1]);
  assert.equal(arrivals.length, 8);
  assert.equal(arrivals[0], "transform-origin:32px 32px;animation-delay:0s");
  assert.equal(arrivals[7], "transform-origin:32px 32px;animation-delay:0.49s");
  assert.match(html, /class="rene-name[^"]*"[^>]*>René</);
  assert.match(html, /class="rene-line[^"]*"[^>]*>le copilote des Product Owners de Cadenza</);
  assert.doesNotMatch(html, /rene-think|rene-wave/);
});

test("reduced motion: every loop, the entrance and the hero's words at rest (globals.css)", () => {
  const css = readFileSync(join(import.meta.dirname, "..", "..", "app", "globals.css"), "utf8");
  const start = css.indexOf("/* René's mark");
  assert.ok(start >= 0, "the mark's section in globals.css");
  const section = css.slice(start);
  const reduced = section.slice(section.indexOf("@media (prefers-reduced-motion: reduce)"));
  const rule = reduced.slice(0, reduced.indexOf("}") + 1);
  for (const sel of [".rene-petal", ".rene-arrive", ".rene-hero .rene-name", ".rene-hero .rene-line"]) {
    assert.ok(rule.includes(sel), `${sel} stops under reduced motion`);
  }
  assert.match(rule, /animation:\s*none\s*!important/);
  // what the classes name exists: the loops and the box the origins read in
  for (const name of ["rene-think-g", "rene-think-b", "rene-wave", "rene-ov-g", "rene-soft-cross", "rene-soft-diag", "rene-arrive"]) {
    assert.ok(section.includes(name), name);
  }
  assert.match(section, /\.rene-petal\s*\{[^}]*transform-box:\s*view-box/);
});
