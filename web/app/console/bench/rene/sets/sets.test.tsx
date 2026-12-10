/** René's set pieces on fake data: the aim's arithmetic, the generator's form and progress, a set's story, a resolve. */
import assert from "node:assert/strict";
import { test } from "node:test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { TooltipProvider } from "@/components/ui/tooltip";
import { countOf, dealCounts, jobSummary, needsFollowUps, servedLayers, toggled, withinServed } from "./aim";
import { blockedReason, GeneratorForm } from "./generator-form";
import { JOB, OPTIONS, RESOLVED, reneSet } from "./fixtures";
import { ResolvedReport } from "./lead-sources";
import { SetDetailsView } from "./set-details";

const render = (node: ReactNode) =>
  renderToStaticMarkup(
    <QueryClientProvider client={new QueryClient()}>
      <TooltipProvider>{node}</TooltipProvider>
    </QueryClientProvider>,
  );

test("the counts are dealt in the eval's mix by largest remainder, and sum to what was asked", () => {
  const counts = dealCounts(OPTIONS.layers, 10);
  assert.equal(countOf(counts), 10);
  assert.equal(counts.objects, 3);
  assert.equal(countOf(dealCounts(OPTIONS.layers, 0)), 0);
});

test("picked categories hold the layers they do not serve at 0; conversation needs follow-ups", () => {
  const served = servedLayers(OPTIONS.categories, ["conversation"]);
  assert.deepEqual([...(served ?? [])], ["objects", "backlog"]);
  assert.equal(servedLayers(OPTIONS.categories, null), null);
  const held = withinServed(dealCounts(OPTIONS.layers, 10), served);
  assert.equal(held.figures, 0);
  assert.ok(held.objects > 0);
  assert.equal(needsFollowUps(OPTIONS.categories, ["conversation"]), true);
  assert.equal(needsFollowUps(OPTIONS.categories, ["objects"]), false);
});

test("a toggle keeps the list's order, and none left is « all »", () => {
  const order = ["a", "b", "c"] as const;
  assert.deepEqual(toggled(["c"], "a", order), ["a", "c"]);
  assert.equal(toggled(["a"], "a", order), null);
});

test("the job reads as a run: its steps, the questions written as the bar, a failure on the running step", () => {
  const live = jobSummary(JOB);
  assert.deepEqual(live.progress, { done: 4, total: 10 });
  assert.equal(live.end, null);
  const failed = jobSummary({ ...JOB, running: false, error: "the model refused" });
  assert.equal(failed.steps.find((s) => s.id === "write_questions")?.state, "failed");
  assert.deepEqual(failed.end, { type: "error", at: 0, detail: "the model refused" });
});

test("the form says why it cannot send", () => {
  const base = { canAct: true, size: 10, followUps: 0, conversation: false, instruction: 0, running: false };
  assert.equal(blockedReason(OPTIONS, base), null);
  assert.match(blockedReason(OPTIONS, { ...base, canAct: false }) ?? "", /Read-only/);
  assert.match(blockedReason(OPTIONS, { ...base, size: 0 }) ?? "", /at least one layer/);
  assert.match(blockedReason(OPTIONS, { ...base, conversation: true }) ?? "", /follow-ups/);
  assert.match(blockedReason(OPTIONS, { ...base, size: 41 }) ?? "", /At most 40/);
  assert.match(blockedReason(OPTIONS, { ...base, running: true }) ?? "", /being written/);
});

test("the generator's form: the categories, the layers, the tools, the submit and the live job", () => {
  const html = render(<GeneratorForm options={OPTIONS} job={JOB} starting={false} canAct error={null} onStart={() => {}} />);
  assert.match(html, />Categories/);
  assert.match(html, /disabled=""[^>]*title="asks about actions Unavailable: draft_story is not ticked\."/);
  assert.match(html, /aria-label="Objects"/);
  assert.match(html, />draft_story</);
  assert.match(html, /Write 10 questions/);
  assert.match(html, /qs-20261210-101500-WXYZ/);
  assert.match(html, /A set is being written\./);
});

test("how a set was made: its writer and cost, the state it read, its aim, what was dropped", () => {
  const html = render(<SetDetailsView qs={reneSet()} />);
  assert.match(html, /11 calls · 12,000 in · 3,400 out · 41\.2 s · seed 42/);
  assert.match(html, /analysis run 12 · prioritize run 8 · 240 feedback, 25 ranked requests/);
  assert.match(html, /categories objects/);
  assert.match(html, /des questions courtes/);
  assert.match(html, /Wiki: 1 of 2 asked/);
  assert.match(html, /dropped by the checks \(twice\), theme-size:/);
  assert.match(html, /make eval-assistant SET=qs-20261207-090000-ABCD/);
});

test("a conversation's set says its thread and what its sessions do", () => {
  const html = render(<SetDetailsView qs={reneSet({ from_thread: { thread_id: "chat-abc", title: "Revue" } })} />);
  assert.match(html, /Taken from the conversation chat-abc « Revue »/);
  assert.doesNotMatch(html, /seed 42/);
});

test("a resolve's report: each source's version, unchanged said, what could not be resolved", () => {
  const html = render(<ResolvedReport resolved={RESOLVED} />);
  assert.match(html, />golden:ranking v3</);
  assert.match(html, />questions unchanged \(v2\)</);
  assert.match(html, /1 not resolved:/);
  assert.match(html, /REQ-99 n&#x27;existe plus/);
});
