/** Results' views, rendered on fake data with `renderToStaticMarkup` (tables, not charts: Recharts draws nothing on
 * the server): the pass, the comparison, the side panel's bodies and answer card, the selection and the picker, the
 * URL. */
import assert from "node:assert/strict";
import { test } from "node:test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { SCALE, row, turns } from "../fixtures";
import { TargetProvider, PLAIN, type TargetRenderer } from "../target";
import { AnswerCardView, TraceDrawn } from "./answer-card";
import { GEMMA, results, versus } from "./fixtures";
import { GroupAnswers } from "./panel";
import { ResultsView } from "./results-view";
import { SelectionBar } from "./selection-bar";
import { PickedChips, SessionChoices } from "./session-picker";
import { readUrl, urlQuery } from "./url";
import { VersusView } from "./versus-view";
import { WhyMissed } from "./why-missed";

const FAKE: TargetRenderer = {
  name: "Fake",
  Trace: () => <p>fake-trace</p>,
  AnswerFacts: () => <p>fake-facts</p>,
  Summary: ({ figures }) => <p>fake-summary {JSON.stringify(figures)}</p>,
};

function render(node: ReactElement, renderer: TargetRenderer = FAKE): string {
  const client = new QueryClient();
  return renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <TargetProvider renderer={renderer}>{node}</TargetProvider>
    </QueryClientProvider>,
  );
}

const noop = () => {};

