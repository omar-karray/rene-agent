/** The Sessions page on fake data: its rules (models, Results' link, the tally, a launch's body) and its views. */
import assert from "node:assert/strict";
import { test } from "node:test";
import { renderToStaticMarkup } from "react-dom/server";
import type { ModelOption } from "../api";
import { row } from "../fixtures";
import { ONE_SET, SETS } from "../sets/fixtures";
import { defaultModel, launchBody, modelChoices, parseModel, resultsHref, tallyParts, toggledId, type Draft } from "./listing";
import { NewSessionForm } from "./new-session-form";
import { SessionsFilters, NO_FILTER } from "./sessions-filters";
import { SessionsView } from "./sessions-view";

const MODELS: ModelOption[] = [
  { provider: "local", model: "google/gemma-4-26b-a4b", default: true },
  { provider: "mistral", model: "mistral-medium-2604", default: true, refused: "MISTRAL_API_KEY is not set" },
  { provider: "local", model: "qwen/qwen3-30b-a3b" },
];
const noop = () => {};

test("a model reads as provider:model, both ways; the filter offers each once", () => {
  assert.deepEqual(parseModel("local:google/gemma-4-26b-a4b"), { provider: "local", model: "google/gemma-4-26b-a4b" });
  assert.equal(parseModel("nothing"), null);
  const choices = modelChoices(MODELS, [row({ provider: "google", model: "gemma-4-e4b" }), row()]);
  assert.deepEqual(choices, ["google:gemma-4-e4b", "local:google/gemma-4-26b-a4b", "local:qwen/qwen3-30b-a3b", "mistral:mistral-medium-2604"]);
});

test("a launch starts on the default that can answer; a refused one is never preselected", () => {
  assert.equal(defaultModel(MODELS), "local:google/gemma-4-26b-a4b");
  assert.equal(defaultModel([MODELS[1], MODELS[2]]), "local:qwen/qwen3-30b-a3b");
  assert.equal(defaultModel([MODELS[1]]), null);
});

test("the sessions picked lead to Results, in id order; a pick toggles", () => {
  assert.equal(resultsHref([9, 7]), "/console/bench/results?sessions=7,9");
  assert.deepEqual(toggledId([7, 9], 9), [7]);
  assert.deepEqual(toggledId([7], 9), [7, 9]);
});

test("code's tally keeps the parts above 0; not answered summed over its kinds", () => {
  assert.deepEqual(tallyParts({ passed: 2, failed: 1, partial: 0, not_answered: { timeout: 1, provider: 2 } }), [
    ["passed", 2],
    ["failed", 1],
    ["notAnswered", 3],
  ]);
  assert.deepEqual(tallyParts({}), []);
});

const DRAFT: Draft = {
  setId: ONE_SET.set,
  model: "local:google/gemma-4-26b-a4b",
  mode: "alone",
  pick: { kind: "all" },
  repeat: 1,
  writes: false,
  name: "gemma-4-26b-a4b-3f9a",
  description: "  ",
};

test("a launch's body: the model split, the questions as picked, the repeat held to 1–10, blanks as null", () => {
  assert.deepEqual(launchBody(DRAFT), {
    body: {
      set_id: ONE_SET.set,
      provider: "local",
      model: "google/gemma-4-26b-a4b",
      mode: "alone",
      questions: null,
      limit: null,
      writes: false,
      repeat: 1,
      name: "gemma-4-26b-a4b-3f9a",
      description: null,
    },
  });
  const first = launchBody({ ...DRAFT, pick: { kind: "first", n: 3 }, repeat: 40 });
  assert.ok("body" in first && first.body.limit === 3 && first.body.repeat === 10);
  const some = launchBody({ ...DRAFT, pick: { kind: "some", ids: ["q02"] } });
  assert.ok("body" in some && some.body.questions?.[0] === "q02");
  assert.deepEqual(launchBody({ ...DRAFT, pick: { kind: "some", ids: [] } }), { blocked: "questions" });
  assert.deepEqual(launchBody({ ...DRAFT, setId: "" }), { blocked: "set" });
  assert.deepEqual(launchBody({ ...DRAFT, model: "" }), { blocked: "model" });
});

