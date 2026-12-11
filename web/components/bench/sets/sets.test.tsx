/**
 * The question sets on fake data (the bench's generic part, round 6): the card (a folder selector and that folder's
 * sets, « Manage sets », « New set ▾ »); the side panel's list (the folder tree, each set's actions, the drafts), the
 * delete confirmation, the folder form; « Edit set » and a draft's « Save set »; the generator's four sections with
 * their labels aligned; the pure groups and draft. No network: the queries are seeded or left pending.
 */
import assert from "node:assert/strict";
import { test } from "node:test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { Dialog } from "@/components/ui/dialog";
import { TooltipProvider } from "@/components/ui/tooltip";
import { PLAIN, TargetProvider } from "../target";
import { SETS_KEY, type Draft, type GeneratorView, type PromptPreview } from "./api";
import { ONE_SET, SETS, summary } from "./fixtures";
import { canSendFolder, cleanFolder, FolderForm } from "./folders";
import { FORM_GRID, FormGrid, Row } from "./form-grid";
import { GeneratorPanel, PromptView } from "./generator-view";
import { setGroups } from "./groups";
import { DRAFT_KEY, DraftView, SetEditView } from "./set-editor";
import { changed, draftOf, editOf, moved, newQuestion, nextId } from "./set-draft";
import { SetsCard } from "./sets-card";
import { DeleteSetBody, DRAFTS_KEY, SetsManager } from "./sets-manager";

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
  <SetsCard sets={LISTED} folders={FOLDERS} setId={SETS[0].set} onPick={noop} onAsk={noop} onDuplicated={noop} older={false} onOlder={noop} {...more} />
);

