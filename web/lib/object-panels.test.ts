// The request and theme panels' pure rules (lib/object-panels.ts): evidence cards joined with their needs, the flagged
// feedback, the backlog line, a story's tag tone, the theme meta line's badges. `node --test` strips the types.
import assert from "node:assert/strict";
import { test } from "node:test";
import { STORY_TONE, backlogLine, evidenceCards, flaggedFeedback, themeMetaBadges } from "./object-panels.ts";
import type { EvidenceItem, RequestNeed, StoryLink } from "./product";

const item = (feedback_id: number, extra: Partial<EvidenceItem> = {}): EvidenceItem => ({
  feedback_id,
  quote: `citation ${feedback_id}`,
  channel: "email",
  received_at: "2026-11-19T10:00:00Z",
  kind: "feature_request",
  account: null,
  internal_author: false,
  suspicious_instruction: false,
  ...extra,
});
const need = (id: number, feedback_id: number, position: number, flagged = false): RequestNeed => ({
  id,
  feedback_id,
  position,
  statement: `besoin ${id}`,
  flagged,
});
const story = (story_id: number, plane: StoryLink["plane"]): StoryLink => ({ story_id, title: "t", status: "pushed", plane });

test("one card per evidence row, in the page's order, with that feedback's needs by reading position", () => {
  const cards = evidenceCards([item(465), item(413)], [need(1, 413, 1), need(2, 465, 2), need(3, 465, 1)]);
  assert.deepEqual(
    cards.map((c) => [c.item.feedback_id, c.needs.map((n) => n.id)]),
    [
      [465, [3, 2]],
      [413, [1]],
    ],
  );
});

test("a row with no need keeps its quote alone; a need of a feedback on another page is not shown here", () => {
  const cards = evidenceCards([item(10)], [need(1, 99, 1)]);
  assert.deepEqual(cards, [{ item: item(10), needs: [] }]);
});

test("flagged feedback: once each, in the needs' order", () => {
  assert.deepEqual(flaggedFeedback([need(1, 885, 1, true), need(2, 885, 2, true), need(3, 12, 1), need(4, 818, 1, true)]), [885, 818]);
  assert.deepEqual(flaggedFeedback([need(1, 3, 1)]), []);
});

test("the backlog line: the backlog check's match first, else the latest pushed story's item, else nothing", () => {
  const match = { id: "a", ref: "CAD-12", url: null };
  const pushed = { id: "b", ref: "CAD-297", url: "https://plane/x" };
  assert.deepEqual(backlogLine({ backlog_match: match, stories: [story(14, pushed)] }), { via: "request", item: match });
  assert.deepEqual(backlogLine({ backlog_match: null, stories: [story(19, null), story(14, pushed)] }), {
    via: "story",
    item: pushed,
    story: 14,
  });
  assert.deepEqual(backlogLine({ backlog_match: null, stories: [story(19, null)] }), { via: "none" });
});

test("a story's tag: waiting on the PO warns, sent is firm, a draft or a rejection quiet", () => {
  assert.equal(STORY_TONE.waiting, "attention");
  assert.equal(STORY_TONE.push_failed, "attention");
  assert.equal(STORY_TONE.pushed, "neutral");
  assert.equal(STORY_TONE.approved, "neutral");
  assert.equal(STORY_TONE.draft, "muted");
  assert.equal(STORY_TONE.set_aside, "muted");
});

test("the theme's meta line keeps its rise only: the rest is said again below", () => {
  assert.deepEqual(themeMetaBadges({ trend: { spike: true } }), ["rising"]);
  assert.deepEqual(themeMetaBadges({ trend: { spike: false } }), []);
});
