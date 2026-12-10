/** How the Session page lays out its turns: threads or turns alone, polling while live, a question's latest turn. */
import assert from "node:assert/strict";
import { test } from "node:test";
import type { Turn } from "../api";
import { answer, detail, score, T0 } from "../fixtures";
import { exchanges, isLive, latestTurnOf } from "./chat-model";

const at = (minutes: number) => new Date(Date.parse(T0) + minutes * 60_000).toISOString();

function turn(id: number, qid: string, thread: string | null, turnNumber: number, minutes: number): Turn {
  return { ...answer(id, qid, "…", { thread_id: thread, turn: turnNumber, asked_at: at(minutes) }), score: score(id, qid, "pass") };
}

const A = "chat-a";
const B = "chat-b";
const TURNS = [turn(3, "q03", B, 1, 2), turn(2, "q02", A, 2, 1), turn(1, "q01", A, 1, 0), turn(4, "q04", null, 1, 3)];

test("in conversation, turns group by thread in the order the threads opened; a turn with no thread stands alone", () => {
  const shown = exchanges(TURNS, "conversation");
  assert.deepEqual(
    shown.map((e) => [e.kind, e.key, e.turns.map((t) => t.id)]),
    [
      ["thread", A, [1, 2]],
      ["thread", B, [3]],
      ["thread", "turn-4", [4]],
    ],
  );
  assert.deepEqual(
    shown.map((e) => (e.kind === "thread" ? e.number : 0)),
    [1, 2, 3],
  );
});

test("asked alone, each turn is its own exchange, in the order it was asked", () => {
  assert.deepEqual(
    exchanges(TURNS, "alone").map((e) => [e.kind, e.turns[0].id]),
    [
      ["alone", 1],
      ["alone", 2],
      ["alone", 3],
      ["alone", 4],
    ],
  );
});

test("the page polls while a turn is queued or running, and not once the session is done", () => {
  assert.equal(isLive(undefined), false);
  assert.equal(isLive(detail()), false);
  assert.equal(isLive(detail({ state: "running" })), true);
  assert.equal(isLive(detail({ progress: { queued: 2, running: 0 } })), true);
});

test("a question opens its latest turn, none when never asked", () => {
  const again = [...TURNS, turn(9, "q01", "chat-c", 1, 9)];
  assert.equal(latestTurnOf(again, "q01")?.id, 9);
  assert.equal(latestTurnOf(again, "q99"), null);
});
