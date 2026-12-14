import assert from "node:assert/strict";
import { test } from "node:test";
import {
  applySnapshot,
  applyWork,
  draftsOf,
  EMPTY_WORK,
  nextExpiry,
  outcomeLine,
  parseSnapshot,
  parseWork,
  pruneWork,
  RECENT_MS,
  STALE_MS,
  graphsAtWork,
  judgingOf,
  queueOf,
  savedDraftsOf,
  stepLabel,
  storyDraftingOf,
  workingLabel,
  workLine,
  workOn,
  type LiveWorkState,
  type WorkRow,
} from "./live-work.ts";
import { LIVE_EN } from "./i18n/live-en.ts";
import { LIVE_FR } from "./i18n/live-fr.ts";

const T0 = Date.parse("2026-12-12T10:00:00Z");
const at = (ms: number) => new Date(T0 + ms).toISOString();

let seq = 0;
function row(over: Partial<WorkRow>): WorkRow {
  seq += 1;
  return {
    id: seq,
    at: at(seq * 10),
    run_id: 7,
    graph: "analyze",
    step: "read_feedback",
    kind: "feedback",
    object_id: 1,
    draft: null,
    phase: "start",
    outcome: {},
    call_seq: null,
    ...over,
  };
}

const fold = (rows: WorkRow[], from: LiveWorkState = EMPTY_WORK) => rows.reduce(applyWork, from);

// ── The reducer ──────────────────────────────────────────────────────────────────────────────────────

test("an object holds its latest row: the step going on, then what it found", () => {
  const start = row({ phase: "start" });
  const end = row({ phase: "end", outcome: { needs: 2, bugs: 1 } });

  const going = fold([start]);
  assert.equal(workOn(going, "feedback", 1)?.phase, "start");
  assert.equal(workOn(going, "feedback", 1)?.since, Date.parse(start.at));

  const done = applyWork(going, end);
  assert.deepEqual(workOn(done, "feedback", 1), {
    id: end.id,
    run_id: 7,
    graph: "analyze",
    step: "read_feedback",
    phase: "end",
    since: Date.parse(end.at),
    outcome: { needs: 2, bugs: 1 },
    facts: { needs: 2, bugs: 1 },
  });
  assert.equal(done.lastId, end.id);
  assert.equal(workOn(done, "feedback", 2), null);
  assert.equal(workOn(done, "need", 1), null); // the kind is part of the key
});

test("a row older than the one an object holds changes nothing, and the same row twice is the same state", () => {
  const start = row({});
  const end = row({ phase: "end" });
  const done = fold([start, end]);

  assert.equal(applyWork(done, start), done);
  assert.equal(applyWork(done, end), done);
});

test("a request being written is a draft of its run until its save maps it to an id", () => {
  const writing = row({ step: "write_requests", kind: "request", object_id: null, draft: "feature-581" });
  const other = row({ step: "write_requests", kind: "request", object_id: null, draft: "feature-581", run_id: 8 });
  const ended = row({
    step: "write_requests",
    kind: "request",
    object_id: null,
    draft: "feature-581",
    phase: "end",
    outcome: { title: "Export PDF", kind: "feature" },
  });

  const going = fold([writing, other]);
  assert.deepEqual(
    draftsOf(going, "request").map((d) => [d.run_id, d.draft, d.phase]),
    [
      [7, "feature-581", "start"],
      [8, "feature-581", "start"],
    ],
  );
  assert.deepEqual(draftsOf(going, "theme"), []);

  const done = applyWork(going, ended);
  const [mine, theirs] = draftsOf(done, "request"); // the order they were begun: an end never moves a draft
  assert.deepEqual([mine.run_id, mine.phase, mine.outcome.title], [7, "end", "Export PDF"]); // not saved yet
  assert.deepEqual([theirs.run_id, theirs.phase], [8, "start"]);

  const saved = applyWork(done, row({ step: "save_requests", kind: "request", object_id: 272, draft: "feature-581", phase: "end" }));
  assert.deepEqual(
    draftsOf(saved, "request").map((d) => d.run_id),
    [8],
  );
  assert.equal(workOn(saved, "request", 272)?.step, "save_requests");
});

