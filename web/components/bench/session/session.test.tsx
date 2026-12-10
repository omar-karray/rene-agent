/**
 * The Session page's views on fake data: the whole layout, the header (recorded or not, running or not), the score,
 * a turn open beside the chat with the target's trace, and the relaunch form. The container (queries, polling) is not
 * rendered here: only what each view draws from its props. The target's pieces come from a fake renderer: the core
 * draws whatever renderer is plugged in (René's own render test: `app/console/bench/rene/session.test.tsx`).
 */
import assert from "node:assert/strict";
import { test } from "node:test";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { TooltipProvider } from "@/components/ui/tooltip";
import type { Followed, SessionScore, Turn } from "../api";
import { answer, detail, GRADES, question, SCALE, score, session, SET_ID, turns } from "../fixtures";
import { TargetProvider, type TargetRenderer } from "../target";
import { ChatView } from "./chat-view";
import { QuestionList } from "./question-list";
import { RelaunchForm } from "./relaunch-form";
import { ScoreStrip } from "./score-strip";
import { SessionHeader } from "./session-header";
import { SessionLayout } from "./session-layout";
import { TurnPanel } from "./turn-panel";

const noop = () => {};
const HEADER = { onDescribe: noop, onAskAll: noop, onStop: noop, onRemove: noop };
const TURN_ACTIONS = { onClose: noop, onGrade: noop, onNotes: noop, onAskAgain: noop };
const exportUrl = (format: "md" | "json") => `/api/bench/sessions/7/export?format=${format}`;
/** A target the core knows nothing about: it says where each of its pieces is drawn. */
const FAKE: TargetRenderer = {
  name: "Fake",
  Trace: ({ followed }) => <p>fake trace: {String(followed.trace?.steps)} steps</p>,
  AnswerFacts: ({ answer }) => <span>fake facts of {answer.question_id}</span>,
  Summary: () => <p>fake summary</p>,
};
const asFake = (node: ReactNode) => renderToStaticMarkup(<TargetProvider renderer={FAKE}>{node}</TargetProvider>);
/** The header's copy buttons carry a tooltip: the console's layout provides it. */
const withTips = (node: ReactNode) => renderToStaticMarkup(<TooltipProvider>{node}</TooltipProvider>);

const SCORE: SessionScore = {
  session_id: 7,
  set_id: SET_ID,
  answers: [score(101, "q01", "pass"), score(102, "q02", "fail")],
  totals: { passed: 1, failed: 1, not_answered: { timeout: 1 } },
  layers: {},
  grades: GRADES,
  target: null,
};

const FOLLOWED: Followed = {
  answer: turns()[1],
  score: turns()[1].score,
  trace: { steps: 3 }, // the target's own shape: the core passes it to the renderer untouched
  run: {
    run_id: 602,
    erased: false,
    calls: [
      {
        seq: 1,
        node: "answer",
        model: "google/gemma-4-26b-a4b",
        system_sha: "abc",
        messages: [{ role: "user", content: "Et le 73 ?" }],
        response: "Je ne sais pas.",
        error: null,
        input_tokens: 900,
        output_tokens: 40,
        seconds: 2.5,
      },
    ],
  },
  prompts: { abc: "You are the assistant." },
};

