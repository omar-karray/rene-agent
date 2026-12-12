/**
 * René's motion lab (/kit-preview/motion), rendered on the server: the marks are the port's markup as written, each
 * switcher's pick puts its variant's class on the marks of its section, Replay and Start remount a mark (a new take),
 * simulated reduced motion takes the loops off and mirrors the port's reduced rules, and « Mes choix » is one line that
 * survives a reload. Watching the motions is the lane's screenshots' job.
 */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import { renderToStaticMarkup } from "react-dom/server";
import { nextTake, Switcher } from "./controls";
import { LabMark, markClass, markMotion } from "./lab-mark";
import { REDUCED_CLASS, MotionLabView } from "./motion-lab";
import { MOMENTS, NONE, parsePicks, RECOMMENDED, summary, TODAY, type Picks } from "./picks";
import { MARKUP, VARIANT_IDS, VARIANTS, variant, type VariantId } from "./variants";

const noop = () => {};
const view = (picks: Picks, reduced = false) =>
  renderToStaticMarkup(<MotionLabView picks={picks} onPick={noop} reduced={reduced} onReduced={noop} />);

/** The opening tags of every mark in `html` (or in one section of it). */
function marks(html: string, section?: string): string[] {
  let scope = html;
  if (section) {
    const at = html.indexOf(`data-section="${section}"`);
    assert.ok(at >= 0, `no section ${section}`);
    const end = html.indexOf("data-section=", at + 1);
    scope = html.slice(at, end < 0 ? undefined : end);
  }
  return [...scope.matchAll(/<svg[^>]*class="rene-mark[^>]*>/g)].map((m) => m[0]);
}
const classOf = (tag: string) => tag.match(/class="([^"]*)"/)?.[1] ?? "";

test("the port's eleven variants, each on its mark, the recommended ones as the designer named them", () => {
  assert.deepEqual(
    VARIANTS.map((v) => v.id),
    [...VARIANT_IDS],
  );
  assert.deepEqual(
    VARIANTS.filter((v) => v.recommended).map((v) => v.id),
    ["thinking-g", "waiting-b", "small-fs45", "waiting-small-wave", "intro-relay", "extra-sent", "extra-hover"],
  );
  for (const m of MOMENTS) {
    for (const option of m.options) {
      if (option === TODAY || option === NONE) continue;
      assert.equal(variant(option).svg, m.shape, `${m.id}: ${option} plays on the ${m.shape}`);
    }
  }
});

test("a mark is the port's markup as written: the variant's class on the <svg>, every petal's path untouched", () => {
  for (const id of VARIANT_IDS) {
    const v = variant(id);
    const html = renderToStaticMarkup(<LabMark shape={v.svg} variantId={id} size={40} tone="current" />)
      .replace(/ (width|height|data-[a-z]+)="[^"]*"/g, "")
      .replaceAll("></path>", "/>")
      .replace(/^<svg class="[^"]*"/, `<svg class="rene-mark ${v.class}"`);
    assert.equal(html, MARKUP[v.svg].replace("{class}", v.class), id);
    assert.match(classOf(marks(renderToStaticMarkup(<LabMark shape={v.svg} variantId={id} size={40} />))[0]), new RegExp(`rene-mark ${v.class} `));
  }
});

test("each switcher shows its moment's choices, the pick checked and the designer's one « recommandé »", () => {
  const html = renderToStaticMarkup(<Switcher momentId="small" value="small-fs90" onChange={noop} />);
  const radios = [...html.matchAll(/<button[^>]*role="radio"[^>]*>.*?<\/button>/g)].map((m) => m[0]);
  assert.deepEqual(
    radios.map((r) => r.match(/data-choice="([^"]+)"/)?.[1]),
    ["small-fs45", "small-fs90", "waiting-small-wave", "today"],
  );
  assert.match(radios[1], /aria-checked="true"/);
  assert.equal(radios.filter((r) => r.includes('aria-checked="true"')).length, 1);
  assert.match(radios[0], /recommandé/);
  assert.equal(radios.filter((r) => r.includes("recommandé")).length, 1);
  assert.match(radios[2], />Wave</, "the wave is named by its shape in the working row");
});

test("the switcher's pick sets the variant class on its section's marks", () => {
  const picks: Picks = {
    ...RECOMMENDED,
    intro: "intro-draw",
    working: "waiting-b",
    small: "small-fs90",
    waiting: "thinking-g",
    "small-waiting": "small-fs45",
  };
  const html = view(picks);
  for (const section of ["sign-in", "new-chat", "docs"]) {
    const intro = marks(html, section).filter((tag) => tag.includes('data-variant="intro-draw"'));
    assert.ok(intro.length > 0, `${section} plays the picked intro`);
    for (const tag of intro) assert.match(classOf(tag), /\brene-intro rene-in-draw\b/);
  }
  const working = marks(html, "working");
  assert.ok(working.some((tag) => /data-shape="eight"/.test(tag) && /\brene-think-b\b/.test(classOf(tag))));
  assert.ok(working.some((tag) => /data-shape="four"/.test(tag) && /\brene-ft rene-ft-fs90\b/.test(classOf(tag))));
  const waiting = marks(html, "waiting");
  assert.ok(waiting.some((tag) => /data-shape="eight"/.test(tag) && /\brene-think-g\b/.test(classOf(tag))));
  assert.ok(waiting.some((tag) => /data-shape="four"/.test(tag) && /\brene-ft-fs45\b/.test(classOf(tag))));
  // the recommended set, by default
  const plain = view(RECOMMENDED);
  assert.ok(marks(plain, "sign-in").every((tag) => /rene-in-relay/.test(classOf(tag))));
  assert.ok(marks(plain, "sent").every((tag) => /\brene-sent\b/.test(classOf(tag))));
  assert.ok(marks(plain, "launcher").some((tag) => /\brene-hover\b/.test(classOf(tag))));
  // « today's » working row is the product's own (ReneMark's slow wave), « none » leaves the extra still
  const today = view({ ...RECOMMENDED, small: TODAY, sent: NONE });
  assert.ok(marks(today, "working").some((tag) => /\brene-wave\b/.test(classOf(tag)) && !tag.includes("data-variant")));
  assert.ok(marks(today, "sent").every((tag) => /data-variant="rest"/.test(tag) && !/rene-sent/.test(classOf(tag))));
});

test("Replay and Start remount the mark (a new take); Stop keeps it and marks the take stopped", () => {
  const first = { play: 0, stopped: false };
  const stopped = nextTake(first, "stop");
  assert.deepEqual(stopped, { play: 0, stopped: true });
  assert.deepEqual(nextTake(stopped, "replay"), { play: 1, stopped: false });
  assert.deepEqual(nextTake(nextTake(first, "replay"), "replay"), { play: 2, stopped: false });
  // the take is the mark's key and shows on it: a new take is a new <svg>, its CSS animations from the start
  const take = (play: number) => marks(renderToStaticMarkup(<LabMark shape="eight" variantId="intro-relay" size={88} play={play} />))[0];
  assert.match(take(0), /data-play="0"/);
  assert.match(take(1), /data-play="1"/);
  assert.equal(take(1).replace('data-play="1"', ""), take(0).replace('data-play="0"', ""));
});

test("simulated reduced motion takes every loop off, keeps the one-shots for the spec's rules, and disables Stop", () => {
  const loops: VariantId[] = VARIANTS.filter((v) => v.loop).map((v) => v.id);
  for (const id of loops) {
    assert.equal(markClass(id, true), "");
    assert.equal(markMotion(id, true), "rest");
    assert.notEqual(markClass(id, false), "");
  }
  assert.equal(markClass("intro-relay", true), "rene-intro rene-in-relay", "the intro keeps its class: the 300 ms fade");
  const html = view(RECOMMENDED, true);
  assert.match(html, new RegExp(`class="motion-lab [^"]*\\b${REDUCED_CLASS}\\b`));
  for (const tag of marks(html)) {
    assert.doesNotMatch(classOf(tag), /rene-think|rene-ft|rene-wave/, tag);
    assert.doesNotMatch(tag, /data-motion="loop"/);
  }
  for (const stop of html.match(/<button[^>]*data-stop="[^"]*"[^>]*>/g) ?? []) assert.match(stop, / disabled=""/);
  assert.ok((html.match(/data-stop=/g) ?? []).length >= 5);
  // without it, the loops play and Stop is there to press
  const live = view(RECOMMENDED);
  assert.ok(marks(live).some((tag) => tag.includes('data-motion="loop"')));
  assert.ok((live.match(/<button[^>]*data-stop="[^"]*"[^>]*>/g) ?? []).some((b) => !b.includes(' disabled=""')));
});

test("the simulated rules are the port's reduced-motion rules, on the lab's class", () => {
  const dir = import.meta.dirname;
  const port = readFileSync(join(dir, "rene-motion.css"), "utf8");
  const lab = readFileSync(join(dir, "motion-lab.css"), "utf8");
  const block = port.slice(port.indexOf("@media (prefers-reduced-motion: reduce)"));
  const none = block.match(/\n\s*([^{}]+)\{animation:none!important\}/)?.[1].split(",").map((s) => s.trim()) ?? [];
  assert.deepEqual(none, [".rene-petal", ".rene-breath", ".rene-turn", ".rene-in-wrap", ".rene-in-name", ".rene-in-line"]);
  for (const selector of none) assert.ok(lab.includes(`.${REDUCED_CLASS} ${selector},`), selector);
  assert.match(block, /\.rene-intro\{animation:rene-in-fade 300ms linear both\}/);
  assert.match(lab, new RegExp(`\\.${REDUCED_CLASS} \\.rene-intro \\{\\s*animation: rene-in-fade 300ms linear both;`));
});

test("while the port writes B's groups with the shorthand, the lab puts B's 60 ms stagger back", () => {
  const dir = import.meta.dirname;
  const port = readFileSync(join(dir, "rene-motion.css"), "utf8");
  const lab = readFileSync(join(dir, "motion-lab.css"), "utf8");
  // the shorthand (0,3,0) resets the delay that `.rene-think-b .rene-petal` (0,2,0) sets: the defect the lab works round
  assert.match(port, /\.rene-think-b \.rene-petal\.cross\{animation:rene-soft-cross 3\.6s infinite both\}/);
  assert.match(lab, /\.motion-lab \.rene-think-b \.rene-petal\.diag \{\s*animation-delay: calc\(var\(--k, 0\) \* 60ms\);/);
});

test("« Mes choix »: one line, every moment in order, the recommended set by default, kept across a reload", () => {
  assert.equal(
    summary(RECOMMENDED),
    "intro=intro-relay working=thinking-g small=small-fs45 waiting=waiting-b small-waiting=waiting-small-wave sent=extra-sent hover=extra-hover",
  );
  const mine: Picks = { ...RECOMMENDED, intro: "intro-turn", small: TODAY, hover: NONE };
  assert.deepEqual(parsePicks(JSON.stringify(mine)), mine);
  assert.match(summary(mine), /^intro=intro-turn working=thinking-g small=today .* hover=none$/);
  // anything unknown falls back to the designer's pick, moment by moment
  assert.deepEqual(parsePicks(null), RECOMMENDED);
  assert.deepEqual(parsePicks("{not json"), RECOMMENDED);
  assert.deepEqual(parsePicks(JSON.stringify({ intro: "intro-spin", sent: "thinking-g", working: "waiting-b" })), {
    ...RECOMMENDED,
    working: "waiting-b",
  });
  // the page shows it
  assert.match(view(mine), /data-summary-line[^>]*>intro=intro-turn working=thinking-g small=today/);
});