test("the pass: banner, a tile per model with the PO's grades beside code's rate, the legend with variants", () => {
  const html = render(<ResultsView r={results()} scale={SCALE} labels={{}} onAnswer={noop} view="table" />);
  assert.match(html, /Incomplete pass/);
  assert.match(html, /4 answers not answered: mistral-medium-test out of credits \(402\); ask them again from their session/);
  assert.match(html, /aria-label="Each model over the pass"/);
  assert.match(html, />80%</);
  assert.match(html, /PO&#x27;s grade/);
  assert.match(html, />3\.8</);
  assert.match(html, /80 % at 4\+ · graded 5 of 10/);
  assert.match(html, /😐 1 · 🙂 4/);
  assert.match(html, /not graded yet/);
  assert.match(html, /ran with v2\.6/);
});

test("the pass's tables: why it missed, speed, trend, by layer, by area with each model's figures folded", () => {
  const html = render(<ResultsView r={results()} scale={SCALE} labels={{ tool: "tool choice" }} onAnswer={noop} view="table" />);
  assert.match(html, /aria-label="Why it missed"/);
  assert.match(html, /tool choice/);
  assert.match(html, /aria-label="Speed"/);
  assert.match(html, /12\.3 s/);
  assert.match(html, /1,200 in · 90 out/);
  assert.match(html, /No version of the pass has a complete session yet/);
  assert.match(html, /aria-label="By layer"/);
  assert.match(html, /75% \(3\/4\)/);
  assert.match(html, /aria-label="By area"/);
  assert.match(html, /wiki et docs/);
  assert.match(html, /Fake&#x27;s figures/);
  assert.match(html, /fake-summary \{&quot;marker&quot;:&quot;gemma-figures&quot;\}/);
  assert.match(html, /No figure for this model/);
});

test("an empty selection says what to do", () => {
  const empty = results({ models: [], selection: { ...results().selection, sessions: [] } });
  assert.match(render(<ResultsView r={empty} scale={SCALE} labels={{}} onAnswer={noop} />), /No session to read/);
  const unanswered = results({ models: [] });
  assert.match(render(<ResultsView r={unanswered} scale={SCALE} labels={{}} onAnswer={noop} />), /hold no answer yet/);
});

test("why it missed lists a model's answers for a check by session name, each to open beside the page", () => {
  const html = render(<WhyMissed r={results()} labels={{}} onAnswer={noop} view="table" picked={{ check: "figures", model: GEMMA }} />);
  assert.match(html, /gemma-test · figures: 1 answer/);
  assert.match(html, /q02/);
  assert.match(html, /gemma-counts-77b1/);
  assert.match(html, />fail</);
});

test("the comparison: each side by its session's name, description and variants, tallies, grades, the difference", () => {
  const html = render(<VersusView v={versus()} scale={SCALE} onGroup={noop} onQuestion={noop} view="table" />);
  assert.match(html, /gemma-before-1a2b/);
  assert.match(html, /prompt v18/);
  assert.match(html, /ran with v2\.7/);
  assert.match(html, /2 pass · 0 partial · 0 fail · 1 not answered/);
  assert.match(html, /mean 4\.5/);
  assert.match(html, /B against A: \+1 fail, −1 not answered/);
  assert.match(html, /two sessions · per area/);
  assert.doesNotMatch(html, /René A|deck|Session of/);
});

test("the comparison's table and what changed: both verdicts and both grades, never an arrow", () => {
  const html = render(<VersusView v={versus()} scale={SCALE} onGroup={noop} onQuestion={noop} view="table" />);
  assert.match(html, /comptages/);
  assert.match(html, /−1 pass, \+1 fail/);
  assert.match(html, /aria-label="Questions whose verdicts differ between the sides"/);
  assert.match(html, /title="A pass \/ B fail"/);
  assert.match(html, /🙂 4/);
  assert.match(html, /😞 1/);
  assert.doesNotMatch(html, /→/);
  assert.match(html, /Fake&#x27;s figures, per side/);
  assert.match(html, /side-a-figures/);
});

test("the side panel's group: the focused question first, each side's answer card, a side not asked said", () => {
  const v = versus();
  const group = { ...v.groups[0], questions: [...v.groups[0].questions, { ...v.groups[0].questions[0], key: "golden:x:q03", label: "q03", b: null }] };
  const html = render(<GroupAnswers v={v} group={group} focus="golden:x:q02" scale={SCALE} />);
  assert.ok(html.indexOf(">q02<") < html.indexOf(">q01<"));
  assert.match(html, /Not asked on this side/);
  assert.match(html, /#2 · q02/);
});

test("an answer card: verdict and grade side by side, comment, reasons, checks, text, the target's facts and trace", () => {
  const [graded, failed] = turns();
  const cell = { session_id: 7, answer_id: graded.id, question_id: "q01" };
  const html = render(<AnswerCardView head={<b>side</b>} cell={cell} turn={graded} scale={SCALE} trace={(open) => (open ? <p>the-trace</p> : null)} traceOpen />);
  assert.match(html, />pass</);
  assert.match(html, /🙂 4/);
  assert.match(html, /PO&#x27;s comment/);
  assert.match(html, /juste/);
  assert.match(html, /aria-label="Code&#x27;s checks"/);
  assert.match(html, /16 retours/);
  assert.match(html, /fake-facts/);
  assert.match(html, /the-trace/);
  const closed = render(<AnswerCardView head={null} cell={{ ...cell, answer_id: failed.id }} turn={failed} scale={SCALE} trace={(open) => (open ? <p>the-trace</p> : null)} />);
  assert.match(closed, />fail</);
  assert.match(closed, /cites: TH-72 missing/);
  assert.doesNotMatch(closed, /the-trace/);
  assert.match(render(<AnswerCardView head={null} cell={cell} turn={null} scale={SCALE} trace={() => null} />), /This answer is gone/);
});

test("the trace is the target's own; the plain renderer shows its JSON", () => {
  const [t] = turns();
  const followed = { answer: t, score: t.score, trace: { calls: [] }, run: null, prompts: {} };
  assert.match(render(<TraceDrawn followed={followed} />), /fake-trace/);
  assert.match(render(<TraceDrawn followed={followed} />, PLAIN), /&quot;calls&quot;: \[\]/);
});

test("the selection bar: the default pass pressed, the sessions read as chips by name and model, the source line", () => {
  const html = render(<SelectionBar results={results()} given={null} onGiven={noop} />);
  assert.match(html, /aria-pressed="true"[^>]*>Default pass/);
  assert.match(html, /gemma-wiki-3f9a/);
  assert.match(html, /title="tool set v2\.6, prompt v18"/);
  assert.match(html, /reads 2 sessions \(#112, #113\)/);
  const given = render(<SelectionBar results={results()} given={[112, 113]} onGiven={noop} />);
  assert.match(given, /value="112, 113"/);
});

test("the picker lists sessions by name, model and description; picked ones stay as chips", () => {
  const rows = [row(), row({ id: 9, name: "medium-run-0c1d", model: "mistral-medium", description: null })];
  const html = render(<SessionChoices rows={rows} ticked={[{ id: 9, name: "medium-run-0c1d", model: "mistral-medium" }]} onToggle={noop} />);
  assert.match(html, /gemma-4-26b-a4b-3f9a/);
  assert.match(html, /tool set v2, prompt v18/);
  assert.match(html, /type="checkbox"[^>]*checked=""/);
  assert.match(render(<SessionChoices rows={[]} ticked={[]} onToggle={noop} />), /No session matches/);
  assert.match(render(<SessionChoices rows={rows} ticked={[]} single onToggle={noop} />), /type="radio"/);
  assert.match(render(<PickedChips picked={[{ id: 9, name: "medium-run-0c1d", model: "mistral-medium" }]} onRemove={noop} />), /aria-label="Remove medium-run-0c1d"/);
});

test("the URL: the Sessions table's ?sessions=7,9, two runs' ?a=7&b=9; a malformed value reads as absent", () => {
  const read = (q: string) => readUrl(new URLSearchParams(q));
  assert.deepEqual(read("sessions=7,9"), { given: [7, 9], sides: null });
  assert.deepEqual(read("a=7&b=9"), { given: null, sides: { a: 7, b: 9 } });
  assert.deepEqual(read("sessions=7,x&a=138:a&b=9"), { given: null, sides: null });
  assert.deepEqual(read(""), { given: null, sides: null });
  assert.equal(urlQuery({ given: [7, 9], sides: null }), "?sessions=7,9");
  assert.equal(urlQuery({ given: null, sides: { a: 7, b: 9 } }), "?a=7&b=9");
  assert.equal(urlQuery({ given: null, sides: null }), "");
});
