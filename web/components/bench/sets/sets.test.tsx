/**
 * The question sets' card on fake data (the bench's generic part, round 4): the sets listed by folder with their marks
 * and « Edit set », the lead's read-only group, « Set ▾ » and « New set ▾ »; the pure groups and draft; the Edit set,
 * generator and conversation modals' contents; and the lines that say what the last import or conversation made. No
 * network: the queries are seeded or left pending.
 */
import assert from "node:assert/strict";
import { test } from "node:test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { TooltipProvider } from "@/components/ui/tooltip";
import { PLAIN, TargetProvider } from "../target";
import type { Session } from "../api";
import { SETS_KEY, type GeneratorView, type PromptPreview } from "./api";
import { ONE_SET, SETS, summary } from "./fixtures";
import { GeneratorBody, PromptView } from "./generator-dialog";
import { setGroups } from "./groups";
import { SetEditBody } from "./set-edit-dialog";
import { changed, draftOf, editOf, moved, newQuestion, nextId } from "./set-draft";
import { SetsCard } from "./sets-card";
import { SetsStatus } from "./sets-status";

const noop = () => {};
const FOLDERS = [{ name: "Ranking", sets: 1 }, { name: "Empty", sets: 0 }];

function render(node: ReactNode, seed: (client: QueryClient) => void = noop): string {
  const client = new QueryClient();
  client.setQueryData(["me"], { canAct: true });
  client.setQueryData(["bench", "activity"], [{ session_id: 4, set_id: SETS[0].set, queued: 2, running: 1 }]);
  client.setQueryData([...SETS_KEY, "folders"], FOLDERS);
  seed(client);
  return renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <TargetProvider renderer={{ ...PLAIN, name: "René" }}>
        <TooltipProvider>{node}</TooltipProvider>
      </TargetProvider>
    </QueryClientProvider>,
  );
}

const LISTED = [summary({ set: "qs-20261210-090000-FOLD", title: "In a folder", folder: "Ranking" }), ...SETS];

const card = (more: Partial<Parameters<typeof SetsCard>[0]> = {}) => (
  <SetsCard
    sets={LISTED}
    setId={SETS[0].set}
    onPick={noop}
    onGenerate={noop}
    onImported={noop}
    onThreadSet={noop}
    onDuplicated={noop}
    {...more}
  />
);

test("the groups: the folders (even empty), then no folder, then the lead's; older versions on demand", () => {
  const groups = setGroups(LISTED, FOLDERS, { older: false, inUse: null });
  assert.deepEqual(
    groups.map((g) => [g.key, g.sets.map((s) => s.set)]),
    [
      ["folder:Ranking", ["qs-20261210-090000-FOLD"]],
      ["folder:Empty", []],
      ["none", [SETS[0].set, SETS[3].set, SETS[4].set]],
      ["lead", [SETS[1].set]],
    ],
  );
  assert.ok(setGroups(LISTED, FOLDERS, { older: true, inUse: null }).at(-1)?.sets.some((s) => s.superseded));
  assert.ok(setGroups(LISTED, FOLDERS, { older: false, inUse: SETS[2].set }).at(-1)?.sets.some((s) => s.set === SETS[2].set));
});

