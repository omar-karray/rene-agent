// « Recevoir un retour client »'s pure rules (lib/sample.ts): where each step shows, when the page polls, what « Écrire »
// still lacks, what the preview asks for, the switch kept per browser. `node --test` strips the types; no network, no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import * as sample from "./sample.ts";
import {
  canSend,
  delivering,
  inModal,
  MAX_TEXT,
  othersBusy,
  parseAfter,
  pollInterval,
  previewQuery,
  sameModel,
  stages,
  writeBody,
  writeMissing,
  type GeneratorModel,
  type SampleView,
  type WriteDraft,
} from "./sample.ts";

function view(over: Partial<SampleView>): SampleView {
  return {
    step: "idle",
    yours: true,
    item: null,
    feedback_id: null,
    feedback_key: null,
    error: null,
    detail: null,
    expires_at: null,
    after: null,
    analysis_run_id: null,
    analysis_refused: null,
    ...over,
  };
}

const CLOUD: GeneratorModel = { provider: "nimbus", label: "Cloud", model: "nimbus-medium", self_hosted: false };

test("the page polls while the server works, and only then", () => {
  assert.equal(pollInterval(undefined), false);
  for (const step of ["generating", "delivering", "ingesting"] as const) assert.equal(pollInterval(view({ step })), 1000);
  for (const step of ["idle", "review", "done", "error"] as const) assert.equal(pollInterval(view({ step })), false);
});

test("the modal holds this person's flow; someone else's is not shown and the button waits for it", () => {
  for (const step of ["generating", "review", "delivering", "ingesting", "error"] as const)
    assert.equal(inModal(view({ step })), true);
  assert.equal(inModal(view({ step: "done" })), false); // the end stays only in the tab that followed it
  assert.equal(inModal(view({ step: "idle" })), false);
  assert.equal(delivering(view({ step: "ingesting" })), true);
  assert.equal(delivering(view({ step: "review" })), false);
  assert.equal(inModal(view({ step: "review", yours: false })), false);
  assert.equal(othersBusy(view({ step: "review", yours: false })), true);
  assert.equal(othersBusy(view({ step: "done", yours: false })), false);
  assert.equal(othersBusy(view({ step: "generating" })), false);
});

test("the text is sent when it is not blank and within the bound", () => {
  assert.equal(canSend("Bonjour"), true);
  assert.equal(canSend("   \n"), false);
  assert.equal(canSend("x".repeat(MAX_TEXT)), true);
  assert.equal(canSend("x".repeat(MAX_TEXT + 1)), false);
});

test("the lines follow the step; « Lancer l'analyse » adds its own, failed when the run was refused", () => {
  const states = (v: SampleView) => stages(v).map((s) => s.state);
  assert.deepEqual(states(view({ step: "delivering", after: "unread" })), ["done", "current", "waiting"]);
  assert.deepEqual(states(view({ step: "ingesting", after: "unread" })), ["done", "done", "current"]);
  assert.deepEqual(states(view({ step: "done", after: "unread" })), ["done", "done", "done"]);
  assert.deepEqual(states(view({ step: "error", error: "delivery" })), ["done", "failed", "waiting"]);
  assert.deepEqual(states(view({ step: "error", error: "ingest" })), ["done", "done", "failed"]);
  assert.deepEqual(
    stages(view({ step: "ingesting", after: "analyse" })).map((s) => s.id),
    ["prepare", "deliver", "read", "analyse"],
  );
  assert.deepEqual(states(view({ step: "ingesting", after: "analyse" })), ["done", "done", "current", "waiting"]);
  assert.deepEqual(states(view({ step: "done", after: "analyse", analysis_run_id: 312 })), ["done", "done", "done", "done"]);
  const refused = view({ step: "done", after: "analyse", analysis_refused: "a prioritize run is running" });
  assert.deepEqual(states(refused), ["done", "done", "done", "failed"]);
});

test("« Après l'envoi » reads « Laisser non lu » unless the browser kept « Lancer l'analyse »", () => {
  assert.equal(parseAfter(null), "unread");
  assert.equal(parseAfter('"analyse"'), "analyse");
  assert.equal(parseAfter('"unread"'), "unread");
  assert.equal(parseAfter("{broken"), "unread");
});

test("no hand-off to the chat is left in the flow's rules", () => {
  assert.equal("handOff" in sample, false);
  assert.equal("analyseCommand" in sample, false);
});

test("the preview asks for the settings and the chosen model, without the empty ones", () => {
  const settings = {
    channel: "email" as const,
    kind: "bug" as const,
    module: null,
    new_company: false,
    injection: true,
    instruction: null,
    seed: 42,
  };
  const query = new URLSearchParams(previewQuery(settings, CLOUD));
  assert.deepEqual(Object.fromEntries(query), {
    channel: "email",
    kind: "bug",
    new_company: "false",
    injection: "true",
    seed: "42",
    provider: "nimbus",
    model: "nimbus-medium",
  });
  assert.equal(new URLSearchParams(previewQuery({ ...settings, instruction: "pressé" }, CLOUD)).get("instruction"), "pressé");
  assert.equal(sameModel(CLOUD, { ...CLOUD }), true);
  assert.equal(sameModel(CLOUD, { ...CLOUD, model: "nimbus-small" }), false);
  assert.equal(sameModel(null, CLOUD), false);
});

test("« Écrire » asks only what the channel and the account need, and sends only that", () => {
  const draft: WriteDraft = {
    channel: "intake",
    kind: "bug",
    account_id: "ACC-07",
    author: "Odile Varenot",
    subject: "  Jalons décalés ",
    comment_on: "BL-03",
    text: "Les jalons glissent.",
  };
  assert.deepEqual(writeMissing(draft, MAX_TEXT), []);
  assert.deepEqual(writeBody(draft), {
    channel: "intake",
    kind: "bug",
    account_id: "ACC-07",
    author: "Odile Varenot",
    subject: "Jalons décalés",
    comment_on: null, // only a comment sits under a work item
    text: "Les jalons glissent.",
  });
  assert.deepEqual(writeMissing({ ...draft, author: null, subject: " ", text: "" }, MAX_TEXT), ["author", "subject", "text"]);
  const comment = { ...draft, channel: "comment" as const, account_id: null, comment_on: null };
  assert.deepEqual(writeMissing(comment, MAX_TEXT), ["comment_on"]); // no account: nobody to name
  assert.deepEqual(writeBody({ ...comment, comment_on: "BL-03" }), {
    channel: "comment",
    kind: "bug",
    account_id: null,
    author: null,
    subject: null,
    comment_on: "BL-03",
    text: "Les jalons glissent.",
  });
});
