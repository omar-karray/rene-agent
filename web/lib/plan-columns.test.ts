// Which columns the plan's table shows at which width (lib/plan-columns.ts): the table never scrolls sideways.
import assert from "node:assert/strict";
import { test } from "node:test";
import { bugColumns, bugColumnWidth, BUGS_WIDE, COLUMN_WIDTH, committedForm, MEDIUM, planColumns, PLAN_COLUMNS, WIDE } from "./plan-columns.ts";

test("at 1440 with the chat docked (about 1 030 px) every column shows; unmeasured too", () => {
  assert.deepEqual(planColumns(1030), [...PLAN_COLUMNS]);
  assert.deepEqual(planColumns(null), [...PLAN_COLUMNS]);
});

test("at 1280 (about 870 px) Rang RICE and Confiance leave: the request panel has them", () => {
  const shown = planColumns(870);
  assert.ok(!shown.includes("riceRank") && !shown.includes("confidence"));
  assert.deepEqual(shown, ["position", "key", "title", "rice", "reach", "impact", "effort", "backlog", "stories", "movement"]);
});

test("at 1024 (about 614 px) only N°, the request, RICE, Effort and Depuis stay", () => {
  assert.deepEqual(planColumns(614), ["position", "key", "title", "rice", "effort", "movement"]);
});

test("the request's title always keeps at least 160 px: the fixed columns fit each width they show at", () => {
  for (const [width, columns] of [
    [WIDE, planColumns(WIDE)],
    [MEDIUM, planColumns(MEDIUM)],
    [560, planColumns(560)],
  ] as const) {
    const fixed = columns.filter((c) => c !== "title").reduce((sum, c) => sum + COLUMN_WIDTH[c as keyof typeof COLUMN_WIDTH], 0);
    assert.ok(width - fixed >= 160, `${width}: ${width - fixed} px for the title`);
  }
});

test("the bugs' title keeps at least 150 px at every width the view shows", () => {
  for (const width of [1030, BUGS_WIDE, BUGS_WIDE - 1, 614]) {
    const fixed = bugColumns(width)
      .filter((c) => c !== "title")
      .reduce((sum, c) => sum + bugColumnWidth(c as Exclude<typeof c, "title">, width), 0);
    assert.ok(width - fixed >= 150, `${width}: ${width - fixed} px for the title`);
  }
});

test("the bugs view drops Comptes and Dernier under its wide width", () => {
  assert.equal(bugColumns(1030).length, 8);
  assert.deepEqual(bugColumns(614), ["position", "severity", "key", "title", "status", "sheet"]);
});

test("the capacity head says the committed points in full, short under 1 000 px, not at all under 760", () => {
  assert.equal(committedForm(1030), "long");
  assert.equal(committedForm(870), "short");
  assert.equal(committedForm(614), null);
});
