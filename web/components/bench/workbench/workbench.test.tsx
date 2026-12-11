/**
 * The workbench on fake data (the bench's generic part, ADR-120; the owner's round 1 of 2026-12-11): the Sessions card
 * with its run controls on the session's row and no loose toolbar; one chat at a time with the switch above it
 * (« + Chat B », « Both » off until B shows a session), no show/hide button; the session's model in the chat's header
 * and no switch for it; no score or compare view; the questions rail with one chip per chat and one ▶; a graded row
 * (five faces from the API's scale, no emoji, the comment, code's verdict beside them); grading off for a reviewer and
 * for a turn never answered, each saying why; a session of « Edit sessions » with its results and its actions. No
 * network: the queries are seeded, and nothing fetches during a static render.
 */
import assert from "node:assert/strict";
import { test } from "node:test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { TooltipProvider } from "@/components/ui/tooltip";
import { READ_ONLY_TITLE } from "@/lib/account";
import { PLAIN, TargetProvider } from "../target";
import { workQuestions } from "@/lib/bench-workbench";
import { SCALE, SET_ID, detail, row, session, turns } from "../fixtures";
import { GradedSection } from "../grading/graded-section";
import { QuestionPanel } from "./question-panel";
import { ChatPane } from "./chat-pane";
import { SessionItem } from "./sessions-sheet";
import { Workbench } from "./workbench";

const DETAIL = detail();
const VERSION = DETAIL.questions.map((q) => `${q.latest?.answer_id}:${q.latest?.status}:${q.pending}`).join(";");
const EMOJI = /\p{Extended_Pictographic}/u;

function render(node: ReactNode, canAct = true, activity: unknown[] = []): string {
  const client = new QueryClient();
  client.setQueryData(["me"], { canAct });
  client.setQueryData(["bench", "grades"], SCALE);
  client.setQueryData(["bench", "activity"], activity);
  client.setQueryData(["bench", "sessions", { set_id: SET_ID }], [row()]);
  client.setQueryData(["bench", "session", 7], DETAIL);
  client.setQueryData(["bench", "turns", 7, VERSION], { session: DETAIL.session, turns: turns() });
  return renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <TargetProvider renderer={{ ...PLAIN, name: "René" }}>
        <TooltipProvider>{node}</TooltipProvider>
      </TargetProvider>
    </QueryClientProvider>,
  );
}

const bench = () => <Workbench setId={SET_ID} setName="Themes and requests" fresh={false} />;