test("a draft that fails, or a group written as several requests, leaves the list", () => {
  const group = row({ step: "write_requests", kind: "request", object_id: null, draft: "feature-581" });
  const split = row({
    step: "write_requests",
    kind: "request",
    object_id: null,
    draft: "feature-581",
    phase: "end",
    outcome: { split: ["feature-581/1", "feature-581/2"] },
  });
  const parts = ["feature-581/1", "feature-581/2"].map((draft) =>
    row({ step: "write_requests", kind: "request", object_id: null, draft, phase: "end", outcome: { title: draft } }),
  );
  const state = fold([group, split, ...parts]);
  assert.deepEqual(
    draftsOf(state, "request").map((d) => d.draft),
    ["feature-581/1", "feature-581/2"],
  );

  const decided = applyWork(state, row({ step: "save_requests", kind: "request", object_id: null, draft: "feature-581/1", phase: "fail", outcome: { reason: "decided" } }));
  assert.deepEqual(
    draftsOf(decided, "request").map((d) => d.draft),
    ["feature-581/2"],
  );
});

test("a draft key of a kind with no drafts, or a row with neither key, moves only the last id", () => {
  const failed = row({ step: "fetch_storage_drops", kind: "feedback", object_id: null, draft: "drops/inapp/FB-1.json", phase: "fail" });
  const state = applyWork(EMPTY_WORK, failed);
  assert.deepEqual(state, { ...EMPTY_WORK, lastId: failed.id });
});

test("a snapshot is folded in id order, and the stream resumes after its last id", () => {
  const start = row({ object_id: 5 });
  const end = row({ object_id: 5, phase: "end", outcome: { needs: 1, bugs: 0 } });
  const later = row({ object_id: 6 });

  const state = applySnapshot(EMPTY_WORK, { now: [later], recent: [end, start], last_id: later.id + 3 });

  assert.equal(workOn(state, "feedback", 5)?.phase, "end");
  assert.equal(workOn(state, "feedback", 6)?.phase, "start");
  assert.equal(state.lastId, later.id + 3);
});

// ── Expiry ───────────────────────────────────────────────────────────────────────────────────────────

test("a result goes after the API's window, a start only when it is stale, a draft only when its run died", () => {
  const since = T0;
  const iso = new Date(since).toISOString();
  const state = fold([
    row({ id: 900, at: iso, object_id: 1, phase: "end" }),
    row({ id: 901, at: iso, object_id: 2, phase: "start" }),
    row({ id: 902, at: iso, step: "write_requests", kind: "request", object_id: null, draft: "g1", phase: "end" }),
  ]);

  assert.equal(pruneWork(state, since + RECENT_MS - 1), state);
  assert.equal(nextExpiry(state), since + RECENT_MS);

  const later = pruneWork(state, since + RECENT_MS);
  assert.equal(workOn(later, "feedback", 1), null);
  assert.equal(workOn(later, "feedback", 2)?.phase, "start");
  assert.equal(draftsOf(later, "request").length, 1);
  assert.equal(nextExpiry(later), since + STALE_MS);

  const gone = pruneWork(later, since + STALE_MS);
  assert.deepEqual(gone, { objects: {}, drafts: {}, lastId: 902 });
  assert.equal(nextExpiry(gone), null);
});

// ── Parsing ──────────────────────────────────────────────────────────────────────────────────────────

test("a row is read only when it has the row's shape", () => {
  const good = row({ outcome: { needs: 1 } });
  assert.deepEqual(parseWork(JSON.parse(JSON.stringify(good))), good);
  assert.equal(parseWork({ ...good, kind: "invoice" }), null);
  assert.equal(parseWork({ ...good, phase: "done" }), null);
  assert.equal(parseWork({ ...good, object_id: "1" }), null);
  assert.equal(parseWork({ ...good, at: "yesterday" }), null);
  assert.deepEqual(parseWork({ ...good, outcome: null, call_seq: undefined })?.outcome, {});
  assert.deepEqual(parseSnapshot({ now: [good, { id: "x" }], recent: "no", last_id: 9 }), {
    now: [good],
    recent: [],
    last_id: 9,
  });
});

