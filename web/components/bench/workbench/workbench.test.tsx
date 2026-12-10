/**
 * The workbench on fake data (the bench's generic part, ADR-120): one session in chat A, its model in the header and
 * no switch for it, no score or compare view, the questions rail with a dot per pane, and a graded row (five emojis
 * from the API's scale, the comment, code's verdict beside them); grading off for a reviewer and for a turn never
 * answered, each saying why. No network: the queries are seeded, and nothing fetches during a static render.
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
import { Workbench } from "./workbench";

const DETAIL = detail();
const VERSION = DETAIL.questions.map((q) => `${q.latest?.answer_id}:${q.latest?.status}:${q.pending}`).join(";");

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

const bench = () => <Workbench setId={SET_ID} fresh={false} />;

test("chat A shows the set's latest session, its name and its model, with no model switch", () => {
  const html = render(bench());
  assert.match(html, /gemma-4-26b-a4b-3f9a/);
  assert.match(html, /google\/gemma-4-26b-a4b/);
  assert.doesNotMatch(html, /aria-label="[^"]*(tool set|model)[^"]*"[^>]*role="combobox"|>Tool set</i);
  assert.match(html, /tool set v2, prompt v18/);
});

test("the workbench has no score, compare or history view: Results holds them", () => {
  const html = render(bench());
  assert.doesNotMatch(html, />Score</);
  assert.doesNotMatch(html, />Compare</);
  assert.doesNotMatch(html, /versus/i);
  assert.doesNotMatch(html, />History</);
});

test("the questions rail lists the set's questions", () => {
  const html = render(bench());
  assert.match(html, /Combien de retours au thème 72 \?/);
  assert.match(html, /Et le 73 \?/);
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

test("a graded row: five emojis from the API's scale, the current one pressed, the comment, the verdict beside", () => {
  const html = render(graded());
  for (const g of SCALE) assert.ok(html.includes(g.emoji), `the scale's ${g.emoji}`);
  assert.equal((html.match(/aria-pressed="true"/g) ?? []).length, 1);
  assert.match(html, /click again to clear/);
  assert.match(html, /value="juste"/);
  assert.match(html, /code&#x27;s verdict/);
  assert.match(html, /tabindex="0"/);
});

test("grading is off for a reviewer and for a turn never answered, and says why", () => {
  const reviewer = render(graded(), false);
  assert.ok(reviewer.includes(READ_ONLY_TITLE.replaceAll("'", "&#x27;")) || reviewer.includes(READ_ONLY_TITLE));
  assert.match(reviewer, /disabled=""/);
  const missed = render(graded({ notAnswered: true }));
  assert.match(missed, /Not answered \(the turn never got its chance\)/);
  assert.match(missed, /disabled=""/);
});
