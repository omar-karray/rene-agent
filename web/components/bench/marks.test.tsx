/** The bench's marks, rendered on fake data: verdict, not answered, grade, state, mode, the grade picker, the tabs. */
import assert from "node:assert/strict";
import { test } from "node:test";
import { renderToStaticMarkup } from "react-dom/server";
import { SCALE } from "./fixtures";
import { GradeMark, GradePicker, ModeMark, StateMark, VerdictMark } from "./marks";
import { activeTab } from "./nav";

test("code's verdict, not answered and unchecked each read as their word", () => {
  assert.match(renderToStaticMarkup(<VerdictMark verdict="partial" />), />partial</);
  assert.match(renderToStaticMarkup(<VerdictMark verdict={null} notAnswered="timeout" />), /title="timed out">not answered</);
  assert.match(renderToStaticMarkup(<VerdictMark verdict={null} unchecked />), />for the PO</);
  assert.equal(renderToStaticMarkup(<VerdictMark verdict={null} />), "");
});

test("the grade is its emoji and number, its word on hover, nothing when not graded", () => {
  assert.match(renderToStaticMarkup(<GradeMark grade={4} scale={SCALE} />), /title="4 · OK">🙂 4</);
  assert.equal(renderToStaticMarkup(<GradeMark grade={null} scale={SCALE} />), "");
});

test("the picker offers the five grades and marks the one given", () => {
  const html = renderToStaticMarkup(<GradePicker value={5} scale={SCALE} onChange={() => {}} />);
  assert.equal(html.match(/role="radio"/g)?.length, 5);
  assert.match(html, /aria-checked="true" title="5 · Excellent"/);
});

test("a session's state and mode, a recording said as such", () => {
  assert.match(renderToStaticMarkup(<StateMark state="running" />), />running</);
  assert.match(renderToStaticMarkup(<ModeMark mode="conversation" />), />conversation</);
  assert.match(renderToStaticMarkup(<ModeMark mode="conversation" recorded />), />recorded</);
});

test("a session's page is under the Sessions tab, Sets and Results under theirs", () => {
  assert.equal(activeTab("/console/bench/42"), "/console/bench");
  assert.equal(activeTab("/console/bench/sets"), "/console/bench/sets");
  assert.equal(activeTab("/console/bench/results"), "/console/bench/results");
});
