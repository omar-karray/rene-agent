/** The Sets page's view, rendered on fake sets: the rows, their marks and actions, the read-only and the target's pieces. */
import assert from "node:assert/strict";
import { test } from "node:test";
import { renderToStaticMarkup } from "react-dom/server";
import { TooltipProvider } from "@/components/ui/tooltip";
import { ImportNotice, ThreadNotice } from "./notices";
import { SETS } from "./fixtures";
import { SetsView, type SetActions } from "./sets-view";
import { session } from "../fixtures";

const noop = () => {};
const ACTIONS: SetActions = {
  onRename: noop,
  onDuplicate: noop,
  onEdit: noop,
  onImport: noop,
  onFromThread: noop,
  onOlder: noop,
  onExpand: noop,
};

const view = (more: Partial<Parameters<typeof SetsView>[0]> = {}) =>
  renderToStaticMarkup(
    <TooltipProvider>
      <SetsView sets={SETS} older={false} expanded={null} canAct busy={null} error={null} actions={ACTIONS} {...more} />
    </TooltipProvider>,
  );

test("each set is a row: its title, id, count, marks and date; the superseded version hidden", () => {
  const html = view();
  assert.match(html, /value="Themes and requests"/);
  assert.match(html, /qs-20261207-090000-ABCD/);
  assert.match(html, />golden:ranking v2</);
  assert.doesNotMatch(html, /qs-20261208-100000-OLDV/);
  assert.match(html, /> Show 1 older version</);
  assert.match(html, />conversation</);
  assert.match(html, />2 writes</);
  assert.match(html, /generated · mistral-medium-2604/);
});

test("a new session starts from a row: the Sessions page's dialog, the set picked", () => {
  assert.match(view(), /href="\/console\/bench\?new=qs-20261207-090000-ABCD"/);
});

test("the lead's sets and a conversation's set take no question edits; a copy does", () => {
  const html = view();
  // Edit is offered on the plain set and the copy: two of the four rows shown.
  assert.equal(html.match(/> Edit</g)?.length, 2);
  assert.match(html, /readOnly=""[^>]*value="Golden · ranking"|value="Golden · ranking"[^>]*readOnly=""/);
});

test("a reviewer sees the actions greyed, with why", () => {
  const html = view({ canAct: false });
  assert.match(html, /title="Read-only account: console actions are for admins"/);
  assert.match(html, /disabled=""[^>]*>.*Import set/);
});

test("an unfolded row shows the target's details; its pieces and the error are drawn", () => {
  const html = view({
    expanded: SETS[0].set,
    details: (id) => <p>details of {id}</p>,
    makers: <p>the generator</p>,
    error: "refused",
  });
  assert.match(html, /details of qs-20261207-090000-ABCD/);
  assert.match(html, /the generator/);
  assert.match(html, /role="alert"[^>]*>refused</);
});

test("no set yet: said plainly", () => {
  assert.match(view({ sets: [] }), /No question set yet/);
});

test("the notices say what an import and a conversation made, with the recorded session one click away", () => {
  const imported = renderToStaticMarkup(
    <ImportNotice imported={{ set: SETS[0], imported_from: { set: "qs-old" }, notes: ["2 layers renamed"] }} />,
  );
  assert.match(imported, /Imported as qs-20261207-090000-ABCD, from qs-old: 12 questions/);
  assert.match(imported, /2 layers renamed/);
  const made = renderToStaticMarkup(
    <ThreadNotice made={{ set: SETS[3], source: { thread_id: SETS[3].thread ?? "" }, notes: [], session: session({ id: 9, name: "gemma-rec" }) }} />,
  );
  assert.match(made, /href="\/console\/bench\/9"/);
  assert.match(made, /Open its recorded session gemma-rec/);
});
