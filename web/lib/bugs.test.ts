// A bug's sheet in the Stories pane (lib/bugs.ts): what « Revoir avec René » leaves in the composer.
import assert from "node:assert/strict";
import { test } from "node:test";
import { sheetReviewDraft } from "./bugs.ts";

test("a sheet is reviewed on its bug's key, never through the story command", () => {
  const draft = sheetReviewDraft("REQ-278");
  assert.equal(draft, "REQ-278 ");
  assert.ok(!draft.startsWith("/"));
});
