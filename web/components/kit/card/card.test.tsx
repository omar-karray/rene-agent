/**
 * The card kit (components/kit/card/), rendered on the server: the frame's three looks with their head band and an
 * optional footer band, the note, the action row (XS, no icons, one primary, the described menu behind its button),
 * the step bar (dots, words, controls as words or icons with their names), the voice rule, and the kit naming no
 * product. Opening the menu and the tooltips are Radix's, checked in the browser (the lane's screenshots).
 */
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import { Ban, Clock, Pause, Play, SkipForward } from "lucide-react";
import { renderToStaticMarkup } from "react-dom/server";
import { TooltipProvider } from "@/components/ui/tooltip";
import { ActionRow, MenuActionItem, splitActions } from "./action-row";
import { CARD_LOOK, CARD_LOOKS, CardFrame } from "./card-frame";
import { Note } from "./note";
import { MAX_DOTS, StepBar } from "./step-bar";
import { VOICE_RULE, VoiceRule } from "./voice-rule";

const render = (node: React.ReactNode) => renderToStaticMarkup(<TooltipProvider>{node}</TooltipProvider>);
const noop = () => {};

/** The opening tag of the element carrying `marker`. */
function tag(html: string, marker: string): string {
  const at = html.indexOf(marker);
  assert.ok(at >= 0, `no ${marker}`);
  return html.slice(html.lastIndexOf("<", at), html.indexOf(">", at) + 1);
}

test("three looks, each with its head on a band and the body under a hairline", () => {
  assert.deepEqual(CARD_LOOKS, ["raised", "tinted", "outline"]);
  assert.match(CARD_LOOK.raised.frame, /\bbg-popover\b.*\bshadow-sm\b/);
  assert.match(CARD_LOOK.tinted.frame, /\bbg-ai-muted\b/);
  assert.match(CARD_LOOK.outline.frame, /\bbg-background\b/);
  assert.doesNotMatch(CARD_LOOK.outline.frame, /shadow/);
  for (const look of CARD_LOOKS) {
    const html = render(
      <CardFrame look={look} head={<h3>Title</h3>}>
        <p>Body</p>
      </CardFrame>,
    );
    const head = tag(html, 'data-slot="card-head"');
    assert.match(tag(html, 'data-slot="card-frame"'), new RegExp(`data-look="${look}"`));
    assert.ok(head.includes(CARD_LOOK[look].band) && head.includes("border-b"), `${look}: its head on a band`);
    assert.match(tag(html, 'data-slot="card-body"'), /flex-col gap-3 p-3/);
    assert.doesNotMatch(html, /card-foot/, `${look}: no footer unless given`);
  }
});

test("a card with an empty body is its head alone: the body hides, the head drops its line (René logic 2)", () => {
  const html = render(<CardFrame look="outline" head="Head">{false}</CardFrame>);
  assert.match(tag(html, 'data-slot="card-body"'), /empty:hidden/);
  assert.match(tag(html, 'data-slot="card-head"'), /\[&amp;:has\(\+:empty\)\]:border-b-0/);
});

test("a footer band at the bottom, on the head's fill, when the card has one", () => {
  const html = render(
    <CardFrame look="outline" head="Head" footer={<span>steps</span>}>
      Body
    </CardFrame>,
  );
  const foot = tag(html, 'data-slot="card-foot"');
  assert.ok(foot.includes(CARD_LOOK.outline.band) && foot.includes("border-t"));
  assert.ok(html.indexOf("card-body") < html.indexOf("card-foot"), "the footer is last");
});

test("the note: the info icon in the info tone, the words muted at 12/16, no box", () => {
  const html = render(<Note>Nothing changes without your decision.</Note>);
  const p = tag(html, 'data-slot="note"');
  assert.match(p, /text-xs leading-4 text-muted-foreground/);
  assert.doesNotMatch(p, /\bborder\b|\bbg-|rounded/);
  assert.match(html, /<svg[^>]*class="[^"]*text-info[^"]*"/);
  assert.match(html, /aria-hidden="true"/);
  assert.match(render(<Note align="start">A long note</Note>), /items-start/);
});

test("the action row: XS buttons with no icons, one primary, a menu button with its chevron", () => {
  const html = render(
    <ActionRow
      actions={[
        { id: "ok", label: "Approve", tone: "primary", onSelect: noop },
        { id: "edit", label: "Edit", onSelect: noop },
      ]}
      menu={{
        label: "More choices",
        items: [
          { id: "later", label: "Later", description: "Sets the item aside.", icon: Clock, onSelect: noop },
          { id: "drop", label: "No follow-up", description: "Closes the item.", icon: Ban, onSelect: noop },
        ],
      }}
    />,
  );
  const buttons = [...html.matchAll(/<button[^>]*>(.*?)<\/button>/g)];
  assert.equal(buttons.length, 3, "three controls");
  assert.ok(buttons.every((b) => /data-size="xs"/.test(b[0])), "all XS");
  assert.equal(buttons.filter((b) => /data-variant="default"/.test(b[0])).length, 1, "one primary");
  assert.match(buttons[0][0], /data-variant="default"[^>]*>Approve/);
  assert.match(buttons[1][0], /data-variant="outline"/);
  assert.ok(!/<svg/.test(buttons[0][1]) && !/<svg/.test(buttons[1][1]), "no icon on an answer");
  assert.match(buttons[2][0], /aria-haspopup="menu"/);
  assert.match(buttons[2][1], /More choices<svg[^>]*data-icon="inline-end"/);
});

