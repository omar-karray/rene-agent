// The two-step analysis's pure rules (lib/analysis-steps.ts): a route's request search, and what « Ranger » applies
// from the panel (board 6). `node --test` strips the types; no network, no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import { MATCHES, searchRequests, settleArgs, toSettle } from "./analysis-steps.ts";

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

test("« Ranger » places, writes a new request, or closes without follow-up; « plus tard » applies nothing", () => {
  const need = { id: 7, statement: "Lenteur d'affichage des tâches" };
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
