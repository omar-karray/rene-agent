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
import { SCALE, SET_ID, detail, row, turns } from "../fixtures";
import { GradedRow } from "../grading/graded-row";
import { SessionItem } from "./sessions-sheet";
import { Workbench } from "./workbench";

const DETAIL = detail();
const VERSION = DETAIL.questions.map((q) => `${q.latest?.answer_id}:${q.latest?.status}:${q.pending}`).join(";");
const EMOJI = /\p{Extended_Pictographic}/u;

function render(node: ReactNode, canAct = true): string {
  const client = new QueryClient();
  client.setQueryData(["me"], { canAct });
  client.setQueryData(["bench", "grades"], SCALE);
  client.setQueryData(["bench", "activity"], []);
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

test("the Sessions card: its set, « New session », « Edit sessions », and chat A's session row with its run controls", () => {
  const html = render(bench());
  assert.match(html, /Sessions for:.*Themes and requests/);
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
  assert.match(card, /title="Tick questions for Chat A first/);
  assert.match(card, /title="Nothing runs in this session"/);
});

test("one chat at a time: the switch shows A, offers « + Chat B », « Both » off until B shows a session; no show/hide", () => {
  const html = render(bench());
  assert.match(html, /aria-label="Chat shown"/);
  assert.match(html, /aria-pressed="true"[^>]*title="Show Chat A \(gemma-4-26b-a4b-3f9a\)"/);
  assert.match(html, /title="Add chat B: a second session of this set/);
  assert.match(html, /aria-pressed="false"[^>]*disabled=""[^>]*title="Pick a session in chat B first"/);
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
  // The unfolded rows hold one ask per chat: asked already, it asks again.
  assert.match(html, /aria-label="Ask again in Chat A"/);
});

const graded = (more: Partial<Parameters<typeof GradedRow>[0]> = {}) => (
  <GradedRow
    sessionId={7}
    answer={{ id: 101, grade: 4, comment: "juste" }}
    notAnswered={false}
    lead={<span>lead</span>}
    trail={<span>code&apos;s verdict</span>}
    label="René A's answer to q01"
    {...more}
  />
);

test("a graded row: five faces from the API's scale (no emoji), the current one pressed and toned, the comment, the verdict beside", () => {
  const html = render(graded());
  for (const face of ["frown", "annoyed", "meh", "smile", "laugh"]) assert.match(html, new RegExp(`lucide-${face}`));
  for (const g of SCALE) assert.match(html, new RegExp(`aria-label="${g.value} · ${g.label.replace(/[(),]/g, "\\$&")}`));
  assert.doesNotMatch(html, EMOJI);
  assert.equal((html.match(/aria-pressed="true"/g) ?? []).length, 1);
  assert.match(html, /aria-pressed="true" aria-label="4 · OK \(click again to clear\)"[^]*?lucide-smile[^"]*text-ok/);
  assert.match(html, /value="juste"/);
  assert.match(html, /code&#x27;s verdict/);
  assert.match(html, /tabindex="0"/);
  assert.match(html, /Keys 1 to 5 grade the focused row/);
});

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
  assert.match(html, /disabled=""[^>]*title="Already shown in Chat A"[^>]*>Open in A</);
  assert.match(html, /title="Show this session in Chat B"[^>]*>Open in B</);
  assert.match(html, /aria-label="More for gemma-4-26b-a4b-3f9a"/);
  assert.doesNotMatch(html, EMOJI);
});