test("disabled holds every control, the menu button too; no items, no menu", () => {
  const html = render(
    <ActionRow
      disabled
      actions={[{ id: "ok", label: "Approve", tone: "primary", onSelect: noop }]}
      menu={{ label: "More", items: [{ id: "x", label: "X", description: "x", onSelect: noop }] }}
    />,
  );
  assert.equal([...html.matchAll(/<button[^>]*disabled=""/g)].length, 2);
  assert.doesNotMatch(render(<ActionRow actions={[]} menu={{ label: "More", items: [] }} />), /More/);
});

test("a described menu item: its icon on the title's line, the title, its line muted under it; a danger one in red", () => {
  // An item outside its menu renders nothing on the server (Radix's collection): the markup is checked in the browser;
  // here its pieces are the component's own, so the test reads the source's contract.
  const source = readFileSync(join(import.meta.dirname, "action-row.tsx"), "utf8");
  assert.match(source, /className=\{cn\("items-start", item\.danger && "text-destructive /);  // « Supprimer »: red
  assert.match(source, /mt-0\.5 size-4/);
  assert.match(source, /line-clamp-2 text-\[11px\] leading-snug text-muted-foreground/);
  assert.equal(typeof MenuActionItem, "function");
});

test("splitActions: all visible up to three, else two and the rest in the menu", () => {
  assert.deepEqual(splitActions(["a", "b", "c"]), { visible: ["a", "b", "c"], menu: [] });
  assert.deepEqual(splitActions(["a", "b", "c", "d", "e"]), { visible: ["a", "b"], menu: ["c", "d", "e"] });
  assert.deepEqual(splitActions(["a", "b"], 1), { visible: [], menu: ["a", "b"] });
});

const CONTROLS = [
  { id: "skip", label: "Skip", hint: "Skip to the next item.", icon: SkipForward, onPress: noop },
  { id: "stop", label: "Stop", hint: "Stop the session.", icon: Pause, onPress: noop },
];

test("the step bar: dots done, current and to come, the words, the controls on the right with their words", () => {
  const html = render(
    <StepBar
      labels="words"
      position={{ current: 2, total: 4 }}
      progress="Item 2 of 4"
      item={<code>ITEM-12</code>}
      step="Proposal 1 of 2"
      controls={CONTROLS}
    />,
  );
  assert.deepEqual(
    [...html.matchAll(/data-state="(done|current|next)"/g)].map((m) => m[1]),
    ["done", "current", "next", "next"],
  );
  assert.match(html, /aria-hidden="true" data-slot="step-dots"/);
  assert.match(html, /Item 2 of 4<\/span><code>ITEM-12<\/code><span class="tabular-nums">· Proposal 1 of 2/);
  assert.match(html, /<span class="ml-auto flex items-center gap-0.5">/);
  const skip = [...html.matchAll(/<button[^>]*>.*?<\/button>/g)].map((m) => m[0]).find((b) => b.includes("Skip</button>"));
  assert.ok(skip, "Skip, with its word");
  assert.match(skip, /data-variant="ghost" data-size="xs"/);
  assert.doesNotMatch(skip, /aria-label/);
});

test("by default, in a footer as under a card, the controls are icons alone, named by their aria-label", () => {
  for (const placement of ["footer", "below"] as const) {
    const html = render(<StepBar placement={placement} controls={CONTROLS} />);
    const buttons = [...html.matchAll(/<button[^>]*>.*?<\/button>/g)].map((m) => m[0]);
    assert.equal(buttons.length, 2);
    assert.ok(buttons.every((b) => /data-variant="ghost" data-size="icon-xs"/.test(b)), `${placement}: icon-xs ghost`);
    assert.match(buttons[0], /aria-label="Skip"/);
    assert.match(buttons[1], /aria-label="Stop"/);
    assert.ok(buttons.every((b) => !/>(Skip|Stop)</.test(b)), `${placement}: no word beside the icon`);
  }
});

test("icons only: each control named by its aria-label; a loud control keeps its word and the inverted look", () => {
  const html = render(
    <StepBar
      labels="icons"
      controls={[...CONTROLS, { id: "resume", label: "Resume", hint: "Resume.", icon: Play, onPress: noop, loud: true }]}
    />,
  );
  assert.match(html, /data-size="icon-xs"[^>]*aria-label="Skip"/);
  assert.match(html, /data-size="icon-xs"[^>]*aria-label="Stop"/);
  assert.match(html, /data-variant="default" data-size="xs"[^>]*>.*?Resume<\/button>/);
});

test("above MAX_DOTS the dots go, the words stay; placement and disabled", () => {
  const many = render(<StepBar position={{ current: 3, total: MAX_DOTS + 1 }} progress="Item 3 of 9" />);
  assert.doesNotMatch(many, /step-dots/);
  assert.match(many, /Item 3 of 9/);
  assert.match(render(<StepBar placement="footer" />), /data-placement="footer"/);
  assert.equal([...render(<StepBar disabled controls={CONTROLS} />).matchAll(/disabled=""/g)].length, 2);
});

test("the voice rule: the violet left rule, neutral ink", () => {
  const html = render(<VoiceRule>Done: the item joins ITEM-12.</VoiceRule>);
  assert.match(html, new RegExp(`class="${VOICE_RULE}"`));
  assert.match(VOICE_RULE, /border-l-2 border-ai\/40 pl-3/);
  assert.doesNotMatch(html, /text-ai\b/);
});

test("the card kit names no product and reads no product dictionary", () => {
  for (const name of readdirSync(import.meta.dirname).filter((n) => !n.endsWith(".test.tsx"))) {
    const text = readFileSync(join(import.meta.dirname, name), "utf8");
    assert.doesNotMatch(text, /René|Rene\b|Cadenza|@\/components\/locale|lib\/i18n/, name);
  }
});
