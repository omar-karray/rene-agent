// The developer's activity window (lib/activity-panel.ts): where it sits, its prefs, the merge, the filter, the count.
import assert from "node:assert/strict";
import { test } from "node:test";
import type { ActivityEvent, RunNotice } from "./activity.ts";
import {
  addLive,
  countLabel,
  DEFAULT_PANEL_PREFS,
  filterItems,
  foldForSheet,
  mergeFeed,
  newestId,
  openedFromStrip,
  PANEL_DEFAULT_SIZE,
  panelLayout,
  parsePanelPrefs,
  stripPos,
  unseenCount,
  type LiveEvent,
  type PanelItem,
  type PanelPrefs,
} from "./activity-panel.ts";
import { MARGIN, SHEET_WIDTH } from "./float-window.ts";
import type { Heard } from "./heard.ts";

const VIEW = { width: 1440, height: 900 };
const ME = "omar";

const event = (id: number, patch: Partial<ActivityEvent> = {}): ActivityEvent => ({
  id,
  at: `2026-12-12T10:00:${String(id % 60).padStart(2, "0")}Z`,
  type: "change.applied",
  actor: "po",
  username: ME,
  run_id: null,
  thread_id: null,
  refs: [`REQ-${id}`],
  data: {},
  ...patch,
});
const notice = (id: number, patch: Partial<RunNotice> = {}): LiveEvent => ({
  kind: "notice",
  notice: { id, graph: "analyze", outcome: "finished", runId: 900 + id, ref: `RUN-${900 + id}`, at: "2026-12-12T10:01:00Z", ...patch },
});
const heard = (id: number, patch: Partial<Heard> = {}): LiveEvent => ({
  kind: "heard",
  heard: {
    id,
    type: "change.applied",
    refs: ["REQ-34"],
    operation: "rename",
    status: null,
    proposed: false,
    planeRef: null,
    kind: "story",
    priority: null,
    detail: null,
    at: "2026-12-12T10:02:00Z",
    ...patch,
  },
});
const ids = (items: readonly PanelItem[]) => items.map((i) => i.event.id);

// ── Prefs ──

test("the panel is off by default, and anything malformed reads back as the default", () => {
  assert.equal(DEFAULT_PANEL_PREFS.enabled, false);
  for (const raw of [null, "", "garbage", "42", "null"]) assert.deepEqual(parsePanelPrefs(raw), DEFAULT_PANEL_PREFS);
  const stored: PanelPrefs = {
    enabled: true,
    mode: "strip",
    size: { width: 500, height: 400 },
    pos: { x: 10, y: 20 },
    expanded: true,
    largePos: { x: 1, y: 2 },
    strip: { x: 900, y: 850 },
    seenId: 41,
  };
  assert.deepEqual(parsePanelPrefs(JSON.stringify(stored)), stored);
  assert.deepEqual(parsePanelPrefs(JSON.stringify({ enabled: "yes", seenId: 1.5, size: { width: "x" } })), DEFAULT_PANEL_PREFS);
});

// ── Where it sits ──

test("the window opens bottom right by default, René's corner being the left", () => {
  const where = panelLayout({ ...DEFAULT_PANEL_PREFS, enabled: true }, VIEW, false);
  assert.deepEqual(where, {
    kind: "window",
    x: VIEW.width - PANEL_DEFAULT_SIZE.width - MARGIN,
    y: VIEW.height - PANEL_DEFAULT_SIZE.height - MARGIN,
    ...PANEL_DEFAULT_SIZE,
  });
  const strip = stripPos(null, { width: 120, height: 36 }, VIEW, false);
  assert.deepEqual(strip, { x: VIEW.width - 120 - MARGIN, y: VIEW.height - 36 - MARGIN });
});

test("enlarged, the window is 720 wide and 85 % high, at its own place", () => {
  const where = panelLayout({ ...DEFAULT_PANEL_PREFS, expanded: true }, VIEW, false);
  assert.equal(where.kind, "window");
  if (where.kind !== "window") return;
  assert.deepEqual([where.width, where.height], [720, 765]);
  assert.equal(where.x + where.width, VIEW.width - MARGIN);
});

test("the feedback panel opening folds the window to its strip, and the fold is kept", () => {
  const open: PanelPrefs = { ...DEFAULT_PANEL_PREFS, enabled: true, mode: "open" };
  assert.deepEqual(panelLayout(open, VIEW, true), { kind: "strip" });
  assert.equal(foldForSheet(open, true).mode, "strip");
  assert.equal(foldForSheet(open, false), open); // nothing changes while the panel is closed
  const strip = { ...open, mode: "strip" as const };
  assert.equal(foldForSheet(strip, true), strip);
});

