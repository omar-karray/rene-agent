// The two-step analysis's pure rules (lib/analysis-steps.ts): a route's request search, and what « Ranger » applies
// from the panel (board 6). `node --test` strips the types; no network, no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import { MATCHES, routeNow, searchRequests, settleArgs, toSettle } from "./analysis-steps.ts";

const req = (id: number, title: string, kind: "feature" | "bug", evidence_count: number) => ({ id, title, kind, evidence_count });
const REQUESTS = [
  req(306, "Gérer les quotas d'utilisation", "feature", 14),
  req(305, "Augmenter le quota journalier", "feature", 9),
  req(361, "Corriger le décompte des appels", "bug", 3),
  req(368, "Corriger l'affichage des tâches", "bug", 1),
];

test("a search shows the need's kind first, then the most backed, matching the key or the words", () => {
  assert.deepEqual(
    searchRequests(REQUESTS, "bug", "").map((r) => r.id),
    [361, 368, 306, 305],
  );
  assert.deepEqual(searchRequests(REQUESTS, "feature", "@368").map((r) => r.id), [368]);
  assert.deepEqual(searchRequests(REQUESTS, "feature", "quota").map((r) => r.id), [306, 305]);
  assert.deepEqual(searchRequests(REQUESTS, "feature", "REQ-30").map((r) => r.id), [306, 305]);
  const many = Array.from({ length: 9 }, (_, i) => req(i + 1, `Demande ${i}`, "feature", i));
  assert.equal(searchRequests(many, "feature", "").length, MATCHES);
});

test("a need to settle is kept « plus tard » and in no request", () => {
  const at = "2026-12-13T09:00:00Z";
  assert.equal(toSettle({ request_id: null, aside: { choice: "later", at, by: "rene", why: "no_request" } }), true);
  assert.equal(toSettle({ request_id: null, aside: { choice: "excluded", at, by: "po", why: null } }), false);
  assert.equal(toSettle({ request_id: 12, aside: null }), false);
  assert.equal(toSettle({ request_id: null }), false);
});

const AT = "2026-12-13T09:00:00Z";

test("« Ranger » on a need « plus tard »: places, writes a new request, or closes; « plus tard » again applies nothing", () => {
  const need = {
    id: 7,
    statement: "Lenteur d'affichage des tâches",
    request_id: null,
    aside: { choice: "later" as const, at: AT, by: "rene" as const, why: "no_request" as const },
  };
  assert.deepEqual(settleArgs(need, { to: "request", request: 368 }), { operation: "place", need: 7, request: 368 });
  assert.equal(settleArgs(need, { to: "request" }), null);
  assert.deepEqual(settleArgs(need, { to: "new", kind: "bug", title: "  Accélérer l'affichage  ", theme: 4 }), {
    operation: "create",
    kind: "bug",
    title: "Accélérer l'affichage",
    description: "Lenteur d'affichage des tâches",
    needs: [7],
    theme: 4,
  });
  assert.equal(settleArgs(need, { to: "new", kind: "bug", title: "  " }), null);
  assert.deepEqual(settleArgs(need, { to: "excluded" }), { operation: "release", need: 7, choice: "excluded" });
  assert.equal(settleArgs(need, { to: "later" }), null);
  assert.equal(settleArgs(need, null), null);
});

test("« Ranger » on a placed need: another request moves it, a new one takes it, « plus tard » or « sans suite » takes it out", () => {
  const need = { id: 9, statement: "Exporter les tâches", request_id: 306, aside: null };
  // « reste dans REQ-306 »: nothing to apply
  assert.equal(settleArgs(need, { to: "request", request: 306 }), null);
  assert.deepEqual(settleArgs(need, { to: "request", request: 368 }), { operation: "place", need: 9, request: 368 });
  assert.deepEqual(settleArgs(need, { to: "new", kind: "feature", title: "Export" }), {
    operation: "create",
    kind: "feature",
    title: "Export",
    description: "Exporter les tâches",
    needs: [9],
  });
  assert.deepEqual(settleArgs(need, { to: "later" }), { operation: "release", need: 9, choice: "later" });
  assert.deepEqual(settleArgs(need, { to: "excluded" }), { operation: "release", need: 9, choice: "excluded" });
});

test("« Ranger » on an open or answered need: « plus tard » sets it aside, « déjà possible » writes nothing", () => {
  const open = { id: 4, statement: "Un mode sombre", request_id: null, aside: null };
  assert.deepEqual(settleArgs(open, { to: "later" }), { operation: "release", need: 4, choice: "later" });
  assert.equal(settleArgs(open, { to: "answered" }), null);
  const excluded = { ...open, aside: { choice: "excluded" as const, at: AT, by: "po" as const, why: null } };
  assert.equal(settleArgs(excluded, { to: "excluded" }), null);
  assert.deepEqual(settleArgs(excluded, { to: "later" }), { operation: "release", need: 4, choice: "later" });
  assert.deepEqual(settleArgs(excluded, { to: "request", request: 12 }), { operation: "place", need: 4, request: 12 });
});

test("where a need stands now, as a route: its request, its aside, the documentation's answer, or open", () => {
  const base = { id: 1, statement: "x", request_id: null, aside: null, resolution: null };
  assert.deepEqual(routeNow({ ...base, request_id: 306, resolution: "new" }), { to: "request", request: 306 });
  assert.deepEqual(routeNow({ ...base, aside: { choice: "later", at: AT, by: "po", why: null } }), { to: "later" });
  assert.deepEqual(routeNow({ ...base, resolution: "shipped" }), { to: "answered" });
  assert.equal(routeNow({ ...base, resolution: "new" }), null);
});
