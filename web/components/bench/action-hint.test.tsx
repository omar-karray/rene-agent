// The bench's one hint (action-hint.tsx): the app's tooltip, its words and key, a disabled action's reason; no title=.
import assert from "node:assert/strict";
import { test } from "node:test";
import { renderToStaticMarkup } from "react-dom/server";
import { Button } from "@/components/ui/button";
import { TooltipProvider } from "@/components/ui/tooltip";
import { ActionHint, HintBody } from "./action-hint";

const render = (node: React.ReactNode) => renderToStaticMarkup(<TooltipProvider>{node}</TooltipProvider>);

test("the hint's body: its words, then its key in a kbd slot (the tooltip's has-data-[slot=kbd] styling)", () => {
  const html = renderToStaticMarkup(<HintBody hint="Close the question's panel" keys="Esc" />);
  assert.match(html, /^<span>Close the question&#x27;s panel<\/span><kbd data-slot="kbd"[^>]*>Esc<\/kbd>$/);
  assert.doesNotMatch(renderToStaticMarkup(<HintBody hint="Copy the id" />), /<kbd/);
});

test("a disabled action says why instead of what it does, on a span that keeps the hint (a disabled button gets no pointer)", () => {
  const body = renderToStaticMarkup(<HintBody hint="Ask q01 in Chat A" why="Read-only: a reviewer looks, never acts" />);
  assert.match(body, /<span>Read-only: a reviewer looks, never acts<\/span>/);
  assert.doesNotMatch(body, /Ask q01/);

  const html = render(
    <ActionHint hint="Ask q01 in Chat A" why="Read-only: a reviewer looks, never acts" wrap>
      <Button aria-label="Ask q01" disabled>
        ▶
      </Button>
    </ActionHint>,
  );
  assert.match(html, /^<span class="inline-flex" data-state="closed" data-slot="tooltip-trigger" data-hint="Read-only: a reviewer looks, never acts"><button/);
  assert.match(html, /aria-label="Ask q01"/, "the icon button keeps its accessible label");
  assert.match(html, /disabled=""/);
  assert.doesNotMatch(html, /title=/);
});

test("an enabled action carries the tooltip on the control itself; no hint, no tooltip", () => {
  const html = render(
    <ActionHint hint="Show both chats">
      <button type="button">Both</button>
    </ActionHint>,
  );
  assert.match(html, /^<button type="button" data-state="closed" data-slot="tooltip-trigger" data-hint="Show both chats">Both<\/button>$/);
  assert.equal(render(<ActionHint hint={undefined}><button type="button">Both</button></ActionHint>), '<button type="button">Both</button>');
});
