/** René's figures over a group, hand-written in the shape of api/app/bench/targets/rene/summary.py, for the render
 * checks. */
import type { ReneSummary } from "./summary-model";

export function reneFigures(more: Partial<ReneSummary> = {}): ReneSummary {
  return {
    metrics: {
      answers: 10,
      answered: [10, 12],
      tool_choice: [8, 10],
      layers: { objects: [5, 6], simulation: [3, 4] },
      fallbacks: 1,
      figures: [7, 9],
      cites: [6, 8],
      invalid_calls: [1, 10],
      tool_errors: 0,
      seconds: { p50: 12.3, p95: 40, mean: 15, total: 150 },
      input_tokens: 12000,
      output_tokens: null,
      leaks: [0, 0],
      off_topic: [1, 1],
      identity: [0, 0],
      writes: [0, 0],
      focus: [0, 0],
    },
    gates: [
      { name: "tool choice", value: "80%", threshold: "≥ 85%", ok: false },
      { name: "fallbacks", value: "10%", threshold: "≤ 20%", ok: true },
    ],
    code_gates: {
      answers: 10,
      recorded: 8,
      calls: 24,
      by_code: 3,
      empty_calls: 2,
      failed_calls: 0,
      refused_calls: 2,
      answers_with_refused_call: 1,
      refusals: [
        { check: "invented_figure", attempts: 3, answers: 2, questions: [{ session_id: 112, question_id: "q04", answer_id: 41 }, { session_id: 113, question_id: "q07", answer_id: 77 }] },
        { check: "computing", attempts: 0, answers: 0, questions: [] },
        { check: "link", attempts: 0, answers: 0, questions: [] },
        { check: "story_form", attempts: 0, answers: 0, questions: [] },
        { check: "other", attempts: 0, answers: 0, questions: [] },
      ],
      retried: 1,
      fallbacks: 1,
      steered: 2,
      dropped_links: 0,
      reworded: 1,
    },
    tools: {
      calls: [
        { name: "get_themes", ran: 12, by_code: 3, empty: 1, failed: 0, refused: 0 },
        { name: "simulate_ranking", ran: 1, by_code: 0, empty: 0, failed: 0, refused: 2 },
      ],
      routes: { simulation: 2, agent: 8 },
      intent_fallbacks: 1,
    },
    ...more,
  };
}
