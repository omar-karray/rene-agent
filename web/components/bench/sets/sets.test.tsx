/**
 * The question sets on fake data (the bench's generic part, rounds 6 to 8): the card (one line: the loaded set and its
 * menu, « Load a set… », « New set ▾ »; a sentence when none is loaded); the loaded set kept per browser; the manager's two panes (the places, the rows with their actions in
 * words, a drop moving sets, the selection bar, the delete confirmation, the lead's sets read-only, a folder renamed in
 * place); « Edit set » and a draft's « Save set » in the modal standard; the generator's three steps, labels above;
 * the pure rules. No network: the queries are seeded or left pending.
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
import { FORM_GRID, FormGrid, Row } from "./form-grid";
import { GeneratorPanel, PromptView } from "./generator-view";
import { DRAFT_KEY, DraftView, SetEditView } from "./set-editor";
import { changed, draftOf, editOf, moved, newQuestion, nextId } from "./set-draft";
import { SetsCard } from "./sets-card";
import { folderOf, parseLoadedSet } from "./loaded-set";
import { dragged, places, setsOf, sourceOf, tickAll, toMove, type Place } from "./manager-model";
import { dropHandler } from "./manager-places";
import { SelectionBar } from "./manager-rows";
import { deleteWords, DRAFTS_KEY, openChosen, SetsManagerFrame, useSetsManager, type ManagerState } from "./sets-manager";
import { viewSize } from "./sets-dialog";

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
  <SetsCard loaded={SETS[0]} folderName="Not in a folder" onAsk={noop} onDuplicated={noop} superseded={1} older={false} onOlder={noop} {...more} />
);

test("the card, a set loaded: one line, its name opens its menu, its facts, « Load a set… » and « New set ▾ »", () => {
  const html = render(card());
  assert.match(html, /aria-label="Question sets"/);
  assert.match(html, /aria-label="Themes and requests: its actions"/);
  assert.match(html, /data-set-menu="true"/);
  assert.match(html, />Themes and requests</);
  assert.match(html, />12 questions</);
  assert.match(html, /data-folder="true".*>Not in a folder</);
  assert.match(html, /data-variant="outline"[^>]*data-load="true"[^>]*>Load a set…</);
  assert.match(html, /New set/);
  assert.doesNotMatch(html, /This set/);
  // No set list, no folder select, no « Manage sets »: loading goes through the modal.
  assert.doesNotMatch(html, /<ul|<li|<select|Manage sets|Folder</);
});

test("the card, no set loaded (a first visit): one sentence, « Load a set… » the primary", () => {
  const html = render(card({ loaded: null, folderName: null }));
  assert.match(html, /No set loaded\. Load one to ask its questions, or make a new one\./);
  assert.match(html, /data-variant="default"[^>]*data-load="true"[^>]*>Load a set…</);
  assert.doesNotMatch(html, /data-set-menu|<ul|<select/);
});

test("the loaded set kept per browser: a stored id read back, anything else none; its folder as the card says it", () => {
  assert.equal(parseLoadedSet(JSON.stringify("qs-20261210-090000-FOLD")), "qs-20261210-090000-FOLD");
  for (const raw of [null, "", "not json", JSON.stringify(""), JSON.stringify(12), JSON.stringify({ set: "x" })]) assert.equal(parseLoadedSet(raw), null);
  assert.equal(folderOf({ read_only: true, folder: null }), "Lead sets");
  assert.equal(folderOf({ read_only: false, folder: "Ranking" }), "Ranking");
  assert.equal(folderOf({ read_only: false, folder: null }), "Not in a folder");
});

/** The labels of every `Row` in the markup, in order. */
const rowLabels = (html: string) => [...html.matchAll(/data-row-label="[^"]*"[^>]*>([^<]+)</g)].map((m) => m[1]);

const MINE = [
  summary({ set: "qs-20261210-090000-FOLD", title: "In a folder", folder: "Ranking" }),
  summary({ set: "qs-20261210-090000-FLD2", title: "Also in it", folder: "Ranking", questions: 4 }),
  ...SETS,
];
const RANKING = [{ name: "Ranking", sets: 2 }, { name: "Empty", sets: 0 }];

/** The manager on fake sets, its state as the hook makes it, then `more` laid over it (ticks, a folder renamed…). */
function Manager({ more = {}, setId = SETS[0].set }: { more?: Partial<ManagerState>; setId?: string | null }) {
  const state = useSetsManager({ sets: MINE, folders: RANKING, setId, older: false }, { onOpen: noop, onEdit: noop, onDraft: noop, onDuplicated: noop, onRecorded: noop });
  return (
    <Dialog open>
      <SetsManagerFrame state={{ ...state, ...more }} onClose={noop} />
    </Dialog>
  );
}
const manager = (more: Partial<ManagerState> = {}, setId?: string | null) =>
  render(<Manager more={more} setId={setId} />, (c) => {
    c.setQueryData(DRAFTS_KEY, []);
    c.setQueryData([...SETS_KEY, "folders"], RANKING);
  });

/** The markup of one row (from its `data-set` to the next row). */
const rowOf = (html: string, id: string) => {
  const start = html.indexOf(`data-set="${id}"`);
  assert.ok(start >= 0, `no row ${id}`);
  const next = html.indexOf("data-set=", start + 1);
  return html.slice(start, next < 0 ? undefined : next);
};

test("the manager's places: All sets, each folder with its count, the sets in none, the lead's; drops only on folders", () => {
  const listed = places(MINE, RANKING, 0);
  assert.deepEqual(
    listed.map((p) => [p.key, p.count, p.droppable]),
    [
      ["all", 7, false],
      ["folder:Ranking", 2, true],
      ["folder:Empty", 0, true],
      ["none", 3, true],
      ["lead", 2, false],
    ],
  );
  assert.equal(places(MINE, RANKING, 2)[1].key, "drafts");
  assert.deepEqual(setsOf(MINE, RANKING, "folder:Ranking", "").map((s) => s.set), ["qs-20261210-090000-FOLD", "qs-20261210-090000-FLD2"]);
  assert.deepEqual(setsOf(MINE, RANKING, "all", "also").map((s) => s.set), ["qs-20261210-090000-FLD2"]);
  assert.deepEqual(setsOf(MINE, RANKING, "lead", "").map((s) => s.read_only), [true, true]);
  assert.deepEqual(SETS.map(sourceOf), ["generated", "lead", "lead", "conversation", "copy"]);
});

test("the manager: two panes, the places on the left, the chosen place's sets as rows with their columns, a search", () => {
  const html = manager();
  assert.match(html, /<nav aria-label="Folders"/);
  for (const place of ["All sets", "Ranking", "Empty", "Not in a folder", "Lead sets"]) assert.match(html, new RegExp(`>${place}</span>`));
  assert.match(html, /New folder/);
  assert.match(html, /aria-label="Actions for the folder Ranking"/);
  // The set in use sits in no folder: that place opens, its rows under their columns.
  assert.match(html, /aria-current="true"[^>]*>.*?>Not in a folder</);
  for (const column of ["Name", "Questions", "Source", "Created"]) assert.match(html, new RegExp(`>${column}</span>`));
  assert.match(html, /placeholder="Search sets"/);
  const row = rowOf(html, SETS[0].set);
  assert.match(row, /aria-label="Select Themes and requests"/);
  assert.match(row, />in use</);
  assert.match(row, />generated</);
  // Actions in words, never a row of icons.
  assert.match(row, /aria-label="Open Themes and requests in the workbench"[^>]*>Open</);
  assert.match(row, /aria-label="Edit Themes and requests"[^>]*>Edit</);
  assert.match(row, /aria-label="More actions for Themes and requests"[^>]*>⋯</);
  assert.doesNotMatch(row, /<svg/);
  assert.doesNotMatch(html, /In a folder/); // another place's set
  assert.match(html, />Open in workbench</);
  assert.match(html, />Close</);
});

test("« Load a set… » opens the manager on the loaded set: its row chosen; the primary or a double-click loads", () => {
  const html = manager({}, SETS[0].set);
  assert.match(html, new RegExp(`aria-selected="true" data-set="${SETS[0].set}"`));
  assert.doesNotMatch(html, /data-primary="true"[^>]*disabled/); // the loaded set chosen: « Open in workbench » can go
  const opened: string[] = [];
  const seen: ManagerState[] = [];
  function Probe() {
    seen.push(useSetsManager({ sets: MINE, folders: RANKING, setId: SETS[0].set, older: false }, { onOpen: (id) => opened.push(id), onEdit: noop, onDraft: noop, onDuplicated: noop, onRecorded: noop }));
    return null;
  }
  render(<Probe />, (c) => c.setQueryData(DRAFTS_KEY, []));
  const m = seen[0];
  assert.equal(m.chosen?.set, SETS[0].set);
  openChosen(m); // « Open in workbench »
  m.actions.open(MINE[0]); // a row's double-click calls the same
  assert.deepEqual(opened, [SETS[0].set, MINE[0].set]);
  openChosen({ ...m, chosen: null }); // nothing chosen: nothing loads
  assert.equal(opened.length, 2);
});

test("the lead's sets: no tick, no menu, Open and Duplicate only, the reason said once", () => {
  const html = manager({}, SETS[1].set);
  assert.match(html, /aria-current="true"[^>]*>.*?>Lead sets</);
  assert.equal(html.match(/Lead sets are read-only: duplicate to change one\./g)?.length, 1);
  const row = rowOf(html, SETS[1].set);
  assert.match(row, /data-lead="true"/);
  assert.match(row, /draggable="false"/);
  assert.match(row, />Open</);
  assert.match(row, /aria-label="Duplicate Golden · ranking"[^>]*>Duplicate</);
  assert.doesNotMatch(row, /type="checkbox"/);
  assert.doesNotMatch(row, /More actions|>Edit</);
  // Never ticked by « Select all ».
  assert.deepEqual([...tickAll(new Set(), MINE)].includes(SETS[1].set), false);
});

test("a drop on a folder moves the dragged sets there; on « Not in a folder », out of any; elsewhere, nothing", () => {
  const moves: [string[], string | null][] = [];
  const move = (ids: string[], folder: string | null) => moves.push([ids, folder]);
  const event = (ids: string[]) => ({
    preventDefault: noop,
    dataTransfer: { getData: (type: string) => (type === "application/x-bench-sets" ? JSON.stringify(ids) : "") } as unknown as DataTransfer,
  });
  const [, ranking, , none, lead] = places(MINE, RANKING, 0) as Place[];
  dropHandler(ranking, move)(event([SETS[0].set]));
  dropHandler(none, move)(event(["qs-20261210-090000-FOLD", "qs-20261210-090000-FLD2"]));
  dropHandler(lead, move)(event([SETS[3].set]));
  dropHandler(ranking, move)({ preventDefault: noop, dataTransfer: { getData: () => "" } as unknown as DataTransfer }); // a text drop
  assert.deepEqual(moves, [
    [[SETS[0].set], "Ranking"],
    [["qs-20261210-090000-FOLD", "qs-20261210-090000-FLD2"], null],
  ]);
  // A ticked row carries every tick; an unticked one, itself. A set already there is not moved again.
  assert.deepEqual(dragged("a", new Set(["a", "b"])), ["a", "b"]);
  assert.deepEqual(dragged("c", new Set(["a", "b"])), ["c"]);
  assert.deepEqual(toMove(["qs-20261210-090000-FOLD", SETS[0].set], MINE, "Ranking"), [SETS[0].set]);
});

test("ticked rows show the bar « N selected · Move to… · Delete… », and the delete asks first", () => {
  const html = manager({ ticked: new Set([SETS[0].set, SETS[3].set]) });
  assert.match(html, /data-selection-bar/);
  assert.match(html, />2 selected</);
  assert.match(html, />Move to…</);
  assert.match(html, />Delete…</);
  assert.match(html, />Clear</);
  assert.doesNotMatch(manager(), /data-selection-bar/);
  assert.equal(renderToStaticMarkup(<SelectionBar count={0} onMove={noop} onDelete={noop} onClear={noop} />), "");
  assert.deepEqual(deleteWords([SETS[0]]), { title: "Delete set Themes and requests?", body: deleteWords([SETS[0]]).body, action: "Delete set" });
  assert.match(deleteWords([SETS[0]]).body, /^12 questions\./);
  assert.deepEqual(
    { ...deleteWords([SETS[0], SETS[3]]), body: deleteWords([SETS[0], SETS[3]]).body.split(".")[0] },
    { title: "Delete 2 sets?", body: "15 questions in all", action: "Delete 2 sets" },
  );
});

test("a folder renamed in place: its name in a field, Enter to save, Esc to cancel; the API's refusal under it", () => {
  const base = { renaming: "Ranking", creating: false, pending: false, error: null, start: noop, startNew: noop, stop: noop, rename: noop, create: noop, remove: noop };
  const html = manager({ edit: base });
  assert.match(html, /aria-label="New name for Ranking"[^>]*value="Ranking"|value="Ranking"[^>]*aria-label="New name for Ranking"/);
  assert.match(html, /Enter to save, Esc to cancel\./);
  const refused = manager({ edit: { ...base, error: "a folder 'Empty' exists already" } });
  assert.match(refused, /role="alert"[^>]*>a folder &#x27;Empty&#x27; exists already</);
  const creating = manager({ edit: { ...base, renaming: null, creating: true } });
  assert.match(creating, /aria-label="Folder name"/);
  assert.match(creating, /Letters of any language/);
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
  <Dialog open>
    <SetEditView setId={id} summary={LISTED.find((s) => s.set === id)} folders={FOLDERS} layers={[{ id: "objects", label: "Objects" }]} onClose={noop} onDone={noop} onDuplicated={noop} />
  </Dialog>
);

test("Edit set in the modal: labels above, each question with its layer and its « ⋯ », one « Save set »", () => {
  const html = render(editView(SETS[4].set), (c) => c.setQueryData([...SETS_KEY, "set", SETS[4].set], ONE_SET));
  assert.match(html, /Edit qs-20261208-120000-COPY/);
  for (const label of ["Set name", "Folder", "Expected figures", "Expected cites", "New question"]) assert.match(html, new RegExp(`<label[^>]*>${label}</label>`));
  assert.match(html, /placeholder="No title: its id names it"/);
  assert.match(html, /aria-label="q01: layer"/);
  assert.match(html, /aria-label="Actions for q02"/);
  assert.match(html, /retours du thème = 16/);
  assert.match(html, /data-primary="true"[^>]*>Save set</);
  assert.match(html, /Nothing changed yet\./); // the primary waits, and says why
  assert.doesNotMatch(html, /Discard/);
});

test("Edit set on the lead's set: read-only, « Duplicate to edit » is the primary", () => {
  const gold = { ...ONE_SET, set: SETS[1].set, title: "Golden · ranking" };
  const html = render(editView(SETS[1].set), (c) => c.setQueryData([...SETS_KEY, "set", SETS[1].set], gold));
  assert.match(html, /Lead sets are read-only so their sessions stay comparable/);
  assert.match(html, /data-primary="true"[^>]*>Duplicate to edit</);
  assert.doesNotMatch(html, />Save set</);
  assert.doesNotMatch(html, /New question/);
  assert.doesNotMatch(html, /Actions for q01/);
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

test("a draft in the modal: every question editable (a conversation's too), its notes, « Save set » and « Discard draft »", () => {
  const html = render(
    <Dialog open>
      <DraftView draftId={DRAFT.id} folders={FOLDERS} layers={[]} onClose={noop} onSaved={noop} onClosed={noop} />
    </Dialog>,
    (c) => c.setQueryData(DRAFT_KEY(DRAFT.id), DRAFT),
  );
  assert.match(html, />from a conversation</);
  assert.match(html, /1 message without an answer/);
  assert.match(html, /value="Revue du lundi"/);
  assert.match(html, /answered there/);
  assert.match(html, /no answer there \(error\)/);
  assert.match(html, /aria-label="Actions for q01"/);
  assert.doesNotMatch(html, /aria-label="q01: the question"[^>]*readonly/i);
  assert.match(html, /data-primary="true"[^>]*>Save set</);
  assert.match(html, />Discard draft</);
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
  <Dialog open>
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
      onClose={noop}
      onDraft={noop}
      {...more}
    />
  </Dialog>
);

test("the generator: three numbered steps, labels above their controls, the prompt folded, « Generate a draft » the primary", () => {
  const html = render(generator(), (c) => c.setQueryData([...SETS_KEY, "generator"], VIEW));
  const sections = [...html.matchAll(/<section aria-label="([^"]+)" data-section="(\d)"/g)].map((m) => `${m[2]} ${m[1]}`);
  assert.deepEqual(sections, ["1 What to generate", "2 Model and parameters", "3 The prompt, as it will be sent"]);
  const grids = html.match(/class="grid min-w-0[^"]*"/g) ?? [];
  assert.equal(grids.length, 2);
  for (const g of grids) assert.ok(g.includes(FORM_GRID));
  assert.deepEqual(rowLabels(html), ["Layers", "Temperature", "Max tokens"]);
  assert.match(html, /<label[^>]*>The model that writes the questions<\/label>/);
  // The draft's folder sits in step 1's head, its hint on hover; the range keeps the kit's round ring, no box at rest.
  assert.match(html, /data-section="1"[\s\S]*?data-hint="The draft&#x27;s folder[^"]*">Lands in<span[^>]*data-select="compact"><select aria-label="Lands in"/);
  assert.match(html, /type="range"[^>]*class="[^"]*rounded-full[^"]*outline-none[^"]*focus-visible:ring-2/);
  assert.match(html, /refused|Cannot write now: no key in .env/);
  assert.match(html, /type="range"[^>]*step="0.05"/);
  assert.match(html, /aria-label="Max tokens: value"/);
  assert.match(html, /<details class="[^"]*"><summary[^>]*>Show the prompt<\/summary>/); // folded: no open attribute
  assert.match(html, /as it will be sent, no model called/);
  assert.match(html, /data-primary="true"[^>]*>Generate a draft</);
  const blocked = render(generator({ settings: { size: 0 }, blocked: "Pick at least one layer" }), (c) =>
    c.setQueryData([...SETS_KEY, "generator"], VIEW),
  );
  assert.match(blocked, /data-blocked="true">Pick at least one layer</);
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

test("a short form takes the md window; the manager, a set and the generator the lg one", () => {
  assert.equal(viewSize({ kind: "conversation" }), "md");
  assert.equal(viewSize({ kind: "import" }), "md");
  for (const view of [{ kind: "manage" }, { kind: "edit", setId: "x" }, { kind: "draft", draftId: "x" }, { kind: "generate" }] as const) {
    assert.equal(viewSize(view), "lg");
  }
});
