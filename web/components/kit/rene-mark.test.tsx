/**
 * René's mark, rendered on the server: the generator draws the spec's petals (SPEC.md §1 tables), the size picks the
 * eight or the four, working and waiting carry the owner's sealed loops, the hero plays one of its two intros once,
 * a loop stops on its cycle's end, and less motion asked leaves everything at rest (globals.css). The spec and the
 * port: design-2/brand/motion/SPEC.md §6 and port/rene-motion.css (lead's scratchpad).
 */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import { renderToStaticMarkup } from "react-dom/server";
import { EIGHT, FOUR } from "./rene-geometry";
import { ReneHero, ReneIntroMark } from "./rene-hero";
import { finishLoops, loopsSettled, loopStart, resumeLoops, stepLoop, type LoopState } from "./rene-loop";
import { loopOf, ReneIcon, ReneMark, ReneSent, type ReneMotion } from "./rene-mark";

const svgTag = (html: string) => html.slice(0, html.indexOf(">") + 1);
const classOf = (tag: string) => tag.match(/class="([^"]*)"/)?.[1] ?? "";
const paths = (html: string) => [...html.matchAll(/<path class="rene-petal (\w+)" style="([^"]*)" d="([^"]*)"/g)];
const css = readFileSync(join(import.meta.dirname, "..", "..", "app", "globals.css"), "utf8");
const section = css.slice(css.indexOf("/* René's mark"));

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

