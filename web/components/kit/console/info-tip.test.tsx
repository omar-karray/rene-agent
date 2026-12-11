// The console's info tip (info-tip.tsx): on the theme's popover tokens (light in light mode, dark in dark mode, as
// René's object cards), a title, a body, a key/value list, a key. A closed tip draws nothing on the server: the
// card's inside is drawn alone here; hover, focus, Escape and blur are Radix's tooltip, checked in the browser
// (`scratchpad/b9/tipcheck.mjs`, round 9's report).
import assert from "node:assert/strict";
import { test } from "node:test";
import { renderToStaticMarkup } from "react-dom/server";
import { TooltipProvider } from "@/components/ui/tooltip";
import { hasInfo, INFO_SURFACE, InfoTip, InfoTipBody } from "./info-tip";

const render = (node: React.ReactNode) => renderToStaticMarkup(<TooltipProvider>{node}</TooltipProvider>);

test("the card is on the popover tokens, never the inverted bubble", () => {
  assert.match(INFO_SURFACE, /\bbg-popover\b/);
  assert.match(INFO_SURFACE, /\btext-popover-foreground\b/);
  assert.match(INFO_SURFACE, /\bborder\b/);
  assert.doesNotMatch(INFO_SURFACE, /bg-foreground|text-background/);
});

test("a title, then the body in muted words, then the key/value list (a dl), the key as a kbd beside the title", () => {
  const html = renderToStaticMarkup(
    <InfoTipBody
      title="gemma-4-26b-a4b-5f02"
      body="The session's model, fixed when it was made."
      items={[
        { label: "Model", value: "local · google/gemma-4", mono: true },
        { label: "Answers", value: "36" },
      ]}
      keys="Esc"
    />,
  );
  assert.match(html, /^<p class="flex items-center gap-2 font-medium text-foreground"><span class="min-w-0">gemma-4-26b-a4b-5f02<\/span><kbd data-slot="kbd"/);
  assert.match(html, /<p class="flex items-start gap-2 text-muted-foreground"><span class="min-w-0 break-words">The session&#x27;s model/);
  assert.match(html, /<dl class="grid[^"]*"><div class="contents"><dt[^>]*>Model<\/dt><dd class="[^"]*font-mono[^"]*">local · google\/gemma-4<\/dd><\/div><div class="contents"><dt[^>]*>Answers<\/dt><dd[^>]*>36<\/dd>/);
});

test("a body alone wraps (never cut), its key at the line's end", () => {
  const html = renderToStaticMarkup(<InfoTipBody body="A long hint that wraps on as many lines as it needs" keys="1–5" />);
  assert.match(html, /break-words/);
  assert.doesNotMatch(html, /truncate|line-clamp/);
  assert.match(html, /<\/span><kbd data-slot="kbd"[^>]*>1–5<\/kbd><\/p>$/);
});

test("the trigger is the child as is, closed, carrying its words for tests; nothing to show, no tip at all", () => {
  const html = render(
    <InfoTip body="Chat A's session: its model on hover" hintText="Chat A's session: its model on hover">
      <button type="button">Chat A</button>
    </InfoTip>,
  );
  assert.equal(html, '<button type="button" data-state="closed" data-hint="Chat A&#x27;s session: its model on hover">Chat A</button>');
  assert.equal(render(<InfoTip><span>plain</span></InfoTip>), "<span>plain</span>");
  assert.equal(hasInfo({}), false);
  assert.equal(hasInfo({ items: [] }), false);
  assert.equal(hasInfo({ items: [{ label: "a", value: "b" }] }), true);
});

test("a disabled control keeps its tip in a span", () => {
  const html = render(
    <InfoTip body="Pick a session in chat B first" wrap>
      <button type="button" disabled>
        Both
      </button>
    </InfoTip>,
  );
  assert.match(html, /^<span class="inline-flex" data-state="closed"><button type="button" disabled="">Both<\/button><\/span>$/);
});
