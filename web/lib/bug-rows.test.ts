// A bug's row in the plan's bugs view (lib/bug-rows.ts): its sheet's state and its severity mark.
import assert from "node:assert/strict";
import { test } from "node:test";
import { canDraftSheet, severityMark, sheetState } from "./bug-rows.ts";
import type { BugSheetState } from "./plan.ts";

const sheet = (extra: Partial<BugSheetState>): BugSheetState => ({ id: 40, status: "draft", ...extra });

test("no sheet, or a rejected one: « pas encore de fiche », and « Rédiger la fiche » is offered", () => {
  assert.deepEqual(sheetState(null), { kind: "none" });
  assert.deepEqual(sheetState(undefined), { kind: "none" });
  assert.deepEqual(sheetState(sheet({ status: "rejected" })), { kind: "none" });
  assert.ok(canDraftSheet(null) && canDraftSheet(sheet({ status: "rejected" })));
});

test("a drafted sheet, or a validated one whose send is still to retry, waits for the PO", () => {
  assert.deepEqual(sheetState(sheet({ status: "draft" })), { kind: "waiting" });
  assert.deepEqual(sheetState(sheet({ status: "approved" })), { kind: "waiting" });
  assert.ok(!canDraftSheet(sheet({ status: "draft" })));
});

test("a sent sheet says its Plane key; fixed, or back with its new reports, from its life", () => {
  assert.deepEqual(sheetState(sheet({ status: "pushed", plane_ref: "CAD-214", life: "sent" })), {
    kind: "sent",
    ref: "CAD-214",
  });
  assert.deepEqual(sheetState(sheet({ status: "pushed", plane_ref: null })), { kind: "sent", ref: null });
  assert.deepEqual(sheetState(sheet({ status: "pushed", plane_ref: "CAD-9", life: "fixed" })), {
    kind: "fixed",
    ref: "CAD-9",
  });
  assert.deepEqual(sheetState(sheet({ status: "pushed", life: "reopened", new_reports: 2 })), {
    kind: "back",
    reports: 2,
  });
  assert.ok(!canDraftSheet(sheet({ status: "pushed" })));
});

test("the severity mark is code's alone, or the PO's with their glyph and code's level for the tooltip", () => {
  assert.deepEqual(severityMark({ severity: "S2", code_severity: "S2", severity_override: null }), {
    severity: "S2",
    byPo: false,
    code: null,
  });
  assert.deepEqual(severityMark({ severity: "S1", code_severity: "S2", severity_override: "S1" }), {
    severity: "S1",
    byPo: true,
    code: "S2",
  });
  // An older API (no code_severity, no severity_override), or `/triage`'s shape: the severity alone.
  assert.deepEqual(severityMark({ severity: "S3" }), { severity: "S3", byPo: false, code: null });
});
