// Where a question's turn sits in René's thread as drawn (thread-lines.ts): lines, not entries.
import assert from "node:assert/strict";
import { test } from "node:test";
import { lineOfTurn, type ThreadLine } from "./thread-lines";

test("a turn is found by its first line, a turn's tool calls counting as one line", () => {
  const lines = [
    { kind: "entry", entry: { kind: "user", turn: 1 } },
    { kind: "tools" },
    { kind: "entry", entry: { kind: "answer", turn: 1 } },
    { kind: "entry", entry: { kind: "user", turn: 2 } },
    { kind: "entry", entry: { kind: "answer", turn: 2 } },
  ] as ThreadLine[];
  assert.equal(lineOfTurn(lines, 2), 3); // not 4: the two tool calls of turn 1 are one line
  assert.equal(lineOfTurn(lines, 3), null);
});