// ── The lines ────────────────────────────────────────────────────────────────────────────────────────

const end = (step: string, outcome: Record<string, unknown>) => ({ step, phase: "end" as const, outcome });

test("a step's label names what it does; a step the table does not know yet is at work", () => {
  assert.equal(stepLabel("read_feedback", LIVE_FR), "lit le retour");
  assert.equal(stepLabel("judge_needs", LIVE_FR), "juge les besoins");
  assert.equal(stepLabel("write_requests", LIVE_FR), "écrit la demande");
  assert.equal(stepLabel("name_themes", LIVE_FR), "nomme le thème");
  assert.equal(stepLabel("draft", LIVE_FR), "rédige la story");
  assert.equal(stepLabel("a_step_to_come", LIVE_FR), "au travail");
  assert.equal(workLine({ step: "read_feedback", phase: "start", outcome: {} }, LIVE_EN), "reads the feedback");
});

test("a reading says its needs and bugs, or what a feedback with no need is", () => {
  assert.equal(outcomeLine(end("read_feedback", { needs: 2, bugs: 0 }), LIVE_FR), "2 besoins");
  assert.equal(outcomeLine(end("read_feedback", { needs: 1, bugs: 1 }), LIVE_FR), "1 bug trouvé");
  assert.equal(outcomeLine(end("read_feedback", { needs: 3, bugs: 1 }), LIVE_FR), "2 besoins, 1 bug trouvé");
  assert.equal(outcomeLine(end("read_feedback", { nature: "praise" }), LIVE_FR), "un compliment");
  assert.equal(
    outcomeLine(end("read_feedback", { needs: 1, bugs: 0, flagged: true }), LIVE_EN),
    "1 need, suspicious instruction set aside",
  );
});

test("a need judged says its resolution, whether it is documented, and when code decided it", () => {
  assert.equal(outcomeLine(end("judge_needs", { resolution: "defect", cited: 1, fallback: false }), LIVE_FR), "défaut, documenté");
  assert.equal(outcomeLine(end("judge_needs", { resolution: "new", cited: 0, fallback: true }), LIVE_FR), "nouveau, décidé par défaut");
  assert.equal(outcomeLine(end("judge_needs", { resolution: "exists", cited: 0, skipped: true, fallback: false }), LIVE_EN), "already possible, below the floor");
});

test("requests, themes, ranks and stories each say what code stored", () => {
  const fr = (step: string, outcome: Record<string, unknown>) => outcomeLine(end(step, outcome), LIVE_FR);
  assert.equal(fr("write_requests", { title: "Export PDF des devis", kind: "bug" }), "« Export PDF des devis », bug");
  assert.equal(fr("write_requests", { split: ["a", "b"] }), "en 2 demandes");
  assert.equal(fr("save_requests", { attached: 2 }), "a grandi · +2 besoins");
  assert.equal(fr("attach_to_requests", { attached: 1 }), "a grandi · +1 besoin");
  assert.equal(fr("save_requests", {}), "enregistrée");
  assert.equal(fr("match_to_backlog", { backlog_key: "CAD-20" }), "au backlog : CAD-20");
  assert.equal(fr("match_to_backlog", { backlog_key: null }), "rien de proche");
  assert.equal(fr("match_to_backlog", { matched: "CAD-20" }), "au backlog : CAD-20"); // a row written before the key
  assert.equal(fr("assign_to_themes", { requests: 2 }), "+2 demandes");
  assert.equal(fr("draft", { request_id: 9, title: "Exporter le Gantt" }), "« Exporter le Gantt »");
  assert.equal(fr("draft", { request_id: 9 }), "story rédigée");
  assert.equal(fr("load_unread_feedback", {}), null);
  assert.equal(fr("name_themes", { title: "Exports" }), "« Exports »");
  assert.equal(fr("save_themes", { requests: 4 }), "4 demandes");
  assert.equal(fr("place_needs", { feedback_id: 3, request_id: 272 }), "rangé dans REQ-272");
  assert.equal(fr("assess_impact", { impact: "high", effort: "M" }), "impact fort, taille M");
  assert.equal(fr("propose_moscow", { category: "should" }), "Should");
  assert.equal(fr("estimate", { points: 5, request_id: 9 }), "5 points");
  assert.equal(fr("invest_critic", { passed: false }), "à réviser");
  assert.equal(fr("save_feedback", { channel: "email", new: true }), "nouveau retour");
  assert.equal(fr("save_feedback", { channel: "intake", new: false }), "déjà connu");
});

