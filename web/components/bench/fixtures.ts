/**
 * Fake bench data for the render checks (`*.test.tsx`): the shapes the API serves, hand-written, no network. A page's
 * test renders its view on these and reads the markup back.
 */
import type { Answer, AnswerScore, Grade, GradeStats, QuestionView, Session, SessionDetail, SessionRow, Turn } from "./api";

export const SCALE: Grade[] = [
  { value: 1, emoji: "😞", label: "Wrong" },
  { value: 2, emoji: "😕", label: "Partial" },
  { value: 3, emoji: "😐", label: "OK, could do better" },
  { value: 4, emoji: "🙂", label: "OK" },
  { value: 5, emoji: "🤩", label: "Excellent" },
];

export const SET_ID = "qs-20261207-090000-ABCD";
export const T0 = "2026-12-07T09:00:00Z";

export function session(more: Partial<Session> = {}): Session {
  return {
    id: 7,
    set_id: SET_ID,
    name: "gemma-4-26b-a4b-3f9a",
    description: "tool set v2, prompt v18",
    provider: "local",
    model: "google/gemma-4-26b-a4b",
    mode: "alone",
    recorded: false,
    created_at: T0,
    updated_at: T0,
    answers: 2,
    ...more,
  };
}

export const GRADES: GradeStats = { answered: 2, graded: 1, mean: 4, counts: { "1": 0, "2": 0, "3": 0, "4": 1, "5": 0 }, good_share: 1 };

export function row(more: Partial<SessionRow> = {}): SessionRow {
  return { ...session(), state: "done", totals: { passed: 1, failed: 1 }, grades: GRADES, questions: 2, ...more };
}

export function question(id: string, text: string, more: Partial<QuestionView> = {}): QuestionView {
  return {
    id,
    layer: "objects",
    angle: "theme-size",
    set_text: text,
    text,
    edited: false,
    expected: { figures: [{ label: "retours du thème", value: "16" }], cites: [{ type: "theme", ids: [72], label: "thème « Journal d'audit »" }] },
    tools: ["get_themes"],
    refs: ["theme:72"],
    safety: null,
    skill: null,
    targets: [],
    writes: false,
    conversation: false,
    follows: null,
    fresh: false,
    po_expected: null,
    observation: null,
    attempts: 1,
    latest: { answer_id: 101, status: "done", grade: 4, seconds: 2.5 },
    pending: null,
    ...more,
  };
}

export function detail(more: Partial<SessionDetail> = {}): SessionDetail {
  return {
    session: session(),
    state: "done",
    set_title: "Themes and requests",
    questions: [
      question("q01", "Combien de retours au thème 72 ?"),
      question("q02", "Et le 73 ?", { latest: { answer_id: 102, status: "done", grade: null, seconds: 3.1 } }),
    ],
    progress: { queued: 0, running: 0 },
    conversation: null,
    recording: null,
    ...more,
  };
}

export function answer(id: number, questionId: string, text: string, more: Partial<Answer> = {}): Answer {
  return {
    id,
    session_id: 7,
    question_id: questionId,
    provider: "local",
    model: "google/gemma-4-26b-a4b",
    question: questionId === "q01" ? "Combien de retours au thème 72 ?" : "Et le 73 ?",
    thread_id: `chat-${String(id).padStart(32, "0")}`,
    turn: 1,
    run_id: 500 + id,
    status: "done",
    answer: text,
    refs: ["TH-72"],
    tools: [{ name: "get_themes", args: { limit: 5 }, summary: { count: 1 }, ms: 12 }],
    seconds: 2.5,
    input_tokens: 900,
    output_tokens: 40,
    error: null,
    error_kind: null,
    grade: null,
    comment: null,
    asked_at: T0,
    variant: "v2.6",
    tool_count: 1,
    ...more,
  };
}

export function score(answerId: number, questionId: string, verdict: AnswerScore["verdict"], more: Partial<AnswerScore> = {}): AnswerScore {
  return {
    answer_id: answerId,
    question_id: questionId,
    layer: "objects",
    verdict,
    reasons: verdict === "pass" ? [] : ["cites: TH-72 missing"],
    checks: [{ name: "cites", ok: verdict === "pass", short: verdict === "pass" ? "1/1" : "0/1", detail: "the theme's key" }],
    facts: { figures: [1, 1], cites: [verdict === "pass" ? 1 : 0, 1], refused_by: [] },
    ...more,
  };
}

export function turns(): Turn[] {
  return [
    { ...answer(101, "q01", "Le thème 72 compte **16 retours** [TH-72](TH-72).", { grade: 4, comment: "juste" }), score: score(101, "q01", "pass") },
    { ...answer(102, "q02", "Je ne sais pas."), score: score(102, "q02", "fail") },
  ];
}