test("the strip keeps left of the open feedback panel; the window opened beside it stays out of it", () => {
  const size = { width: 120, height: 36 };
  const strip = stripPos(null, size, VIEW, true);
  assert.ok(strip.x + size.width <= VIEW.width - SHEET_WIDTH);
  const opened = openedFromStrip(DEFAULT_PANEL_PREFS, { ...strip, ...size }, VIEW);
  assert.equal(opened.mode, "open");
  assert.ok(opened.pos !== null && opened.largePos !== null);
  // the window grows from the strip in its corner: their bottom-right corners nearly meet (René's `openFrom`)
  const corner = stripPos(null, size, VIEW, false);
  const fromCorner = openedFromStrip(DEFAULT_PANEL_PREFS, { ...corner, ...size }, VIEW).pos!;
  assert.ok(Math.abs(fromCorner.x + PANEL_DEFAULT_SIZE.width - (corner.x + size.width)) <= 4);
  assert.ok(Math.abs(fromCorner.y + PANEL_DEFAULT_SIZE.height - (corner.y + size.height)) <= 8);
});

// ── The feed ──

test("live events merge with the feed without duplicates; the feed's line wins once it has it", () => {
  const persisted = [event(12), event(11), event(10)];
  let live: LiveEvent[] = [];
  for (const l of [heard(12), notice(13), heard(14), notice(13), heard(14)]) live = addLive(live, l);
  assert.deepEqual(live.map((l) => l.kind), ["heard", "notice", "heard"]); // the repeats (a reconnect) are kept once
  const items = mergeFeed(persisted, live, ME);
  assert.deepEqual(ids(items), [14, 13, 12, 11, 10]);
  assert.deepEqual(items.map((i) => i.live), [true, true, false, false, false]);
  assert.equal(items[2].event, persisted[0]); // the feed's own line
  assert.equal(items[2].heard?.id, 12); // with René's heard line kept beside it
  assert.equal(items[1].event.type, "run.finished");
  assert.deepEqual(items[1].event.refs, ["RUN-913"]);
  assert.equal(items[0].event.username, ME);
});

test("a run that made a bug S1 is one line: its notice, with its alarm heard", () => {
  let live: LiveEvent[] = [];
  live = addLive(live, notice(20));
  live = addLive(live, heard(20, { type: "run.finished", refs: ["REQ-34", "FB-29"], alarms: [{ request: "REQ-34", feedback: "FB-29" }] }));
  const items = mergeFeed([], live, ME);
  assert.equal(items.length, 1);
  assert.equal(items[0].event.type, "run.finished");
  assert.equal(items[0].event.actor, "pipeline");
  assert.deepEqual(items[0].heard?.alarms, [{ request: "REQ-34", feedback: "FB-29" }]);
});

test("live events are capped, newest kept", () => {
  let live: LiveEvent[] = [];
  for (let id = 1; id <= 60; id += 1) live = addLive(live, notice(id));
  assert.equal(live.length, 50);
  assert.equal(live[0].kind === "notice" && live[0].notice.id, 60);
});

test("the filter: all, René's, mine (by hand), runs", () => {
  const items = mergeFeed(
    [
      event(6, { actor: "rene" }),
      event(5, { actor: "po", username: "reviewer-1" }),
      event(4, { type: "run.started", actor: "po" }),
      event(3, { type: "feedback.ingested", actor: "pipeline", username: "local" }),
      event(2, { actor: "system", type: "settings.changed" }),
    ],
    [heard(7, { proposed: true }), heard(8)],
    ME,
  );
  assert.deepEqual(ids(filterItems(items, "all", ME)), [8, 7, 6, 5, 4, 3, 2]);
  assert.deepEqual(ids(filterItems(items, "rene", ME)), [7, 6]);
  assert.deepEqual(ids(filterItems(items, "me", ME)), [8, 4]); // a run launched by hand is theirs too
  assert.deepEqual(ids(filterItems(items, "runs", ME)), [4, 3]);
});

test("the unseen count: the events after the last one seen open, none before a first look", () => {
  const items = mergeFeed([event(10), event(9), event(8)], [notice(11), heard(12)], ME);
  assert.equal(newestId(items), 12);
  assert.equal(newestId([]), null);
  assert.equal(unseenCount(items, null), 0);
  assert.equal(unseenCount(items, 12), 0);
  assert.equal(unseenCount(items, 10), 2);
  assert.equal(unseenCount(items, 7), 5);
  assert.equal(countLabel(5), "5");
  assert.equal(countLabel(140), "99+");
});