test("a failure says its reason; a start has no outcome line", () => {
  const failed = (reason: string) => ({ step: "read_feedback", phase: "fail" as const, outcome: { reason } });
  assert.equal(outcomeLine(failed("invalid_twice"), LIVE_FR), "réponse illisible deux fois");
  assert.equal(outcomeLine(failed("a_reason_to_come"), LIVE_FR), "n'a pas abouti");
  assert.equal(outcomeLine({ step: "read_feedback", phase: "start", outcome: {} }, LIVE_FR), null);
  assert.equal(workLine(end("read_feedback", { needs: 1, bugs: 1 }), LIVE_EN), "1 bug found");
});

test("the two languages name the same steps, reasons and codes, and the steps the API records all have a label", () => {
  const tables = ["steps", "reasons", "natures", "resolutions", "requestKinds", "impactLevels", "moscow"] as const;
  for (const table of tables) {
    assert.deepEqual(Object.keys(LIVE_EN[table]).sort(), Object.keys(LIVE_FR[table]).sort(), table);
  }
  const recorded = [
    "fetch_mailpit", "fetch_storage_drops", "save_feedback", "load_unread_feedback", "read_feedback",
    "check_readings", "save_readings", "judge_needs", "attach_to_requests", "write_requests", "save_requests",
    "match_to_backlog", "assign_to_themes", "group_new_themes", "name_themes",
    "save_themes", "place_needs", "explain_routes", "assess_impact", "propose_moscow", "explain_ranks", "draft",
    "invest_critic", "revise", "estimate",
  ];
  assert.deepEqual(Object.keys(LIVE_FR.steps).sort(), recorded.sort());
  for (const words of [LIVE_FR, LIVE_EN]) {
    for (const reason of ["invalid_twice", "unfinished", "decided", "step_failed", "unloadable"]) {
      assert.ok(reason in words.reasons, reason);
    }
  }
});

// ── What R7's screens read beyond one row ────────────────────────────────────────────────────────────

test("an object keeps what this run's earlier steps found; another run starts again", () => {
  const read = row({ object_id: 40, phase: "end", outcome: { needs: 2, bugs: 1 } });
  const check = row({ object_id: 40, step: "check_readings", phase: "start" });
  const state = fold([read, check]);
  assert.deepEqual(workOn(state, "feedback", 40)?.facts, { needs: 2, bugs: 1 });
  const again = applyWork(state, row({ object_id: 40, run_id: 9, phase: "start" }));
  assert.deepEqual(workOn(again, "feedback", 40)?.facts, {});
});

test("a saved draft hands its facts to the object it becomes", () => {
  const draft = { kind: "request" as const, object_id: null, draft: "feature-3" };
  const writing = row({ ...draft, step: "write_requests", outcome: { needs: [1, 2], feedback: 2, accounts: 2 } });
  const written = row({ ...draft, step: "write_requests", phase: "end", outcome: { title: "Export PDF", kind: "feature" } });
  const saved = row({ ...draft, step: "save_requests", object_id: 300, phase: "end", outcome: { draft: "feature-3" } });
  const state = fold([writing, written, saved]);
  assert.equal(workOn(state, "request", 300)?.facts.title, "Export PDF");
  assert.equal(workOn(state, "request", 300)?.facts.accounts, 2);
  assert.deepEqual(savedDraftsOf(state, "request").map((d) => d.id), [300]); // its card stays until the list holds it
  assert.deepEqual(savedDraftsOf(state, "theme"), []);
});