test("the card lists the sets by folder, each with its dot, marks, questions and « Edit set »; no inline generator", () => {
  const html = render(card());
  assert.match(html, /aria-label="Question sets"/);
  assert.match(html, /aria-label="Question sets, by folder"/);
  for (const group of ["Ranking", "Empty", "No folder", "The lead&#x27;s sets"]) assert.match(html, new RegExp(`>${group}</span>`));
  assert.match(html, /aria-current="true" aria-label="Open Themes and requests in the workbench"/);
  assert.match(html, /aria-label="Edit Themes and requests"/);
  assert.match(html, /aria-label="View Golden · ranking \(the lead&#x27;s: read-only\)"/);
  assert.match(html, /aria-label="The lead&#x27;s set: read-only here/);
  assert.match(html, />golden:ranking v2</);
  assert.match(html, />conversation</);
  assert.match(html, />copy</);
  assert.match(html, />12 q</);
  assert.match(html, /aria-label="Folder Ranking: actions"/);
  assert.match(html, /New set/);
  assert.match(html, />Set</);
  assert.doesNotMatch(html, /question-generator/);
  assert.doesNotMatch(html, /superseded/); // the older version stays hidden
});

test("with no set and no folder, the card says so", () => {
  const html = render(card({ sets: [], setId: null }), (c) => c.setQueryData([...SETS_KEY, "folders"], []));
  assert.match(html, /No question set yet: generate or import one\./);
});

test("the draft: moved, a new id, a new question with no tool judged, read back whole, changed or not", () => {
  assert.deepEqual(moved(["a", "b", "c"], 0, 1), ["b", "a", "c"]);
  assert.deepEqual(moved(["a", "b"], 0, -1), ["a", "b"]);
  const draft = draftOf(ONE_SET, null);
  assert.equal(nextId(draft.questions), "q03");
  const added = newQuestion("q03", "Et le 74 ?", "figures", "q01");
  assert.equal(added.question.angle, "custom");
  assert.equal(added.question.tool_check, false);
  assert.equal(added.question.conversation, true);
  assert.equal(changed(draft, ONE_SET, null), false);
  const next = { ...draft, title: "  Mes   questions ", questions: [draft.questions[1], { ...draft.questions[0], figures: "retours = 17" }, added] };
  assert.equal(changed(next, ONE_SET, null), true);
  const edit = editOf(next);
  assert.equal(edit.title, "Mes questions");
  assert.deepEqual(edit.questions.map((q) => q.id), ["q02", "q01", "q03"]);
  assert.deepEqual(edit.questions[1].expected.figures, [{ label: "retours", value: "17" }]);
  assert.throws(() => editOf({ ...draft, questions: [{ ...draft.questions[0], figures: "no equals" }] }), /label = value/);
});

const editDialog = (id: string) => (
  <SetEditBody
    setId={id}
    summary={LISTED.find((s) => s.set === id)}
    folders={FOLDERS}
    layers={[{ id: "objects", label: "Objects" }]}
    onDone={noop}
    onDuplicated={noop}
  />
);

test("Edit set: name, folder, each question with its layer, order and removal, a new one, one Save", () => {
  const html = render(editDialog(SETS[4].set), (c) => c.setQueryData([...SETS_KEY, "set", SETS[4].set], ONE_SET));
  assert.match(html, /placeholder="No title: its id names it"/);
  assert.match(html, /aria-label="Folder"/);
  assert.match(html, /aria-label="q01: layer"/);
  assert.match(html, /aria-label="Move q02 down"[^>]*disabled=""|disabled=""[^>]*aria-label="Move q02 down"/);
  assert.match(html, /aria-label="Remove q01"/);
  assert.match(html, /retours du thème = 16/);
  assert.match(html, /aria-label="A new question"/);
  assert.match(html, /Save set/);
});

test("Edit set on the lead's set: read-only, with « Duplicate to edit » and no Save", () => {
  const gold = { ...ONE_SET, set: SETS[1].set, title: "Golden · ranking" };
  const html = render(editDialog(SETS[1].set), (c) => c.setQueryData([...SETS_KEY, "set", SETS[1].set], gold));
  assert.match(html, /The lead&#x27;s set: read-only so its sessions stay comparable/);
  assert.match(html, /Duplicate to edit/);
  assert.doesNotMatch(html, /Save set/);
  assert.doesNotMatch(html, /aria-label="A new question"/);
  assert.match(html, /readOnly=""|readonly=""/);
});

const VIEW: GeneratorView = {
  models: [
    { provider: "local", model: "gemma", default: true },
    { provider: "mistral", model: "mistral-large", refused: "no key in .env" },
  ],
  provider: "local",
  model: "gemma",
  params: [{ name: "temperature", label: "Temperature", help: "how varied", min: 0, max: 1, step: 0.05, default: 0, integer: false }],
  prompts: { questiongen: "3" },
  running: false,
};

test("the generator modal: the target's inputs, the model, its parameters, the folder, the prompt, Generate", () => {
  const html = render(
    <GeneratorBody onOpenChange={noop} inputs={<p>René&apos;s inputs</p>} settings={{ size: 3 }} blocked={null} running={false} progress={null} folders={FOLDERS} onStarted={noop} />,
    (c) => c.setQueryData([...SETS_KEY, "generator"], VIEW),
  );
  assert.match(html, /René&#x27;s inputs/);
  assert.match(html, /aria-label="The model that writes the questions"/);
  assert.match(html, />Temperature</);
  assert.match(html, /step="0.05"/);
  assert.match(html, /Lands in/);
  assert.match(html, /Show the prompt/);
  assert.match(html, /as it will be sent, no model called/);
  assert.match(html, />Generate</);
  const blocked = render(
    <GeneratorBody onOpenChange={noop} inputs={null} settings={{ size: 0 }} blocked="Pick at least one layer" running={false} progress={null} folders={[]} onStarted={noop} />,
    (c) => c.setQueryData([...SETS_KEY, "generator"], VIEW),
  );
  assert.match(blocked, /Pick at least one layer/);
});

test("the prompt, as it will be sent: each message by role, the calls listed, a shortfall said", () => {
  const preview: PromptPreview = {
    questions: [{ index: 1, angle: "theme-size", layer: "objects", follows: null, schema_name: "QuestionDraft", messages: [{ role: "system", content: "Tu écris une question." }, { role: "user", content: "<faits>thème 72</faits>" }] }],
    title: { index: null, angle: null, layer: null, follows: null, schema_name: "SetTitle", messages: [{ role: "user", content: "[question 1, as the model writes it]" }] },
    shortfall: [{ layer: "backlog", asked: 2, got: 0 }],
    prompts: {},
  };
  const html = render(<PromptView preview={preview} />);
  assert.match(html, />System</);
  assert.match(html, />User</);
  assert.match(html, /Tu écris une question\./);
  assert.match(html, /&lt;faits&gt;thème 72&lt;\/faits&gt;/);
  assert.match(html, /answers as QuestionDraft/);
  assert.match(html, /1 call for the questions, then one for the title/);
  assert.match(html, /backlog: 0 of 2/);
});

const SESSION: Session = {
  id: 31,
  set_id: SETS[3].set,
  name: "gemma-4-26b-a4b-3f9a",
  description: null,
  provider: "local",
  model: "google/gemma-4-26b-a4b",
  mode: "conversation",
  recorded: true,
  created_at: "2026-12-10T09:00:00Z",
  updated_at: "2026-12-10T09:00:00Z",
};

test("the last import and conversation are said while their set is in use, with the API's notes", () => {
  const imported = { set: summary({ set: "qs-new", questions: 5 }), imported_from: { set: "qs-old" }, notes: ["2 questions renumbered"] };
  const html = render(<SetsStatus setId="qs-new" imported={imported} threadSet={null} />);
  assert.match(html, /Imported as <code[^>]*>qs-new<\/code> from <code[^>]*>qs-old<\/code>: 5 questions, expected facts as the file wrote them\./);
  assert.match(html, /class="block text-warn">2 questions renumbered/);
  assert.equal(render(<SetsStatus setId="qs-other" imported={imported} threadSet={null} />), "");

  const made = { set: SETS[3], source: { thread_id: "chat-" + "a".repeat(32) }, notes: [], session: SESSION };
  const thread = render(<SetsStatus setId={SETS[3].set} imported={null} threadSet={made} />);
  assert.match(thread, /Taken from <code[^>]*>chat-a+<\/code>: 3 messages, René&#x27;s answers kept as the recorded session gemma-4-26b-a4b-3f9a\./);
  assert.doesNotMatch(thread, /René A|René B/);
});