test("the page shows the header, the score, the questions and the chat, with no turn open", () => {
  const html = withTips(
    <SessionLayout
      detail={detail()}
      turns={turns()}
      score={SCORE}
      scale={SCALE}
      canAct
      busy={false}
      exportUrl={exportUrl}
      selection={<button type="button">Select…</button>}
      header={HEADER}
      open={null}
      onOpenAnswer={noop}
      onOpenQuestion={noop}
    />,
  );
  assert.match(html, /gemma-4-26b-a4b-3f9a/);
  assert.match(html, /local · google\/gemma-4-26b-a4b/);
  assert.match(html, /Themes and requests/);
  assert.match(html, /1 pass · 0 partial · 1 fail/);
  assert.match(html, /1 not answered/);
  assert.match(html, /aria-label="Questions"/);
  assert.match(html, /Combien de retours au thème 72 \?/);
  assert.match(html, /Each question in a fresh thread/);
  assert.match(html, /<strong>16 retours<\/strong>/);
  assert.doesNotMatch(html, /Code&#x27;s verdict|Code's verdict/);
});

test("a recorded session never asks again; a running one can stop but not be deleted", () => {
  const recorded = withTips(
    <SessionHeader
      detail={detail({ session: session({ recorded: true, mode: "conversation" }), recording: { thread_id: "chat-1", title: "Revue" } })}
      exportUrl={exportUrl}
      canAct
      busy={false}
      selection={null}
      actions={HEADER}
    />,
  );
  assert.match(recorded, /disabled="" title="a recorded session holds a real conversation&#x27;s answers[^"]*"[^>]*>.*Ask all/);
  assert.match(recorded, /Recorded from « Revue » chat-1/);
  assert.match(recorded, /href="\/api\/bench\/sessions\/7\/export\?format=md" download=""/);

  const running = withTips(
    <SessionHeader
      detail={detail({ state: "running", progress: { queued: 1, running: 1 } })}
      exportUrl={exportUrl}
      canAct
      busy={false}
      selection={null}
      actions={HEADER}
    />,
  );
  assert.match(running, /1 running · 1 queued/);
  assert.match(running, /title="drops the queued questions[^"]*"[^>]*>.*Stop/);
  assert.doesNotMatch(running, /disabled=""[^>]*title="drops the queued/);
  assert.match(running, /disabled="" title="questions of this session are queued or running: stop first"/);
});

test("the questions show their state, verdict, grade and tags; the open one is marked", () => {
  const html = renderToStaticMarkup(
    <QuestionList
      questions={[
        question("q01", "Combien ?"),
        question("q02", "Et le 73 ?", { pending: "running", follows: "q01", edited: true }),
        question("q03", "Et le 74 ?", { attempts: 0, latest: null }),
      ]}
      scores={{ q01: score(101, "q01", "pass") }}
      scale={SCALE}
      openQuestion="q02"
      onOpen={noop}
    />,
  );
  assert.match(html, /1 attempt/);
  assert.match(html, />running</);
  assert.match(html, />not asked</);
  assert.match(html, />pass</);
  assert.match(html, /🙂 4/);
  assert.match(html, /edited · follows q01/);
  assert.match(html, /aria-current="true"[^>]*>.*q02/);
});

test("in conversation, the chat groups turns under their thread; a running turn waits, a timeout says not answered", () => {
  const thread = "chat-" + "a".repeat(32);
  const shown: Turn[] = [
    { ...answer(201, "q01", "16 retours.", { thread_id: thread, turn: 1 }), score: score(201, "q01", "pass") },
    { ...answer(202, "q02", "", { thread_id: thread, turn: 2, status: "running" }), score: null },
    {
      ...answer(203, "q03", "", { thread_id: thread, turn: 3, status: "failed", error: "timed out after 120 s" }),
      score: score(203, "q03", null, { not_answered: "timeout" }),
    },
  ];
  const html = renderToStaticMarkup(<ChatView turns={shown} mode="conversation" scale={SCALE} openAnswer={202} onOpen={noop} />);
  assert.match(html, /Conversation 1 · 3 turns/);
  assert.match(html, new RegExp(thread));
  assert.match(html, /René is answering…/);
  assert.match(html, /not answered: timed out/);
  assert.match(html, /timed out after 120 s/);
  assert.match(html, /ran with v2\.6/);
  assert.match(renderToStaticMarkup(<ChatView turns={[]} mode="alone" scale={SCALE} openAnswer={null} onOpen={noop} />), /Nothing asked yet\./);
});

test("with a target's renderer, each answer carries the facts the target draws", () => {
  const html = asFake(<ChatView turns={turns()} mode="alone" scale={SCALE} openAnswer={null} onOpen={noop} />);
  assert.match(html, /fake facts of q01/);
  assert.match(html, /fake facts of q02/);
});

test("the open turn shows the verdict and why, the grade, what is expected, then the target's trace and the model calls", () => {
  const html = asFake(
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
  assert.match(html, /Code&#x27;s verdict|Code's verdict/);
  assert.match(html, />fail</);
  assert.match(html, /cites: TH-72 missing/);
  assert.match(html, /Your grade/);
  assert.match(html, /retours du thème/);
  assert.match(html, /Your notes/);
  assert.match(html, /fake trace: 3 steps/);
  assert.match(html, /1 · answer/);
  assert.match(html, /You are the assistant\./);
});

test("a turn not yet traced says it is reading; one that cannot be asked again says why", () => {
  const html = renderToStaticMarkup(
    <TurnPanel
      turn={turns()[0]}
      question={null}
      followed={undefined}
      scale={SCALE}
      canAct
      askable="already running: wait for it, or stop the session"
      saving={false}
      actions={TURN_ACTIONS}
    />,
  );
  assert.match(html, /Reading the trace…/);
  assert.match(html, /disabled="" title="already running: wait for it, or stop the session"/);
  assert.doesNotMatch(html, /Expected \(code\)/);
});

test("the score strip says the totals apart from not answered, and the grades beside them", () => {
  const html = renderToStaticMarkup(<ScoreStrip score={{ ...SCORE, grades: { ...GRADES, graded: 0, mean: null, good_share: null } }} />);
  assert.match(html, /1 pass · 0 partial · 1 fail/);
  assert.match(html, /1 not answered/);
  assert.match(html, /nothing graded yet/);
  assert.doesNotMatch(html, /<details>/);
});

test("the relaunch form offers the presets with their counts, says what the words resolve to and what is skipped", () => {
  const html = renderToStaticMarkup(
    <RelaunchForm
      mode="conversation"
      selection={{
        presets: [
          { name: "not_pass", label: "not pass", questions: ["q02"], pending: 0 },
          { name: "all", label: "all", questions: ["q01", "q02"], pending: 0 },
        ],
        layers: ["objects", "actions"],
        resolved: { questions: ["q02"], skipped: [{ question: "q01", why: "running" }] },
      }}
      error={null}
      canAct
      sending={false}
      onPreview={noop}
      onSubmit={noop}
    />,
  );
  assert.match(html, /not pass \(1\)/);
  assert.match(html, /all \(2\)/);
  assert.match(html, /value="not_pass"/);
  assert.match(html, /<option value="actions">actions<\/option>/);
  assert.match(html, /1 question to ask/);
  assert.match(html, /q01: running/);
  assert.match(html, /Replay what each question follows first/);
  const alone = renderToStaticMarkup(
    <RelaunchForm mode="alone" selection={undefined} error="nothing named" canAct={false} sending={false} onPreview={noop} onSubmit={noop} />,
  );
  assert.doesNotMatch(alone, /Replay what each question follows first/);
  assert.match(alone, /nothing named/);
  assert.match(alone, /type="submit" disabled=""/);
});