test("working and waiting: waiting-b on the eight, the wave on the four, the hover wave, nothing at rest, no dropped loop", () => {
  const cls = (motion: ReneMotion, size: number) => classOf(svgTag(renderToStaticMarkup(<ReneMark size={size} motion={motion} />)));
  for (const motion of ["working", "waiting"] as const) {
    for (const size of [24, 40, 128]) assert.match(cls(motion, size), /\brene-think-b\b/, `${motion} ${size}`);
    for (const size of [12, 16, 20]) assert.match(cls(motion, size), /\brene-wave\b/, `${motion} ${size}`);
    assert.doesNotMatch(cls(motion, 40), /rene-wave/);
    assert.doesNotMatch(cls(motion, 16), /rene-think/);
  }
  for (const size of [12, 40]) assert.doesNotMatch(cls("rest", size), /rene-think|rene-wave/);
  for (const motion of ["working", "waiting"] as const) {
    for (const size of [12, 40]) assert.doesNotMatch(cls(motion, size), /rene-think-g|rene-ft/);
  }
  assert.equal(loopOf("rest", 64), null);
  // the launcher's hover: the hover wave at rest only; a running loop wins
  assert.equal(loopOf("rest", 16, true), "rene-hover-wave rene-play");
  assert.equal(loopOf("working", 16, true), "rene-wave");
  const hovered = classOf(svgTag(renderToStaticMarkup(<ReneMark size={16} hover />)));
  assert.match(hovered, /\brene-hover-wave rene-play\b/);
  assert.match(section, /\.rene-hover-wave\.rene-play \.rene-petal\s*\{\s*animation-delay:\s*calc\(var\(--k, 0\) \* 500ms\);/);
  assert.equal(loopOf("working", 24), "rene-think-b");
  assert.equal(loopOf("waiting", 23), "rene-wave");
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

test("sent: the four with its one settle pulse (extra-sent), never a loop", () => {
  const tag = svgTag(renderToStaticMarkup(<ReneSent />));
  assert.match(tag, /data-shape="four"/);
  assert.match(classOf(tag), /\brene-sent\b/);
  assert.doesNotMatch(classOf(tag), /rene-wave|rene-think/);
  assert.match(svgTag(renderToStaticMarkup(<ReneSent size={32} />)), /data-shape="four"/);
  assert.match(section, /\.rene-sent \.rene-petal\s*\{\s*animation:\s*rene-sent 700ms both;/);
});

test("the hero's main intro, relay: the eight on its wrapper, the name and the line in their steps, once", () => {
  const html = renderToStaticMarkup(<ReneHero name="René" tagline="le copilote des Product Owners de Cadenza" />);
  const mark = classOf(svgTag(html.slice(html.indexOf("<svg"))));
  assert.match(mark, /\brene-intro\b/);
  assert.match(mark, /\brene-in-relay\b/);
  assert.doesNotMatch(mark, /rene-in-turn|rene-think|rene-wave/);
  assert.match(html, /<g class="rene-in-wrap">/);
  assert.equal(paths(html).length, 8);
  assert.match(html, /class="rene-in-name[^"]*"[^>]*>René</);
  assert.match(html, /class="rene-in-line[^"]*"[^>]*>le copilote des Product Owners de Cadenza</);
  // once: the intro's rules carry no iteration count, so they play a single time
  const intro = section.slice(section.indexOf(".rene-in-relay .rene-petal.cross"), section.indexOf(".rene-in-name {"));
  assert.doesNotMatch(intro, /infinite/);
  assert.match(intro, /\.rene-in-relay \.rene-petal\.diag\s*\{\s*animation:\s*rene-in-relay 900ms both;\s*animation-delay:\s*calc\(360ms \+ var\(--k, 0\) \* 60ms\)/);
});

test("the hero's secondary intro, turn: the four turns into the eight at the size asked", () => {
  const html = renderToStaticMarkup(<ReneHero intro="turn" name="René" tagline="ligne" size={40} />);
  const tag = svgTag(html.slice(html.indexOf("<svg")));
  assert.match(classOf(tag), /\brene-intro rene-in-turn\b/);
  assert.match(tag, /width="40" height="40"/);
  assert.match(section, /\.rene-in-turn \.rene-in-wrap\s*\{\s*animation:\s*rene-in-spin 900ms both;/);
  assert.match(section, /\.rene-intro \.rene-in-wrap\s*\{[^}]*transform-origin:\s*32px 32px/);
  const alone = svgTag(renderToStaticMarkup(<ReneIntroMark size={88} />));
  assert.match(classOf(alone), /\brene-in-relay\b/);
  assert.match(alone, /aria-hidden="true"/);
});

test("the clean stop: back to rest keeps the loop until its cycle ends, then drops it; asked again, a new take", () => {
  const playing: LoopState = loopStart("rene-think-b");
  const stopping = stepLoop(playing, { type: "want", loop: null });
  assert.deepEqual(stopping, { playing: "rene-think-b", stopping: true, take: 0 }, "not at once: the class stays");
  assert.equal(stepLoop(stopping, { type: "want", loop: null }), stopping);
  assert.deepEqual(stepLoop(stopping, { type: "cycleEnd" }), { playing: null, stopping: false, take: 0 });
  // asked again while finishing: the same loop carries on (no restart); another one starts on a new take
  assert.deepEqual(stepLoop(stopping, { type: "want", loop: "rene-think-b" }), { playing: "rene-think-b", stopping: false, take: 0 });
  assert.deepEqual(stepLoop(stopping, { type: "want", loop: "rene-wave" }), { playing: "rene-wave", stopping: false, take: 1 });
  // a cycle's end while playing changes nothing; at rest, rest is nothing to stop
  assert.equal(stepLoop(playing, { type: "cycleEnd" }), playing);
  const rest = loopStart(null);
  assert.equal(stepLoop(rest, { type: "want", loop: null }), rest);
  assert.deepEqual(stepLoop(rest, { type: "want", loop: "rene-wave" }), { playing: "rene-wave", stopping: false, take: 0 });
  // what a render reads: the class stays on the mark while it stops
  const tag = svgTag(renderToStaticMarkup(<ReneMark size={40} motion="working" />));
  assert.match(tag, /data-motion="working"/);
  assert.doesNotMatch(tag, /data-stopping/);
});

test("the clean stop on the page: each loop ends with its cycle, a petal not yet started is cancelled, settled at the end", () => {
  type Fake = { iterations: number; current: number | null; time: number; delay: number; state: "running" | "finished" | "idle" };
  const fakes: Fake[] = [
    { iterations: Infinity, current: 2.4, time: 9000, delay: 0, state: "running" },
    { iterations: Infinity, current: 0, time: 120, delay: 60, state: "running" }, // just past its stagger's delay
    { iterations: Infinity, current: null, time: 300, delay: 1500, state: "running" }, // the hover wave's last petal, not started
    { iterations: 1, current: 0, time: 200, delay: 0, state: "running" }, // a once (an intro, the sent pulse) is left alone
  ];
  const el = {
    getAnimations: () =>
      fakes
        .filter((f) => f.state !== "idle")
        .map((f) => ({
          playState: f.state,
          currentTime: f.time,
          cancel: () => {
            f.state = "idle";
          },
          effect: {
            getComputedTiming: () => ({ iterations: f.iterations, currentIteration: f.current }),
            getTiming: () => ({ delay: f.delay }),
            updateTiming: ({ iterations }: { iterations: number }) => {
              f.iterations = iterations;
            },
          },
        })),
  } as unknown as Pick<Element, "getAnimations">;
  assert.equal(finishLoops(el), 2);
  assert.deepEqual(
    fakes.map((f) => [f.iterations, f.state]),
    [
      [3, "running"],
      [1, "running"],
      [Infinity, "idle"],
      [1, "running"],
    ],
  );
  assert.equal(loopsSettled(el), false);
  // the pointer comes back before the pass ends: the loops carry on
  resumeLoops(el);
  assert.deepEqual(
    fakes.filter((f) => f.state !== "idle").map((f) => f.iterations),
    [Infinity, Infinity, Infinity],
  );
  for (const f of fakes) if (f.state === "running") f.state = "finished";
  assert.equal(loopsSettled(el), true, "a cancelled petal is at rest: it does not hold the stop");
  assert.equal(finishLoops({ getAnimations: () => [] }), 0, "less motion asked: nothing runs, the mark rests at once");
});

test("less motion asked: every loop, once and intro word at rest; an intro is one 300 ms fade (globals.css)", () => {
  assert.ok(section.length > 0, "the mark's section in globals.css");
  const reduced = section.slice(section.indexOf("@media (prefers-reduced-motion: reduce)"));
  const rule = reduced.slice(0, reduced.indexOf("}") + 1);
  for (const sel of [".rene-petal", ".rene-in-wrap", ".rene-in-name", ".rene-in-line"]) {
    assert.ok(rule.includes(sel), `${sel} stops under reduced motion`);
  }
  assert.match(rule, /animation:\s*none\s*!important/);
  assert.match(reduced, /\.rene-intro\s*\{\s*animation:\s*rene-in-fade 300ms linear both;/);
});

test("globals.css holds the sealed set only: the picked loops and intros, not what the owner dropped", () => {
  for (const name of ["rene-think-b", "rene-soft-cross", "rene-soft-diag", "rene-wave", "rene-hover-wave", "rene-in-relay", "rene-in-turn", "rene-in-grow", "rene-in-spin", "rene-in-show", "rene-sent"]) {
    assert.ok(section.includes(name), name);
  }
  for (const dropped of ["rene-think-g", "rene-ov-g", "rene-ft", "rene-in-unfold", "rene-in-draw", "rene-hover ", "rene-hover {", ".rene-hover .", "rene-arrive", "rene-one-beat", "rene-breath"]) {
    assert.ok(!css.includes(dropped), `${dropped} is gone`);
  }
  // B's stagger survives its own rules: the delay is a longhand no shorthand after it resets
  assert.match(section, /\.rene-think-b \.rene-petal\s*\{\s*animation-delay:\s*calc\(var\(--k, 0\) \* 60ms\);/);
  assert.doesNotMatch(section.slice(section.indexOf(".rene-think-b")), /\.rene-think-b[^{]*\{\s*animation:/);
  assert.match(section, /\.rene-petal\s*\{[^}]*transform-box:\s*view-box/);
});