test("the Sessions card: « Sessions » (the set is named once, on the sets card), « New session », « Edit sessions », chat A's row", () => {
  const html = render(bench());
  assert.match(html, /<h2[^>]*>Sessions<\/h2>/);
  assert.doesNotMatch(html.slice(html.indexOf('aria-label="Sessions"'), html.indexOf('aria-label="Selection"')), /Sessions for:|Themes and requests/);
  assert.match(html, /1 session/);
  assert.match(html, /> ?New session</);
  assert.match(html, /> ?Edit sessions</);
  const card = html.slice(html.indexOf('aria-label="Sessions"'), html.indexOf('aria-label="Selection"'));
  assert.match(card, /aria-label="Chat A: gemma-4-26b-a4b-3f9a"/);
  assert.match(card, /local · google\/gemma-4-26b-a4b/);
  assert.match(card, /2\/2 answered/);
  for (const control of ["Launch all", "Relaunch", "Stop"]) assert.match(card, new RegExp(`> ?${control}<`));
  assert.match(card, /aria-label="Run options of gemma-4-26b-a4b-3f9a"/);
  assert.match(card, /aria-label="Follow the run in Chat A"/);
  // Each control off says why: nothing ticked to relaunch, nothing running to stop.
  assert.match(card, /data-hint="Tick questions for Chat A first/);
  assert.match(card, /data-hint="Nothing runs in this session"/);
});

test("one chat at a time: the switch shows A, offers « + Chat B », « Both » off until B shows a session; no show/hide", () => {
  const html = render(bench());
  assert.match(html, /aria-label="Chat shown"/);
  assert.match(html, /aria-pressed="true"[^>]*data-hint="Show Chat A \(gemma-4-26b-a4b-3f9a\)"/);
  assert.match(html, /data-hint="Add chat B: a second session of this set/);
  assert.match(html, /data-hint="Pick a session in chat B first"><button[^>]*aria-pressed="false"[^>]*disabled=""/);
  assert.doesNotMatch(html, /Show chat B|Hide chat B/);
  assert.match(html, /id="bench-chat-a"/);
  assert.doesNotMatch(html, /id="bench-chat-b"/);
});

test("chat A shows its session, its name and its model, with no model switch and no session menu", () => {
  const html = render(bench());
  assert.match(html, /gemma-4-26b-a4b-3f9a/);
  assert.match(html, /google\/gemma-4-26b-a4b/);
  assert.doesNotMatch(html, /aria-label="[^"]*(tool set|model)[^"]*"[^>]*role="combobox"|>Tool set</i);
  assert.doesNotMatch(html, /aria-label="Session menu"/);
  assert.match(html, /tool set v2, prompt v18/);
});

test("the workbench has no score, compare or history view: Results holds them", () => {
  const html = render(bench());
  assert.doesNotMatch(html, />Score</);
  assert.doesNotMatch(html, />Compare</);
  assert.doesNotMatch(html, /versus/i);
  assert.doesNotMatch(html, />History</);
});

test("the questions rail: each question with one chip per chat in use, a tick for its relaunch, and one ▶", () => {
  const html = render(bench());
  assert.match(html, /Combien de retours au thème 72 \?/);
  assert.match(html, /Et le 73 \?/);
  assert.match(html, /aria-pressed="false" aria-label="Chat A: graded 4 or 5\. Click to tick q01 for Chat A&#x27;s relaunch"/);
  assert.match(html, /aria-label="Ask q01"/);
  assert.doesNotMatch(html, /type="checkbox"[^>]*Select q01/);
  assert.doesNotMatch(html, /aria-label="Relaunch q01"/);
});

test("a question is a one-line row: no fold, no notes, no grading, no trace, no per-chat ask in the list", () => {
  const html = render(bench());
  const list = html.slice(html.indexOf('<ol class="space-y-1 p-2" aria-label="Questions"'), html.indexOf("</ol>"));
  assert.match(list, /id="bench-q-row-q01"/);
  // One line, never unfolded: no chevron; the whole text lives in the side panel.
  assert.doesNotMatch(list, /Unfold q01| aria-expanded="/);
  for (const gone of [/Expected answer/, /Observation/, /Code expects/, /aria-label="Grade"/, /Comment/, /Ask again in Chat A/]) {
    assert.doesNotMatch(list, gone);
  }
  // Nothing selected: no panel.
  assert.doesNotMatch(html, /id="bench-question-panel"/);
});

const opened = () => <Workbench setId={SET_ID} setName="Themes and requests" fresh={false} open={{ session: 7, question: "q01" }} />;

test("a selected question opens its side panel beside the chats, pushing them: text, code expects, notes, then chat A's answer", () => {
  const html = render(opened());
  const at = html.indexOf('id="bench-question-panel"');
  assert.ok(at > html.indexOf('id="bench-work"'), "the panel sits after the work area, in the same row");
  assert.match(html, /aria-label="Resize the question&#x27;s panel"/);
  const panel = html.slice(at);
  assert.match(panel, /<aside aria-label="Question q01: its detail, answers and evaluation"/);
  assert.match(panel, /aria-label="Close the question&#x27;s panel" aria-keyshortcuts="Escape"[^>]*data-hint="Close the question&#x27;s panel"/);
  assert.match(panel, /Combien de retours au thème 72 \?/);
  for (const part of ["Code expects", "Your notes", "Answers"]) assert.match(panel, new RegExp(`>${part}<`));
  assert.match(panel, /aria-label="Expected answer for q01"/);
  assert.match(panel, /aria-label="Observation on q01"/);
  assert.match(panel, /retours du thème<\/span> = <span class="font-medium">16</);
  assert.match(panel, /aria-label="Chat A&#x27;s answer to q01: keys 1 to 5 grade it"/);
  assert.match(panel, /aria-label="Ask again in Chat A"/);
  assert.match(panel, /aria-label="Evaluation"/);
  // The row is marked selected in the list.
  assert.match(html, /aria-pressed="true" aria-label="Show q01&#x27;s answers in the chats"/);
});

function both(): ReactNode {
  const b = detail({ session: session({ id: 8, name: "mistral-small-9c1d", provider: "mistral", model: "mistral-small" }) });
  const [q01] = workQuestions({ a: DETAIL, b }, { a: turns(), b: turns() });
  const pane = (id: number, name: string) => ({ id, name, model: "m", recorded: false, conversation: null, mode: "alone" as const });
  return <QuestionPanel question={q01} sessions={{ a: pane(7, "gemma-4-26b-a4b-3f9a"), b: pane(8, "mistral-small-9c1d") }} onAsk={() => {}} onClose={() => {}} />;
}

test("the panel holds one section per chat in use, each with its session, verdict, relaunch, evaluation and trace", () => {
  const html = render(both());
  const a = html.indexOf('aria-label="Chat A&#x27;s answer to q01');
  const b = html.indexOf('aria-label="Chat B&#x27;s answer to q01');
  assert.ok(a > 0 && b > a, "A's section, then B's");
  assert.match(html.slice(a, b), /gemma-4-26b-a4b-3f9a/);
  assert.match(html.slice(b), /mistral-small-9c1d/);
  assert.match(html, /aria-label="Ask again in Chat B"/);
  assert.equal((html.match(/role="group" aria-label="Evaluation"/g) ?? []).length, 2);
  assert.equal((html.match(/tabindex="0"/g) ?? []).length, 2);
});

test("grading from the panel: five faces from the API's scale (no emoji), useGrading's grade pressed and toned, the comment", () => {
  const html = render(opened());
  const panel = html.slice(html.indexOf('id="bench-question-panel"'));
  for (const face of ["frown", "annoyed", "meh", "smile", "laugh"]) assert.match(panel, new RegExp(`lucide-${face}`));
  for (const g of SCALE) assert.match(panel, new RegExp(`aria-label="${g.value} · ${g.label.replace(/[(),]/g, "\\$&")}`));
  assert.doesNotMatch(panel, EMOJI);
  assert.match(panel, /aria-pressed="true" aria-label="4 · OK \(click again to clear\)"[^]*?lucide-smile[^"]*text-ok/);
  assert.match(panel, /value="juste"/);
  assert.match(panel, /data-hint="5 · Excellent"/);
});

const graded = (more: Partial<Parameters<typeof GradedSection>[0]> = {}) => (
  <GradedSection sessionId={7} answer={{ id: 101, grade: 4, comment: "juste" }} notAnswered={false} head={<span>head</span>} label="Chat A's answer to q01" {...more} />
);

test("grading is off for a reviewer and for a turn never answered, and says why", () => {
  const reviewer = render(graded(), false);
  assert.ok(reviewer.includes(READ_ONLY_TITLE.replaceAll("'", "&#x27;")) || reviewer.includes(READ_ONLY_TITLE));
  assert.match(reviewer, /disabled=""/);
  const missed = render(graded({ notAnswered: true }));
  assert.match(missed, /Not answered \(the turn never got its chance\)/);
  assert.match(missed, /disabled=""/);
});

test("« Edit sessions »: a session with its model, mode, results and mean, opened in a chat, its actions at hand", () => {
  const html = render(
    <SessionItem
      row={row({ totals: { passed: 1, failed: 1, not_answered: { timeout: 1 } } })}
      activity={[]}
      inChat={{ a: 7, b: null }}
      onOpenIn={() => {}}
      onRemoved={() => {}}
    />,
  );
  assert.match(html, /gemma-4-26b-a4b-3f9a/);
  assert.match(html, /#7/);
  assert.match(html, /tool set v2, prompt v18/);
  assert.match(html, /local · google\/gemma-4-26b-a4b/);
  assert.match(html, />alone</);
  assert.match(html, /made 7 Dec 2026/);
  assert.match(html, /2\/2/); // answered of the set
  assert.match(html, /1 not answered/);
  assert.match(html, /1✓ 0~ 1✗/);
  assert.match(html, /1\/2/); // graded of answered
  assert.match(html, /lucide-smile[^]*4\.0/); // the mean, with its face
  assert.match(html, />in A</);
  assert.match(html, /data-hint="Already shown in Chat A"[^>]*>(<button[^>]*disabled=""[^>]*>)?Open in A</);
  // One session, one chat: open in A, it cannot open in B too.
  assert.match(html, /data-hint="Already open in A: a session shows in one chat at a time"[^>]*>(<button[^>]*disabled=""[^>]*>)?Open in B</);
  assert.match(html, /aria-label="More for gemma-4-26b-a4b-3f9a"/);
  assert.doesNotMatch(html, EMOJI);
});

test("the chat's header: its letter as a small marker, then the session's dropdown by name; no « Chat A », no dot", () => {
  const html = render(bench(), true, [{ session_id: 7, set_id: SET_ID, running: 1 }]);
  const pane = html.slice(html.indexOf('aria-label="Chat A"'));
  const header = pane.slice(0, pane.indexOf('id="bench-chat-a"'));
  assert.match(header, /<h2[^>]*>A<\/h2>/);
  assert.doesNotMatch(header, />Chat A</);
  assert.match(header, /aria-label="Chat A&#x27;s session"[^]*?gemma-4-26b-a4b-3f9a/);
  assert.doesNotMatch(header, /#7 · gemma/); // the trigger shows the name, not the option's whole line
  assert.doesNotMatch(header, /role="img"/);
  // A running session has one dot: its row in the Sessions card (the switch above the chat has none either).
  assert.equal((html.match(/role="img" aria-label="1 running"/g) ?? []).length, 1);
  const card = html.slice(html.indexOf('aria-label="Sessions"'), html.indexOf('aria-label="Selection"'));
  assert.match(card, /role="img" aria-label="1 running"/);
});

// A closed dropdown renders no option on the server: the rule it applies (the other chat's session disabled) is
// `canOpenIn` in lib/bench-sessions.test.ts; « Open in A/B » is checked above on a session of the sheet.
test("chat B's header: the letter B, then its own session by name, the other chat's never shown in it", () => {
  const html = render(
    <ChatPane
      slot="b"
      sessions={[row(), row({ id: 9, name: "mistral-small-0b1c" })]}
      session={session({ id: 9, name: "mistral-small-0b1c" })}
      recordedThread={null}
      other={7}
      onPick={() => {}}
      onNew={() => {}}
      canAct
      view={{ threadId: null, kept: null, caption: null, version: "", empty: "", jump: null }}
      answers={0}
      folding={{ collapsible: false, collapsed: false, onToggle: () => {} }}
    />,
  );
  assert.match(html, /<h2[^>]*>B<\/h2>/);
  assert.match(html, /aria-label="Chat B&#x27;s session"[^]*?mistral-small-0b1c/);
  assert.doesNotMatch(html, /gemma-4-26b-a4b-3f9a/);
});
