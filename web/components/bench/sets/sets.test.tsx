/**
 * The question sets' card on fake data (the bench's generic part): the set in use with its title and chips, « Set ▾ »
 * and « New set ▾ », the fold holding the target's form and details, the empty card, and the lines that say what the
 * last import or conversation made. No network: the queries are seeded or left pending.
 */
import assert from "node:assert/strict";
import { test } from "node:test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { TooltipProvider } from "@/components/ui/tooltip";
import { PLAIN, TargetProvider } from "../target";
import type { Session } from "../api";
import { ONE_SET, SETS, summary } from "./fixtures";
import { GeneratorCard } from "./generator-card";
import { SetsStatus } from "./sets-status";

const noop = () => {};

function render(node: ReactNode): string {
  const client = new QueryClient();
  client.setQueryData(["me"], { canAct: true });
  client.setQueryData(["bench", "activity"], [{ session_id: 4, set_id: SETS[0].set, queued: 2, running: 1 }]);
  return renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <TargetProvider renderer={{ ...PLAIN, name: "René" }}>
        <TooltipProvider>{node}</TooltipProvider>
      </TargetProvider>
    </QueryClientProvider>,
  );
}

const card = (more: Partial<Parameters<typeof GeneratorCard>[0]> = {}) => (
  <GeneratorCard
    sets={SETS}
    setId={ONE_SET.set}
    current={ONE_SET}
    onPick={noop}
    open={false}
    onToggle={noop}
    onImported={noop}
    onThreadSet={noop}
    onDuplicated={noop}
    details={<p>how it was made</p>}
    {...more}
  >
    <p>the generator&apos;s form</p>
  </GeneratorCard>
);

test("the card holds the picker, the editable title, « Set ▾ » and « New set ▾ », folded", () => {
  const html = render(card());
  assert.match(html, /aria-label="Question sets"/);
  assert.match(html, /aria-label="Question set"/);
  assert.match(html, /aria-label="Question set title"/);
  assert.match(html, /placeholder="No title: its id names it"/);
  assert.match(html, />Set<svg|>Set</);
  assert.match(html, /New set/);
  assert.match(html, /aria-expanded="false"/);
  assert.match(html, /id="question-generator" hidden=""/);
  // Folded, the form and the details are still in the page, hidden.
  assert.match(html, /the generator&#x27;s form/);
  assert.match(html, /how it was made/);
});

test("a golden set's title is read-only with a lock; a generated one has the spark", () => {
  const gold = { ...ONE_SET, set: SETS[1].set, title: "Golden · ranking" };
  const locked = render(card({ setId: gold.set, current: gold }));
  assert.match(locked, /aria-label="the lead&#x27;s set: read-only"/);
  assert.match(locked, /readOnly=""|readonly=""/);
  const generated = render(card({ setId: SETS[0].set, current: { ...ONE_SET, set: SETS[0].set, title: "Themes", title_edited: false } }));
  assert.match(generated, /aria-label="written by the generator"/);
});

test("an imported set and a conversation's set carry their chips", () => {
  const imported = summary({ set: "qs-imported", imported: true, imported_from: "qs-old" });
  const html = render(card({ sets: [...SETS, imported], setId: imported.set, current: { ...ONE_SET, set: imported.set } }));
  assert.match(html, /title="Imported from qs-old: its expected facts are the file&#x27;s, as written"[^>]*>imported</);
  const talk = SETS[3];
  const thread = render(card({ setId: talk.set, current: { ...ONE_SET, set: talk.set, from_thread: { thread_id: talk.thread as string } } }));
  assert.match(thread, />conversation</);
  assert.match(thread, /its recorded session holds the answers given there/);
});

test("unfolded, the form and the details show; with no set, the card says so", () => {
  const open = render(card({ open: true }));
  assert.match(open, /aria-expanded="true"/);
  assert.doesNotMatch(open, /id="question-generator" hidden=""/);
  const empty = render(card({ sets: [], setId: null, current: null }));
  assert.match(empty, /No question set yet: generate or import one\./);
  assert.doesNotMatch(empty, /aria-label="Question set title"/);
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