test("a story being drafted is a draft until its row exists", () => {
  const drafting = row({ step: "draft", kind: "story", object_id: null, draft: "request-361", graph: "stories", outcome: { request_id: 361 } });
  const state = fold([drafting]);
  assert.deepEqual(draftsOf(state, "story").map((d) => d.facts.request_id), [361]);
  const made = applyWork(state, row({ step: "draft", kind: "story", object_id: 31, draft: "request-361", phase: "end", graph: "stories", outcome: { title: "Signaler un jalon", draft: "request-361" } }));
  assert.deepEqual(draftsOf(made, "story"), []);
  assert.equal(workOn(made, "story", 31)?.facts.request_id, 361);
});

test("a feedback's needs judged now are counted from the needs' rows", () => {
  const judge = (need: number, feedback: number, phase: "start" | "end" = "start") =>
    row({ step: "judge_needs", kind: "need", object_id: need, phase, outcome: { feedback_id: feedback } });
  const state = fold([judge(1000, 1), judge(1001, 1), judge(2000, 2), judge(2000, 2, "end")]);
  assert.equal(judgingOf(state, 1)?.needs, 2);
  assert.equal(judgingOf(state, 2), null);
  assert.equal(judgingOf(state, 3), null);
});

test("a feedback in the queue says its place; the steps with a count say it", () => {
  const queued = { step: "load_unread_feedback", phase: "start" as const, outcome: { position: 3, of: 12 } };
  assert.deepEqual(queueOf(queued), { position: 3, of: 12 });
  assert.equal(queueOf({ ...queued, phase: "end" }), null);
  assert.equal(workingLabel(queued, LIVE_FR), "en file, 3e sur 12");
  assert.equal(workingLabel({ ...queued, outcome: { position: 1, of: 2 } }, LIVE_FR), "en file, 1er sur 2");
  assert.equal(workingLabel(queued, LIVE_EN), "queued, 3rd of 12");
  assert.equal(workingLabel({ step: "attach_to_requests", outcome: { attached: 2 } }, LIVE_FR), "rattache 2 besoins");
  assert.equal(workingLabel({ step: "assign_to_themes", outcome: { requests: 2 } }, LIVE_FR), "range 2 demandes ici");
  assert.equal(workingLabel({ step: "match_to_backlog", outcome: {} }, LIVE_FR), "rapproche du backlog");
});

test("the graphs at work are those of the steps going on and of the results still shown", () => {
  const state = fold([
    row({ graph: "analyze", object_id: 1 }),
    row({ graph: "prioritize", step: "assess_impact", kind: "request", object_id: 4, phase: "end" }),
  ]);
  assert.deepEqual([...graphsAtWork(state)].sort(), ["analyze", "prioritize"]);
  assert.equal(graphsAtWork(EMPTY_WORK).size, 0);
});

test("the two languages carry the same chain and strip words", () => {
  assert.deepEqual(Object.keys(LIVE_EN.chain).sort(), Object.keys(LIVE_FR.chain).sort());
  assert.deepEqual(Object.keys(LIVE_EN.strip.working).sort(), Object.keys(LIVE_FR.strip.working).sort());
  for (const step of Object.keys(LIVE_FR.chain)) assert.ok(step in LIVE_FR.steps, step);
});

test("René drafting a story for a request: its draft, then its story's next steps; another request's is not it", () => {
  const story = (over: Partial<WorkRow>) => row({ graph: "stories", kind: "story", run_id: 21, ...over });
  const drafting = fold([story({ step: "draft", object_id: null, draft: "request-306", outcome: { request_id: 306 } })]);
  assert.equal(storyDraftingOf(drafting, 306)?.step, "draft");
  assert.equal(storyDraftingOf(drafting, 307), null);
  // the save maps the draft to its story (phase end): the critic's step starts on it, the request still drafting
  const saved = fold(
    [
      story({ step: "draft", object_id: 88, draft: "request-306", phase: "end", outcome: { request_id: 306, title: "Exporter" } }),
      story({ step: "invest_critic", object_id: 88, outcome: { request_id: 306 } }),
    ],
    drafting,
  );
  assert.equal(storyDraftingOf(saved, 306)?.step, "invest_critic");
  // every step ended: nothing under way, the CTA comes back
  const done = fold([story({ step: "invest_critic", object_id: 88, phase: "end", outcome: { request_id: 306 } })], saved);
  assert.equal(storyDraftingOf(done, 306), null);
});
