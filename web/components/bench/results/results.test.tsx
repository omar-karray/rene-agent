/** Results, restored on the new API, rendered on fake data: the headline with the PO's grade beside code's rates, the
 * banner, why it missed with the target's check names, the speed table, the layers and the target's figures (plain or
 * the page's own tables), the comparison's line, what changed and the side panel's answer, grade and comment. */
import assert from "node:assert/strict";
import { test } from "node:test";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { TooltipProvider } from "@/components/ui/tooltip";
import { modelColors } from "@/lib/bench-results";
import { sideColors } from "@/lib/bench-versus";
import { answer, score } from "../fixtures";
import { PLAIN, TargetProvider, type TargetRenderer } from "../target";
import { Banners, Body, LayersAndGates, SpeedTable, Tiles, WhyMissed } from "./bench-results";
import { Compared, SideAnswer } from "./bench-versus";
import { compareQuery } from "./client";
import { GEMMA, SCALE, cell, results, versus } from "./fixtures";

const FAKE: TargetRenderer = {
  ...PLAIN,
  name: "Fake",
  AnswerTrace: ({ answerId }) => <p>fake trace {answerId}</p>,
  Summary: ({ figures }) => <p>fake summary {JSON.stringify(figures)}</p>,
  checkLabels: { figures: "stated the figures" },
};

function draw(node: ReactNode, renderer: TargetRenderer = PLAIN): string {
  const client = new QueryClient();
  return renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <TargetProvider renderer={renderer}>
        <TooltipProvider>{node}</TooltipProvider>
      </TargetProvider>
    </QueryClientProvider>,
  );
}

const noop = () => {};

test("the headline: each model's pass rate, answered, and the PO's grade with its faces, never merged", () => {
  const html = draw(<Tiles r={results()} scale={SCALE} />);
  assert.match(html, /80%/);
  assert.match(html, /8 of 10 judged/);
  assert.match(html, /PO&#x27;s grade/);
  assert.match(html, /3\.8/);
  assert.match(html, /graded 5 of 10/);
  assert.match(html, /lucide-smile[^]*good:<\/span>4[^]*lucide-meh[^]*fair:<\/span>1[^]*80% at 4\+/);
  assert.doesNotMatch(html, /\p{Extended_Pictographic}/u); // no emoji: faces
  assert.match(html, /not graded/); // the other model
});

test("the body: the banner, the legend's variants, the comparison, why it missed, speed, trend and the figures", () => {
  const html = draw(<Body r={results()} given={null} scale={SCALE} parts={{}} onOpen={noop} />);
  for (const part of ["Comparison", "Why it missed", "Speed", "Trend", "Layers and gates", "The target&#x27;s figures"]) {
    assert.match(html, new RegExp(`aria-label="${part}"`));
  }
  assert.match(html, /variants v2\.6/);
  assert.match(html, /Incomplete pass/);
});

test("no session or no answer says what to do", () => {
  const empty = results({ models: [], selection: { mode: "default", line: "x", sessions: [], missing: [] } });
  assert.match(draw(<Body r={empty} given={null} scale={SCALE} parts={{}} onOpen={noop} />), /No session to read/);
});

test("the banner names what was not answered and its cause", () => {
  const html = draw(<Banners r={results()} />);
  assert.match(html, /4 answers not answered: mistral-medium-test out of credits \(402\)/);
});

test("why it missed draws its section, chart first (the labels' wording is lib/bench-results.test.ts's)", () => {
  const html = draw(<WhyMissed r={results()} colors={modelColors(results().models)} onOpen={noop} />, FAKE);
  // a responsive chart draws no bar statically: the section, its view switch and the chart's description
  assert.match(html, /aria-label="Why it missed"/);
  assert.match(html, /aria-label="Why it missed: view"/);
  assert.match(html, /Failed checks per model, 2 checks/);
});

test("the speed table: seconds, timeouts, tokens or « not reported »", () => {
  const html = draw(<SpeedTable r={results()} />);
  assert.match(html, /12\.3 s/);
  assert.match(html, /1,200 in · 90 out/);
  assert.match(html, /not reported/);
});

test("layers, then the target's figures per model through its Summary, or the page's own tables", () => {
  const plain = draw(<LayersAndGates r={results()} parts={{}} />, FAKE);
  assert.match(plain, /By layer/);
  assert.match(plain, /75% \(3\/4\)/);
  assert.match(plain, /fake summary \{&quot;marker&quot;:&quot;gemma-figures&quot;\}/);
  assert.match(plain, /No figure for this model/);
  const own = draw(<LayersAndGates r={results()} parts={{ Gates: ({ results: r }) => <p>own gates {r.models.length}</p> }} />, FAKE);
  assert.match(own, /own gates 2/);
  assert.doesNotMatch(own, /fake summary/);
});

test("the comparison: each side by its session's name, the PO's grades, B against A, what changed", () => {
  const v = versus();
  const html = draw(
    <Compared v={v} colors={sideColors(v.sides)} scale={SCALE} parts={{}} panel={null} onPanel={noop} onClose={noop} onOpen={noop} />,
    FAKE,
  );
  assert.match(html, /gemma-before-1a2b/);
  assert.match(html, /gemma-after-3c4d/);
  assert.match(html, /prompt v18/); // the description, in the side's title
  assert.match(html, /graded 2 of 2/);
  assert.match(html, /B against A: −1 not answered|B against A: \+1 fail/);
  assert.match(html, /q02/);
  assert.match(html, /fake summary \{&quot;marker&quot;:&quot;side-a-figures&quot;\}/);
  const own = draw(
    <Compared
      v={v}
      colors={sideColors(v.sides)}
      scale={SCALE}
      parts={{ VersusTools: ({ sideName }) => <p>own tools {sideName("a")}</p> }}
      panel={null}
      onPanel={noop}
      onClose={noop}
      onOpen={noop}
    />,
    FAKE,
  );
  assert.match(own, /own tools/);
  assert.doesNotMatch(own, /side-a-figures/);
});

test("the side panel's answer: code's verdict, the PO's grade and comment beside it, the target's trace", () => {
  const c = cell(1, "q02", "fail", { grade: 4, comment: "juste mais court" });
  const turn = { ...answer(c.answer_id, "q02", "Le thème 72 compte 16 retours."), score: score(c.answer_id, "q02", "fail") };
  const html = draw(<SideAnswer head={<b>A</b>} cell={c} turn={turn} scale={SCALE} read onOpen={noop} />, FAKE);
  assert.match(html, /text-bad[^>]*>fail/);
  assert.match(html, /aria-label="PO&#x27;s grade 4"[^>]*><svg[^>]*lucide-smile[^]*?<\/svg> 4</);
  assert.match(html, /juste mais court/);
  assert.match(html, /figures: 16 missing/);
  assert.match(html, /Le thème 72 compte 16 retours/);
  assert.match(html, new RegExp(`fake trace ${c.answer_id}`));
  const moved = draw(<SideAnswer head={<b>A</b>} cell={c} turn={null} scale={SCALE} read onOpen={noop} />, FAKE);
  assert.match(moved, /The answer moved since/);
  assert.match(draw(<SideAnswer head={<b>A</b>} cell={null} turn={null} scale={SCALE} read onOpen={noop} />), /Not asked on this side/);
});

test("the comparison asks the API by plain session ids", () => {
  assert.equal(compareQuery({ a: 7, b: 9 }), "?a=7&b=9");
  assert.equal(compareQuery({ sessions: [112, 113] }), "?sessions=112%2C113");
  assert.equal(compareQuery({ sessions: null }), "");
  assert.equal(GEMMA, "local:vendor/gemma-test");
});
