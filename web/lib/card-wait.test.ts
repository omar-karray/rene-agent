import assert from "node:assert/strict";
import { test } from "node:test";
import type { ChatEntry } from "./assistant";
import { cardWaits, composerSend, threadCards, type CardStates } from "./card-wait.ts";
import type { ProposalStatus } from "./changes";
import type { CleanupStep, CleanupView } from "./cleanup";
import type { GuidedStep, GuidedView } from "./guided";

function view(over: Partial<GuidedView> = {}): GuidedView {
  return {
    status: "waiting",
    unread: 2,
    partial: 0,
    progress: { total: 3, taken: 1, left: 2 },
    feedback_id: 901,
    proposal_id: 10,
    step: 1,
    steps: 2,
    notes: [],
    reread_failed: false,
    seen: [],
    tally: {},
    claimed: [],
    pause: null,
    run_id: 7,
    ...over,
  };
}
const analysis = (over: Partial<GuidedView> = {}): GuidedStep => ({ move: "open", refused: null, detail: null, view: view(over) });
function cleanup(over: Partial<CleanupView> = {}): CleanupStep {
  const shown: CleanupView = { status: "waiting", progress: null, candidate: null, proposal_id: 9, found: {}, tally: {}, moot: 0, last: null };
  return { flow: "cleanup", move: "open", refused: null, detail: null, told: [], view: { ...shown, ...over } };
}
const answer = (turn: number, guided?: GuidedStep | CleanupStep): ChatEntry => ({
  kind: "answer",
  turn,
  text: "",
  refs: [],
  provider: null,
  model: null,
  seconds: null,
  fallback: false,
  at: "",
  ...(guided ? { guided } : {}),
});
const user = (turn: number): ChatEntry => ({ kind: "user", turn, text: "?", at: null });
const tool = (turn: number, proposal_id?: number): ChatEntry => ({
  kind: "tool",
  turn,
  id: `t${turn}`,
  name: "propose_rename",
  args: {},
  summary: null,
  ...(proposal_id !== undefined ? { proposal_id } : {}),
});
const skill = (turn: number): ChatEntry => ({ kind: "skill", turn, change: { skill: "analyse", by: "rene" } }) as unknown as ChatEntry;

const states = (guided: GuidedView | undefined, statuses: Record<number, ProposalStatus> = {}): CardStates => ({
  guided,
  proposal: (id) => statuses[id],
});

test("the thread's cards: its latest analysis step, the cleanup step only when last, each proposal once", () => {
  const older = analysis({ proposal_id: 3 });
  const latest = analysis();
  const cards = threadCards([user(1), answer(1, older), user(2), tool(2, 4), tool(2, 4), answer(2, latest), skill(3)]);
  assert.equal(cards.analysis, latest);
  assert.deepEqual(cards.proposals, [4]);
  assert.equal(cards.cleanup, null);
  const tidy = cleanup();
  assert.equal(threadCards([user(1), answer(1, tidy), skill(2)]).cleanup, tidy, "a switch line does not count");
  assert.equal(threadCards([answer(1, tidy), user(2), answer(2)]).cleanup, null, "an older cleanup step answers nothing");
});

test("the guided card waits while the session waits on it, and only then", () => {
  const cards = threadCards([answer(1, analysis())]);
  assert.equal(cardWaits(cards, states(view())), true);
  assert.equal(cardWaits(cards, states(undefined)), false, "the session not read yet: nothing blocks");
  assert.equal(cardWaits(cards, states(view({ proposal_id: 11 }))), false, "the session moved past this card");
  const paused = { status: "paused" as const, pause: { reason: "po" as const, detail: null } };
  assert.equal(cardWaits(threadCards([answer(1, analysis(paused))]), states(view(paused))), false, "« Reprendre » is no decision");
  const asked = { ...analysis(), asked: { kind: "ask_aside" as const, proposal_id: 10 } } as GuidedStep;
  assert.equal(cardWaits(threadCards([answer(1, asked)]), states(view())), false, "René's typed question is answered in words");
});

test("the cleanup's card waits on the PO; a stopped one does not", () => {
  assert.equal(cardWaits(threadCards([answer(1, cleanup())]), states(undefined)), true);
  assert.equal(cardWaits(threadCards([answer(1, cleanup({ status: "paused" }))]), states(undefined)), false);
});

test("a proposal card René's tools brought waits until it is decided", () => {
  const cards = threadCards([user(1), tool(1, 4), answer(1)]);
  assert.equal(cardWaits(cards, states(undefined, { 4: "waiting" })), true);
  assert.equal(cardWaits(cards, states(undefined, { 4: "applied" })), false);
  assert.equal(cardWaits(cards, states(undefined, {})), false, "still loading: nothing blocks");
  assert.equal(cardWaits(threadCards([user(1), tool(1), answer(1)]), states(undefined)), false, "a tool with no card");
});

test("the composer sends words when no turn runs and no card waits; a waiting card says why", () => {
  assert.deepEqual(composerSend("oui", false, false), { can: true, blocked: false });
  assert.deepEqual(composerSend("oui", false, true), { can: false, blocked: true });
  assert.deepEqual(composerSend("  ", false, false), { can: false, blocked: false });
  assert.deepEqual(composerSend("oui", true, true), { can: false, blocked: false }, "a turn runs: the button is Stop");
});
