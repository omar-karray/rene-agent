// The bench's one hint (action-hint.tsx, the kit's): the kit's info tip, its words and key, a disabled action's reason;
// no title=.
import assert from "node:assert/strict";
import { test } from "node:test";
import { renderToStaticMarkup } from "react-dom/server";
import { Button } from "@/components/ui/button";
import { TooltipProvider } from "@/components/ui/tooltip";
import { ActionHint, HintBody } from "./action-hint";

const render = (node: React.ReactNode) => renderToStaticMarkup(<TooltipProvider>{node}</TooltipProvider>);

test("the hint's body: its words, then its key as a kbd at the end of the line", () => {
  const html = renderToStaticMarkup(<HintBody hint="Close the question's panel" keys="Esc" />);
  assert.match(html, /^<p class="flex items-start gap-2"><span class="min-w-0 break-words">Close the question&#x27;s panel<\/span><kbd data-slot="kbd"[^>]*>Esc<\/kbd><\/p>$/);
  assert.doesNotMatch(renderToStaticMarkup(<HintBody hint="Copy the id" />), /<kbd/);
});

test("a disabled action says why instead of what it does, on a span that keeps the hint (a disabled button gets no pointer)", () => {
  const body = renderToStaticMarkup(<HintBody hint="Ask q01 in Chat A" why="Read-only: a reviewer looks, never acts" />);
  assert.match(body, />Read-only: a reviewer looks, never acts</);
  assert.doesNotMatch(body, /Ask q01/);

  const html = render(
    <ActionHint hint="Ask q01 in Chat A" why="Read-only: a reviewer looks, never acts" wrap>
      <Button aria-label="Ask q01" disabled>
        ▶
      </Button>
    </ActionHint>,
  );
  assert.match(html, /^<span class="inline-flex" data-state="closed" data-hint="Read-only: a reviewer looks, never acts"><button/);
  assert.match(html, /aria-label="Ask q01"/, "the icon button keeps its accessible label");
  assert.match(html, /disabled=""/);
  assert.doesNotMatch(html, /title=/);
});

test("an enabled action carries the tip on the control itself; no hint, no tip", () => {
  const html = render(
    <ActionHint hint="Show both chats">
      <button type="button">Both</button>
    </ActionHint>,
  );
  assert.match(html, /^<button type="button" data-state="closed" data-hint="Show both chats">Both<\/button>$/);
  assert.equal(render(<ActionHint hint={undefined}><button type="button">Both</button></ActionHint>), '<button type="button">Both</button>');
});
