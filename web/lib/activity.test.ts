import assert from "node:assert/strict";
import { test } from "node:test";
import { CHAT_NOTICE_GRAPHS, NOTICE_GRAPHS, parseNotice, toldInChat } from "./activity.ts";

const notice = (graph: string, type = "run.finished") =>
  parseNotice(JSON.stringify({ id: 1, type, graph, run_id: 4442, ref: "RUN-4442", at: "2026-12-12T09:00:00Z" }));

test("the chat tells a prioritize run's end, never an ingest's nor a batch analysis's (the console's)", () => {
  assert.deepEqual(CHAT_NOTICE_GRAPHS, ["prioritize"]);
  for (const type of ["run.finished", "run.failed", "run.interrupted"]) {
    const told = Object.fromEntries(NOTICE_GRAPHS.map((graph) => [graph, toldInChat(notice(graph, type)!)]));
    assert.deepEqual(told, { ingest: false, analyze: false, prioritize: true }, type);
  }
});

test("a notice is still read whole for every graph the stream sends; another graph is none", () => {
  assert.deepEqual(notice("ingest"), {
    id: 1,
    graph: "ingest",
    outcome: "finished",
    runId: 4442,
    ref: "RUN-4442",
    at: "2026-12-12T09:00:00Z",
  });
  assert.equal(notice("guided_analysis"), null);
});