const view = (more: Partial<Parameters<typeof SessionsView>[0]> = {}) =>
  renderToStaticMarkup(
    <SessionsView
      rows={[row(), row({ id: 9, name: "qwen3-run", state: "running", recorded: true, mode: "conversation", grades: { answered: 0, graded: 0, mean: null, counts: {}, good_share: null } })]}
      filtered={false}
      filters={null}
      setTitles={{ [row().set_id]: "Themes and requests" }}
      picked={[]}
      canAct
      error={null}
      onNew={noop}
      onPick={noop}
      onClearPicked={noop}
      onDescribe={noop}
      onRemove={noop}
      {...more}
    />,
  );

test("each session is a row: its name to its page, set, model, mode, state, code's tally and the grades", () => {
  const html = view();
  assert.match(html, /href="\/console\/bench\/7"[^>]*>gemma-4-26b-a4b-3f9a</);
  assert.match(html, /tool set v2, prompt v18/);
  assert.match(html, />Themes and requests</);
  assert.match(html, />local:google\/gemma-4-26b-a4b</);
  assert.match(html, />1 pass</);
  assert.match(html, />1 fail</);
  assert.match(html, /mean 4\.0 · 100 % at 4\+/);
  assert.match(html, />recorded</);
  assert.match(html, />running</);
  assert.match(html, />not graded</);
});

test("a running session cannot be deleted; a reviewer's row actions are greyed", () => {
  assert.match(view(), /disabled=""[^>]*aria-label="Delete qwen3-run"[^>]*title="Stop it first/);
  assert.match(view({ canAct: false }), /disabled=""[^>]*aria-label="Rename or describe gemma-4-26b-a4b-3f9a"/);
});

test("the sessions picked lead to Results; none picked, the button waits", () => {
  assert.match(view({ picked: [9, 7] }), /href="\/console\/bench\/results\?sessions=7,9"[^>]*>.*Results for 2 sessions/);
  assert.match(view({ picked: [7] }), /aria-label="Pick gemma-4-26b-a4b-3f9a for Results"[^>]*checked=""/);
  assert.match(view(), /disabled=""[^>]*title="tick sessions in the table/);
});

test("empty: no session yet, or no match under filters", () => {
  assert.match(view({ rows: [] }), /No session yet/);
  assert.match(view({ rows: [], filtered: true }), /No session matches these filters\./);
});

test("the filters offer the sets and the models", () => {
  const html = renderToStaticMarkup(<SessionsFilters sets={SETS} models={["local:a", "mistral:b"]} value={NO_FILTER} onChange={noop} />);
  assert.match(html, /<option value="qs-20261207-090000-ABCD">Themes and requests<\/option>/);
  assert.match(html, /<option value="mistral:b">mistral:b<\/option>/);
});

const form = (more: Partial<Parameters<typeof NewSessionForm>[0]> = {}) =>
  renderToStaticMarkup(
    <NewSessionForm
      sets={SETS}
      models={MODELS}
      initialSet={SETS[0].set}
      questions={ONE_SET.questions}
      canAct
      pending={false}
      error={null}
      onSetId={noop}
      onLaunch={noop}
      {...more}
    />,
  );

test("the new session form: the set given, the default model, a refused one greyed with why, a drawn name", () => {
  const html = form();
  assert.match(html, /<option value="qs-20261207-090000-ABCD" selected="">/);
  assert.match(html, /<option value="local:google\/gemma-4-26b-a4b" selected="">local:google\/gemma-4-26b-a4b \(default\)<\/option>/);
  assert.match(html, /<option value="mistral:mistral-medium-2604" disabled="">mistral:mistral-medium-2604 \(default\) \(MISTRAL_API_KEY is not set\)<\/option>/);
  assert.match(html, /value="gemma-4-26b-a4b-[0-9a-f]{4}"/);
  assert.match(html, /All 2/);
  assert.match(html, /> Launch</);
});

test("a conversation's set is replayed in conversation mode only; a set that writes offers the opt-in", () => {
  const talk = form({ initialSet: SETS[3].set });
  assert.match(talk, /disabled=""[^>]*\/>alone|type="radio"[^>]*disabled=""/);
  assert.match(talk, /replays its turns in order/);
  assert.match(form({ initialSet: SETS[4].set }), /Also ask the 2 questions that write/);
});

test("no set picked or a reviewer: the launch waits, and says why", () => {
  assert.match(form({ initialSet: null }), /Pick a set\./);
  assert.match(form({ canAct: false }), /Read-only account/);
});
