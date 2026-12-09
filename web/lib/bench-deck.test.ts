// What a deck shows when the conversation switch and the session disagree (lib/bench-deck.ts): the mode a session
// opens in, and an answer outside the current conversation. `node --test` strips the types; no network, no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import { openingMode, outside, outsideCaption, type DeckAnswer } from "./bench-deck.ts";

const ALONE: DeckAnswer = { thread_id: "chat-1", mode: "alone" };
const TURN: DeckAnswer = { thread_id: "chat-9", mode: "conversation" };
const REFUSED: DeckAnswer = { thread_id: null, mode: "conversation" }; // refused before it reached a thread

test("a session asked alone opens in alone, whatever the stored switch", () => {
  assert.equal(openingMode("conversation", [ALONE, ALONE, REFUSED]), "alone");
  assert.equal(openingMode("alone", [ALONE]), "alone");
});

test("any other session keeps the stored switch", () => {
  assert.equal(openingMode("conversation", [ALONE, TURN]), "conversation");
  assert.equal(openingMode("conversation", []), "conversation"); // a new session: nothing to read yet
  assert.equal(openingMode("alone", [TURN]), "alone");
});

test("an answer outside the current conversation is shown, said where it was asked", () => {
  assert.equal(outside(ALONE, "chat-9"), true);
  assert.equal(outside(ALONE, null), true); // no conversation yet: the alone answer still shows
  assert.equal(outside(TURN, "chat-9"), false);
  assert.equal(outside(REFUSED, "chat-9"), false);
  assert.equal(outside(null, "chat-9"), false);
  assert.equal(outsideCaption("q03", ALONE), "q03 · asked alone");
  assert.equal(outsideCaption("q03", { thread_id: "chat-2", mode: "conversation" }), "q03 · an earlier conversation");
});