/** The labels of every `Row` in the markup, in order. */
const rowLabels = (html: string) => [...html.matchAll(/data-row-label="[^"]*"[^>]*>([^<]+)</g)].map((m) => m[1]);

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

test("the card: the folder of the set in use and its sets only, « Manage sets », « New set ▾ », « Set ▾ »", () => {
  const html = render(card());
  assert.match(html, /aria-label="Question sets"/);
  assert.match(html, /aria-label="Folder in view"/);
  assert.match(html, /aria-label="Question sets in No folder"/);
  assert.match(html, /aria-current="true" aria-label="Open Themes and requests in the workbench"/);
  assert.match(html, /aria-label="Edit Themes and requests"/);
  assert.match(html, />conversation</);
  assert.match(html, />copy</);
  assert.match(html, />12 q</);
  assert.doesNotMatch(html, /In a folder/); // another folder's set: not in view
  assert.doesNotMatch(html, /Golden · ranking/);
  assert.match(html, /Manage sets/);
  assert.match(html, /New set/);
  assert.match(html, />Set</);
  // A set of a folder in use: that folder shows.
  const inFolder = render(card({ setId: "qs-20261210-090000-FOLD" }));
  assert.match(inFolder, /aria-label="Question sets in Ranking"/);
  assert.match(inFolder, /In a folder/);
});

test("with no set and no folder, the card says so", () => {
  const html = render(card({ sets: [], folders: [], setId: null }), (c) => c.setQueryData([...SETS_KEY, "folders"], []));
  assert.match(html, /No question set yet: generate or import one\./);
});

test("folders: a French name may be sent (round 6's root cause: the ASCII-only gate), the API judges the rest", () => {
  assert.equal(canSendFolder("Thèmes clés", null), true);
  assert.equal(canSendFolder("  l’équipe   produit ", null), true);
  assert.equal(cleanFolder("  l’équipe   produit "), "l’équipe produit");
  assert.equal(canSendFolder("   ", null), false);
  assert.equal(canSendFolder("Ranking ", "Ranking"), false);
  const html = render(<FolderForm renaming={null} onDone={noop} />);
  assert.match(html, /aria-label="Folder name"/);
  assert.match(html, /Letters of any language, digits, spaces, apostrophes, _ or -; at most 40 characters\./);
});

const manager = (more: Partial<Parameters<typeof SetsManager>[0]> = {}) => (
  <SetsManager sets={LISTED} folders={FOLDERS} setId={SETS[0].set} older={false} onOpen={noop} onEdit={noop} onDraft={noop} onDuplicated={noop} onRecorded={noop} {...more} />
);

test("the panel's list: the folder tree, a folder renamed or deleted once empty, each set's actions", () => {
  const html = render(manager(), (c) => c.setQueryData(DRAFTS_KEY, []));
  for (const group of ["Ranking", "Empty", "No folder", "The lead&#x27;s sets"]) assert.match(html, new RegExp(`>${group}</span>`));
  assert.match(html, /New folder/);
  assert.match(html, /aria-label="Rename Ranking"/);
  assert.match(html, /aria-label="Delete Ranking"[^>]*disabled=""|disabled=""[^>]*aria-label="Delete Ranking"/); // holds a set
  assert.match(html, /aria-label="Delete Empty"/);
  assert.doesNotMatch(html, /aria-label="Delete Empty"[^>]*disabled=""/);
  for (const action of ["Edit", "Duplicate", "Move", "Delete", "Open"]) assert.match(html, new RegExp(`aria-label="${action} Themes and requests`));
  assert.match(html, /aria-label="Record its session: the answers given in A real talk/);
  // The lead's set: View and Duplicate, never Edit, Move or Delete.
  assert.match(html, /aria-label="View Golden · ranking"/);
  assert.match(html, /aria-label="Duplicate Golden · ranking"/);
  assert.doesNotMatch(html, /aria-label="(Edit|Delete|Move) Golden · ranking/);
});

test("the panel's list starts with the drafts not saved yet", () => {
  const drafts = [{ id: "qs-20261211-100000-DRFT", origin: "generated" as const, title: "Brouillon", questions: 4, folder: null, created_at: "2026-12-11T10:00:00Z" }];
  const html = render(manager(), (c) => c.setQueryData(DRAFTS_KEY, drafts));
  assert.match(html, /Drafts, not saved/);
  assert.match(html, /aria-label="Open the draft Brouillon"/);
  assert.ok(html.indexOf("Drafts, not saved") < html.indexOf(">Ranking</span>"));
});

test("deleting a set asks first: « Delete set X? N questions. »", () => {
  const html = render(
    <Dialog>
      <DeleteSetBody s={SETS[0]} onDone={noop} />
    </Dialog>,
  );
  assert.match(html, /Delete set Themes and requests\?/);
  assert.match(html, /12 questions\./);
  assert.match(html, />Delete set</);
  assert.match(html, />Cancel</);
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

const editView = (id: string) => (
  <SetEditView setId={id} summary={LISTED.find((s) => s.set === id)} folders={FOLDERS} layers={[{ id: "objects", label: "Objects" }]} onDone={noop} onDuplicated={noop} />
);

test("Edit set in the panel: name and folder aligned, each question with its layer, order and removal, one Save", () => {
  const html = render(editView(SETS[4].set), (c) => c.setQueryData([...SETS_KEY, "set", SETS[4].set], ONE_SET));
  assert.deepEqual(rowLabels(html), ["Set name", "Folder"]);
  assert.match(html, /placeholder="No title: its id names it"/);
  assert.match(html, /aria-label="q01: layer"/);
  assert.match(html, /aria-label="Move q02 down"[^>]*disabled=""|disabled=""[^>]*aria-label="Move q02 down"/);
  assert.match(html, /aria-label="Remove q01"/);
  assert.match(html, /retours du thème = 16/);
  assert.match(html, /aria-label="A new question"/);
  assert.match(html, />Save</);
  assert.doesNotMatch(html, /Discard/);
});

test("Edit set on the lead's set: read-only, with « Duplicate to edit » and no Save", () => {
  const gold = { ...ONE_SET, set: SETS[1].set, title: "Golden · ranking" };
  const html = render(editView(SETS[1].set), (c) => c.setQueryData([...SETS_KEY, "set", SETS[1].set], gold));
  assert.match(html, /The lead&#x27;s set: read-only so its sessions stay comparable/);
  assert.match(html, /Duplicate to edit/);
  assert.doesNotMatch(html, />Save</);
  assert.doesNotMatch(html, /aria-label="A new question"/);
  assert.match(html, /readOnly=""|readonly=""/);
});

const DRAFT: Draft = {
  id: "qs-20261211-100000-TALK",
  origin: "conversation",
  folder: "Ranking",
  notes: ["1 message without an answer"],
  created_at: "2026-12-11T10:00:00Z",
  set: {
    ...ONE_SET,
    set: "qs-20261211-100000-TALK",
    title: "Revue du lundi",
    from_thread: { thread_id: "chat-" + "a".repeat(32) },
    questions: ONE_SET.questions.map((q, i) => ({ ...q, recorded: { status: i === 0 ? "done" : "error" } })),
  },
};

test("a draft in the panel: every question editable (a conversation's too), its notes, « Save set » and Discard", () => {
  const html = render(<DraftView draftId={DRAFT.id} folders={FOLDERS} layers={[]} onSaved={noop} onClosed={noop} />, (c) =>
    c.setQueryData(DRAFT_KEY(DRAFT.id), DRAFT),
  );
  assert.match(html, />from a conversation</);
  assert.match(html, /1 message without an answer/);
  assert.match(html, /value="Revue du lundi"/);
  assert.match(html, /answered there/);
  assert.match(html, /no answer there \(error\)/);
  assert.match(html, /aria-label="Remove q01"/);
  assert.doesNotMatch(html, /aria-label="q01: the question"[^>]*readonly/i);
  assert.match(html, />Save set</);
  assert.match(html, /> ?Discard</);
});

const VIEW: GeneratorView = {
  models: [
    { provider: "local", model: "gemma", default: true },
    { provider: "mistral", model: "mistral-large", refused: "no key in .env" },
  ],
  provider: "local",
  model: "gemma",
  params: [
    { name: "temperature", label: "Temperature", help: "how varied", min: 0, max: 1, step: 0.05, default: 0, integer: false },
    { name: "max_tokens", label: "Max tokens", help: "the answer's cap", min: 64, max: 4096, step: 64, default: 1024, integer: true },
  ],
  prompts: { questiongen: "3" },
  running: false,
};

const generator = (more: Partial<Parameters<typeof GeneratorPanel>[0]> = {}) => (
  <GeneratorPanel
    inputs={
      <FormGrid>
        <Row label="Layers">René&apos;s sliders</Row>
      </FormGrid>
    }
    settings={{ size: 3 }}
    blocked={null}
    running={false}
    job={null}
    progress={null}
    folders={FOLDERS}
    onDraft={noop}
    {...more}
  />
);

test("the generator: four numbered sections, every label in the same column template, the prompt folded", () => {
  const html = render(generator(), (c) => c.setQueryData([...SETS_KEY, "generator"], VIEW));
  const sections = [...html.matchAll(/<section aria-label="([^"]+)" data-section="(\d)"/g)].map((m) => `${m[2]} ${m[1]}`);
  assert.deepEqual(sections, ["1 What to generate", "2 Model and parameters", "3 Prompt preview", "4 Draft"]);
  // Aligned: every grid is the one template, and every label sits in its first column.
  const grids = html.match(/class="grid items-start[^"]*"/g) ?? [];
  assert.equal(grids.length, 3);
  for (const g of grids) assert.ok(g.includes(FORM_GRID));
  assert.deepEqual(rowLabels(html), ["Layers", "Lands in", "Model", "Temperature", "Max tokens"]);
  assert.match(html, /aria-label="The model that writes the questions"/);
  assert.match(html, /type="range"[^>]*step="0.05"/);
  assert.match(html, /aria-label="Max tokens: value"/);
  assert.match(html, /<details class="[^"]*"><summary[^>]*>Prompt preview<\/summary>/); // folded: no open attribute
  assert.match(html, /as it will be sent, no model called/);
  assert.match(html, />Generate a draft</);
  const blocked = render(generator({ settings: { size: 0 }, blocked: "Pick at least one layer" }), (c) =>
    c.setQueryData([...SETS_KEY, "generator"], VIEW),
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
