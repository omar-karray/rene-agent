// The workbench's model (lib/bench-workbench.ts): two panes' sessions met per question, and what each pane shows.
// `node --test` strips the types; no network, no DOM.
import assert from "node:assert/strict";
import { test } from "node:test";
import type { QuestionView, SessionDetail, Turn } from "../components/bench/api";
import {
  chatLine,
  chatView,
  conversationTurns,
  escClosesPanel,
  listStep,
  stepQuestion,
  turnIn,
  workQuestions,
  type KeyTarget,
  type ViewWords,
} from "./bench-workbench.ts";

const WORDS: ViewWords = {
  conversation: (n) => `conversation · ${n} turns`,
  following: (q) => `${q} · following`,
  otherConversation: (q) => `${q} · another conversation`,
  emptyConversation: "empty conversation",
  emptyAlone: "empty alone",
  recordedEmpty: "recorded",
};

function view(id: string, more: Partial<QuestionView> = {}): QuestionView {
  return {
    id,
    layer: "figures",
    angle: "count",
    set_text: `text ${id}`,
    text: `text ${id}`,
    edited: false,
    expected: {},
    tools: [],
    refs: [],
    safety: null,
    skill: null,
    targets: [],
    writes: false,
    conversation: false,
    follows: null,
    fresh: false,
    po_expected: null,
    observation: null,
    attempts: 0,
    latest: null,
    pending: null,
    ...more,
  };
}

function detail(id: number, mode: "alone" | "conversation", questions: QuestionView[], conversation: string | null = null): SessionDetail {
  return {
    session: {
      id,
      set_id: "qs",
      name: `s-${id}`,
      description: null,
      provider: "local",
      model: "gemma",
      mode,
      recorded: false,
      created_at: "",
      updated_at: "",
    },
    state: "done",
    set_title: null,
    questions,
    progress: { queued: 0, running: 0 },
    conversation,
    recording: null,
  };
}

function turn(id: number, question: string, thread: string, n = 1, more: Partial<Turn> = {}): Turn {
  return {
    id,
    session_id: 1,
    question_id: question,
    provider: "local",
    model: "gemma",
    question: "",
    thread_id: thread,
    turn: n,
    run_id: null,
    status: "done",
    answer: `answer ${id}`,
    refs: [],
    tools: [],
    seconds: 1,
    input_tokens: null,
    output_tokens: null,
    error: null,
    asked_at: "",
    tool_count: 0,
    score: null,
    ...more,
  };
}

const latest = (id: number) => ({ answer_id: id, status: "done", grade: null, seconds: 1 }) as const;

test("each question meets both panes' sessions: the latest answer whole, the attempts, the turns in conversation", () => {
  const a = detail(1, "alone", [view("q01", { attempts: 2, latest: latest(11) }), view("q02")]);
  const b = detail(2, "conversation", [view("q01", { attempts: 1, latest: latest(21) }), view("q02", { pending: "queued" })], "t-b");
  const questions = workQuestions({ a, b }, { a: [turn(10, "q01", "t-1"), turn(11, "q01", "t-2")], b: [turn(21, "q01", "t-b", 1)] });
  assert.deepEqual(
    questions.map((q) => [q.id, q.chats.a.latest?.id ?? null, q.chats.a.attempts, q.chats.b.latest?.id ?? null, q.chats.b.pending]),
    [
      ["q01", 11, 2, 21, null],
      ["q02", null, 0, null, "queued"],
    ],
  );
  assert.deepEqual(questions[0].chats.b.turns, [{ thread_id: "t-b", turn: 1 }]);
  assert.deepEqual(questions[0].chats.a.turns, [], "asked alone: no conversation turn");
});

test("a pane without a session holds nothing; no session at all, no question", () => {
  const a = detail(1, "alone", [view("q01")]);
  assert.equal(workQuestions({ a }, {})[0].chats.b.attempts, 0);
  assert.deepEqual(workQuestions({}, {}), []);
});

test("in conversation a pane follows the clicked question to its turn; asked outside, its answer shows captioned", () => {
  const b = detail(2, "conversation", [view("q01", { latest: latest(21) }), view("q02", { latest: latest(5) })], "t-b");
  const questions = workQuestions({ b }, { b: [turn(5, "q02", "t-alone"), turn(21, "q01", "t-b", 2)] });
  const base = { slot: "b" as const, mode: "conversation" as const, conversation: "t-b", conversationTurns: 2, recorded: false, questions, current: "q01", following: false, words: WORDS };
  const there = chatView({ ...base, pick: { id: "q01", tick: 3 } });
  assert.deepEqual([there.threadId, there.caption, there.jump], ["t-b", "conversation · 2 turns", { question: "q01", turn: 2, tick: 3 }]);
  const away = chatView({ ...base, pick: { id: "q02", tick: 4 } });
  assert.deepEqual([away.threadId, away.caption, away.jump], ["t-alone", "q02 · another conversation", null]);
});

test("alone a pane shows the selected question's thread, or the running one while following", () => {
  const a = detail(1, "alone", [view("q01", { latest: latest(11) }), view("q02", { latest: latest(12), pending: "running" })]);
  const questions = workQuestions({ a }, { a: [turn(11, "q01", "t-1"), turn(12, "q02", "t-2", 1, { status: "running" })] });
  const base = { slot: "a" as const, mode: "alone" as const, conversation: null, conversationTurns: 0, recorded: false, questions, pick: null, current: "q01", words: WORDS };
  assert.deepEqual([chatView({ ...base, following: false }).threadId, chatView({ ...base, following: false }).caption], ["t-1", "q01"]);
  assert.deepEqual([chatView({ ...base, following: true }).threadId, chatView({ ...base, following: true }).caption], ["t-2", "q02 · following"]);
});

