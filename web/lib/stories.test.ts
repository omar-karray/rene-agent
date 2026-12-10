// The Stories screen's pure helpers (lib/stories.ts): tabs, states, batch groups and progress, edited fields.
import assert from "node:assert/strict";
import { test } from "node:test";
import type { StoryListItem, UserStory } from "./product.ts";
import { batchGroups, batchProgress, batchRunning, editedFields, inTab, landingTab, storyState } from "./stories.ts";

function row(id: number, extra: Partial<StoryListItem> = {}): StoryListItem {
  return { story_id: id, status: "draft", waiting: false, push_error: null, batch_run_id: null, ...extra } as StoryListItem;
}

const story: UserStory = {
  title: "Exporter les factures",
  as_a: "comptable",
  i_want: "exporter",
  so_that: "clôturer",
  acceptance_criteria: [{ given: "a", when: "b", then: "c" }],
  out_of_scope: [],
  dependencies: [],
  open_questions: [],
} as unknown as UserStory;

test("storyState: waiting first, then an approved story whose push failed, else its status", () => {
  assert.equal(storyState({ status: "draft", waiting: true }), "waiting");
  assert.equal(storyState({ status: "approved", push_error: "502" }), "push_failed");
  assert.equal(storyState({ status: "approved", push_error: null }), "approved");
  assert.equal(storyState({ status: "pushed" }), "pushed");
  assert.equal(storyState({ status: "rejected" }), "rejected");
});

test("storyState: a deleted story reads deleted, whatever its status (rev 2, ADR-114)", () => {
  const at = "2026-12-11T09:00:00+01:00";
  assert.equal(storyState({ status: "draft", waiting: true, deleted_at: at }), "deleted");
  assert.equal(storyState({ status: "rejected", deleted_at: at }), "deleted");
  assert.equal(storyState({ status: "draft", deleted_at: null }), "draft");
});

test("inTab: each tab its question, in the API's order", () => {
  const rows = [
    row(1, { waiting: true }),
    row(2, { status: "approved", push_error: "timeout" }),
    row(3, { status: "pushed" }),
    row(4, { status: "approved" }),
    row(5, { status: "rejected" }),
  ];
  const ids = (tab: Parameters<typeof inTab>[1]) => inTab(rows, tab).map((r) => r.story_id);
  assert.deepEqual(ids("waiting"), [1]);
  assert.deepEqual(ids("resend"), [2]);
  assert.deepEqual(ids("sent"), [3, 4]);
  assert.deepEqual(ids("rejected"), [5]);
  assert.deepEqual(ids("all"), [1, 2, 3, 4, 5]);
});

test("landingTab: what waits, else what must be sent again, else all", () => {
  assert.equal(landingTab([row(1, { waiting: true }), row(2, { status: "approved", push_error: "x" })]), "waiting");
  assert.equal(landingTab([row(2, { status: "approved", push_error: "x" })]), "resend");
  assert.equal(landingTab([row(3, { status: "pushed" })]), "all");
  assert.equal(landingTab([]), "all");
});

test("batchGroups cuts consecutive rows of one batch, a story drafted alone in its own group", () => {
  const groups = batchGroups([
    row(1, { batch_run_id: 812 }),
    row(2, { batch_run_id: 812 }),
    row(3),
    row(4, { batch_run_id: 812 }),
  ]);
  assert.deepEqual(
    groups.map((g) => [g.batch, g.rows.map((r) => r.story_id)]),
    [
      [812, [1, 2]],
      [null, [3]],
      [812, [4]],
    ],
  );
});

test("batchProgress counts drafted and failed, never past the N asked; skips do not count", () => {
  assert.deepEqual(batchProgress({ drafted: 2, failed: 1, requested: 5 }), { done: 3, total: 5 });
  assert.deepEqual(batchProgress({ drafted: 5, failed: 1, requested: 5 }), { done: 5, total: 5 });
  assert.equal(batchRunning({ status: "running" }), true);
  assert.equal(batchRunning({ status: "done" }), false);
  assert.equal(batchRunning(null), false);
});

test("editedFields marks the fields that differ from the draft, lists compared whole", () => {
  assert.deepEqual([...editedFields(story, { ...story })], []);
  const edits = { ...story, title: "Exporter les factures en CSV", acceptance_criteria: [{ given: "a", when: "b", then: "d" }] };
  assert.deepEqual([...editedFields(story, edits)].sort(), ["acceptance_criteria", "title"]);
});
