// Where a chat scrolls to show a turn (lib/turn-scroll.ts): the turn's top just under the measured header, within reach.
import assert from "node:assert/strict";
import { test } from "node:test";
import { coveredTop, settled, turnScrollTop, type TurnGeometry } from "./turn-scroll.ts";

const AT: TurnGeometry = { scrollTop: 100, scrollHeight: 2000, clientHeight: 400, containerTop: 200, turnTop: 500, headerBottom: null, gap: 16 };

test("a header above the container covers nothing; one over its top covers what overlaps", () => {
  assert.equal(coveredTop(200, null), 0);
  assert.equal(coveredTop(200, 180), 0);
  assert.equal(coveredTop(200, 244), 44);
});

test("the turn's top lands the gap below the container's top, or below the header that covers it", () => {
  // 300 px below the container's top, already 100 px scrolled: 100 + 300 - 16.
  assert.equal(turnScrollTop(AT), 384);
  // A sticky header covering 44 px: the turn goes 44 px lower on screen.
  assert.equal(turnScrollTop({ ...AT, headerBottom: 244 }), 340);
  // A header sitting above the container changes nothing.
  assert.equal(turnScrollTop({ ...AT, headerBottom: 199 }), 384);
});

test("within what the container can scroll: never above its top, never past its end", () => {
  assert.equal(turnScrollTop({ ...AT, scrollTop: 0, turnTop: 205 }), 0);
  // The last turn of a short thread: the end, not past it (2000 - 400).
  assert.equal(turnScrollTop({ ...AT, turnTop: 2100 }), 1600);
  assert.equal(turnScrollTop({ ...AT, scrollHeight: 300 }), 0);
});

test("a scroll within a pixel of its aim is settled", () => {
  assert.equal(settled(384.4, 384), true);
  assert.equal(settled(386, 384), false);
});