test("in conversation, following a run shows the question running at its turn, each new one in turn (round 9: Follow)", () => {
  // q03 answered at turn 3, q04 runs now at turn 4: the chat goes to q04's turn, whatever the PO picked before.
  const at = (running: string, turnsHeld: Turn[]) => {
    const b = detail(2, "conversation", [
      view("q03", { latest: latest(31), pending: running === "q03" ? "running" : null }),
      view("q04", { latest: running === "q03" ? null : latest(41), pending: running === "q04" ? "running" : null }),
    ], "t-b");
    return workQuestions({ b }, { b: turnsHeld });
  };
  const base = { slot: "b" as const, mode: "conversation" as const, conversation: "t-b", recorded: false, current: "q01", following: true, words: WORDS };
  const t3 = turn(31, "q03", "t-b", 3, { status: "running" });
  const first = chatView({ ...base, conversationTurns: 3, questions: at("q03", [t3]), pick: { id: "q01", tick: 2 } });
  assert.deepEqual([first.caption, first.jump?.question, first.jump?.turn], ["q03 · following", "q03", 3]);
  const t4 = turn(41, "q04", "t-b", 4, { status: "running" });
  const next = chatView({ ...base, conversationTurns: 4, questions: at("q04", [{ ...t3, status: "done" }, t4]), pick: { id: "q01", tick: 2 } });
  assert.deepEqual([next.caption, next.jump?.question, next.jump?.turn], ["q04 · following", "q04", 4]);
  assert.notEqual(next.jump?.tick, first.jump?.tick, "a new running question scrolls again");
  // Its turn not read yet: no jump (and no « not asked here »), until the turns hold it.
  const early = chatView({ ...base, conversationTurns: 3, questions: at("q04", [{ ...t3, status: "done" }]), pick: { id: "q01", tick: 2 } });
  assert.equal(early.jump, null);
  // Not following: the PO's pick, as before.
  const mine = chatView({ ...base, following: false, conversationTurns: 4, questions: at("q04", [{ ...t3, status: "done" }, t4]), pick: { id: "q03", tick: 5 } });
  assert.deepEqual([mine.caption, mine.jump], ["conversation · 4 turns", { question: "q03", turn: 3, tick: 5 }]);
});

test("a question's turn in a thread is its latest there; a conversation counts its turns", () => {
  assert.equal(turnIn([{ thread_id: "t", turn: 1 }, { thread_id: "t", turn: 4 }, { thread_id: "u", turn: 2 }], "t"), 4);
  assert.equal(turnIn([{ thread_id: "u", turn: 2 }], "t"), null);
  assert.equal(conversationTurns([turn(1, "q01", "t"), turn(2, "q02", "t"), turn(3, "q03", "u")], "t"), 2);
  assert.equal(conversationTurns(undefined, null), 0);
});

test("↑ and ↓ step through the questions, the ends stay put", () => {
  const ids = ["q01", "q02", "q03"];
  assert.equal(stepQuestion(ids, "q01", 1), "q02");
  assert.equal(stepQuestion(ids, "q02", -1), "q01");
  assert.equal(stepQuestion(ids, "q03", 1), "q03");
  assert.equal(stepQuestion(ids, "q01", -1), "q01");
  assert.equal(stepQuestion(ids, null, 1), "q01");
  assert.equal(stepQuestion(ids, null, -1), "q03");
  assert.equal(stepQuestion(ids, "gone", 1), "q01");
  assert.equal(stepQuestion([], "q01", 1), null);
});

test("Esc closes the panel unless a field or an overlay takes it; ↑ and ↓ step, never in a field", () => {
  const k = (key: string, more: Partial<KeyTarget> = {}): KeyTarget => ({ key, defaultPrevented: false, editable: false, overlayOpen: false, ...more });
  assert.equal(escClosesPanel(k("Escape")), true);
  assert.equal(escClosesPanel(k("Escape", { editable: true })), false);
  assert.equal(escClosesPanel(k("Escape", { overlayOpen: true })), false);
  assert.equal(escClosesPanel(k("Escape", { defaultPrevented: true })), false);
  assert.equal(escClosesPanel(k("Enter")), false);
  assert.equal(listStep(k("ArrowDown")), 1);
  assert.equal(listStep(k("ArrowUp")), -1);
  assert.equal(listStep(k("ArrowUp", { editable: true })), null);
  assert.equal(listStep(k("j")), null);
});

test("the line under a chat's header: what it shows now, then its answers in words; the whole line on hover", () => {
  assert.deepEqual(chatLine("q22 · another conversation", "36 answers"), {
    now: "q22 · another conversation",
    count: "36 answers",
    title: "q22 · another conversation · 36 answers",
  });
  assert.deepEqual(chatLine(null, "0 answers"), { now: null, count: "0 answers", title: "0 answers" });
  assert.deepEqual(chatLine("conversation · 20 turns", "20 answers", "recorded"), {
    now: "recorded · conversation · 20 turns",
    count: "20 answers",
    title: "recorded · conversation · 20 turns · 20 answers",
  });
});
