/**
 * The generic Session views with René's renderer plugged in, as the console's bench layout plugs it: each answer
 * carries what code counted in it, and an open turn draws René's trace (his tool calls and their outcomes). The
 * views themselves are tested on a fake renderer (`components/bench/session/session.test.tsx`).
 */
import assert from "node:assert/strict";
import { test } from "node:test";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import type { Followed } from "@/components/bench/api";
import { question, SCALE, turns } from "@/components/bench/fixtures";
import { ChatView } from "@/components/bench/session/chat-view";
import { TurnPanel } from "@/components/bench/session/turn-panel";
import { TargetProvider } from "@/components/bench/target";
import { RENE } from "./renderer";

const noop = () => {};
const TURN_ACTIONS = { onClose: noop, onGrade: noop, onNotes: noop, onAskAgain: noop };
const asRene = (node: ReactNode) => renderToStaticMarkup(<TargetProvider renderer={RENE}>{node}</TargetProvider>);

const FOLLOWED: Followed = {
  answer: turns()[1],
  score: turns()[1].score,
  trace: {
    calls: [{ name: "get_themes", args: { id: 73 }, outcome: "empty", rows: 0, detail: null, ms: 9, by_code: false }],
    unlisted_refused: 0,
    intent: null,
    steered: null,
    rounds: 1,
    attempts_recorded: true,
    attempts: [],
    fallback: false,
    clarified: false,
    dropped_links: [],
    reworded: [],
    retried: false,
    checks: [],
  },
  run: { run_id: 602, erased: false, calls: [] },
  prompts: {},
};

test("with René's renderer, each answer carries what code counted in it", () => {
  const html = asRene(<ChatView turns={turns()} mode="alone" scale={SCALE} openAnswer={null} onOpen={noop} />);
  assert.match(html, /figures 1\/1 · cites 1\/1/);
  assert.match(html, /figures 1\/1 · cites 0\/1/);
});

test("an open turn draws René's trace: each tool call and what it returned", () => {
  const html = asRene(
    <TurnPanel
      turn={turns()[1]}
      question={question("q02", "Et le 73 ?")}
      followed={FOLLOWED}
      scale={SCALE}
      canAct
      askable={null}
      saving={false}
      actions={TURN_ACTIONS}
    />,
  );
  assert.match(html, /get_themes<\/code>/);
  assert.match(html, /→ empty/);
});
