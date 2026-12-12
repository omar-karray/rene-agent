// The floating windows' shared geometry (lib/float-window.ts): René's window and the activity window.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  arrowStep,
  BOTTOM_BAND,
  clampSize,
  clearance,
  cornerPos,
  EDGE,
  launcherSafe,
  MARGIN,
  NO_LAUNCHER,
  openFrom,
  pillPos,
  resizeRect,
  SAFE_GAP,
  SHEET_WIDTH,
} from "./float-window.ts";

const VIEW = { width: 1440, height: 900 };

test("a corner sits MARGIN from both edges", () => {
  const size = { width: 200, height: 40 };
  assert.deepEqual(cornerPos(size, VIEW, "bottom-left"), { x: MARGIN, y: 900 - 40 - MARGIN });
  assert.deepEqual(cornerPos(size, VIEW, "bottom-right"), { x: 1440 - 200 - MARGIN, y: 900 - 40 - MARGIN });
});

test("a pill keeps left of the open sheet when there is room, on screen otherwise", () => {
  const size = { width: 200, height: 40 };
  assert.equal(pillPos(null, size, VIEW, true, "bottom-right").x, 1440 - SHEET_WIDTH - 200 - EDGE);
  assert.equal(pillPos(null, size, { width: 600, height: 900 }, true, "bottom-right").x, 600 - 200 - MARGIN); // no room
  assert.deepEqual(pillPos({ x: -50, y: 5000 }, size, VIEW, false, "bottom-left"), { x: EDGE, y: 900 - 40 - EDGE });
});

test("each window keeps its own minimum size", () => {
  const start = { x: 100, y: 100, width: 400, height: 500 };
  assert.deepEqual(resizeRect(start, { e: true, s: true }, -1000, -1000, VIEW, { width: 340, height: 280 }), {
    ...start,
    width: 340,
    height: 280,
  });
  assert.deepEqual(clampSize({ width: 10, height: 10 }, VIEW, { width: 360, height: 420 }), { width: 360, height: 420 });
});

test("a window opens from a pill in the bottom-left corner with their bottom-left corners (nearly) together", () => {
  const pill = { x: MARGIN, y: 900 - 40 - MARGIN, width: 200, height: 40 };
  const at = openFrom(pill, { width: 420, height: 620 }, VIEW);
  assert.ok(Math.abs(at.x - MARGIN) <= 2);
  assert.ok(Math.abs(at.y + 620 - (pill.y + 40)) <= 8);
});

test("arrow keys step 24 px, 96 with Shift; other keys none", () => {
  assert.deepEqual(arrowStep({ key: "ArrowLeft", shiftKey: false }), [-24, 0]);
  assert.deepEqual(arrowStep({ key: "ArrowDown", shiftKey: true }), [0, 96]);
  assert.equal(arrowStep({ key: "Enter", shiftKey: false }), null);
});

test("the pill in its corner: the bottom bars keep clear of its right edge and its height", () => {
  const pill = { ...cornerPos({ width: 200, height: 40 }, VIEW, "bottom-left"), width: 200, height: 40 };
  assert.deepEqual(launcherSafe(pill, VIEW), { start: MARGIN + 200 + SAFE_GAP, end: 0, block: 40 + MARGIN + SAFE_GAP });
});

test("a pill moved to the bottom right asks the bars to keep their right end clear", () => {
  const pill = { ...cornerPos({ width: 200, height: 40 }, VIEW, "bottom-right"), width: 200, height: 40 };
  assert.deepEqual(launcherSafe(pill, VIEW), { start: 0, end: 200 + MARGIN + SAFE_GAP, block: 40 + MARGIN + SAFE_GAP });
});

test("a pill moved up the screen, out of the bottom band, covers no bar", () => {
  const pill = { x: MARGIN, y: 900 - 40 - BOTTOM_BAND - 1, width: 200, height: 40 };
  assert.deepEqual(launcherSafe(pill, VIEW), NO_LAUNCHER);
});

test("a bar under the pill keeps clear of it on the pill's side; a bar it does not touch keeps its padding", () => {
  const pill = { x: 16, y: 744, width: 200, height: 40 };
  const bar = { x: 24, y: 726, width: 976, height: 54 };
  assert.deepEqual(clearance(bar, pill), { start: 16 + 200 + SAFE_GAP - 24, end: 0 });
  assert.deepEqual(clearance({ ...bar, x: 448, width: 576 }, pill), { start: 0, end: 0 }); // the sheet, right of the pill
  assert.deepEqual(clearance({ ...bar, y: 300 }, pill), { start: 0, end: 0 }); // higher up the page
  const right = { x: 808, y: 744, width: 200, height: 40 };
  assert.deepEqual(clearance(bar, right), { start: 0, end: 24 + 976 - 808 + SAFE_GAP });
});
