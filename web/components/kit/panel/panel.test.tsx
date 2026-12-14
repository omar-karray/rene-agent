/**
 * The panel kit (components/kit/panel/), rendered on the server: where cited quotes are marked in a source text (found,
 * not found, overlapping, cut at a paragraph's edge), the quote mark's states, the evidence item (its number, its
 * quote's rule turning violet when linked, its writing border, a quote button only when the panel can scroll to the
 * words), the callout closed to its sentence, the tags' tones, the eight state marks (glyph, ink, words), and the kit
 * naming no product. The hover, the « Why? » toggle and the band's growth are the browser's (the lane's screenshots).
 */
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import { Flag } from "lucide-react";
import { renderToStaticMarkup } from "react-dom/server";
import { Callout } from "./callout";
import { EvidenceItem } from "./evidence-item";
import { Fold } from "./fold";
import { Quote } from "./quote";
import { QuoteMark } from "./quote-mark";
import { markRanges, piecesOf } from "./quote-ranges";
import { MARK_STATES, STATE_LOOK, StateMark } from "./state-mark";
import { TAG_TONE, TAG_TONES, Tag } from "./tag";

const render = (node: React.ReactNode) => renderToStaticMarkup(<>{node}</>);

/** The opening tag of the element carrying `marker`. */
function tag(html: string, marker: string): string {
  const at = html.indexOf(marker);
  assert.ok(at >= 0, `no ${marker}`);
  return html.slice(html.lastIndexOf("<", at), html.indexOf(">", at) + 1);
}

// ── Quote ranges ────────────────────────────────────────────────────────────────────────────────────

const TEXT = "Bonjour. Il nous faudrait un export CSV du planning. Et lier les tâches entre elles.";

test("each cited quote is marked at its first exact occurrence, in the text's order", () => {
  const ranges = markRanges(TEXT, [
    { item: 1, quote: "lier les tâches" },
    { item: 0, quote: " un export CSV " },
  ]);
  assert.deepEqual(
    ranges.map((r) => [TEXT.slice(r.start, r.end), r.item]),
    [
      ["un export CSV", 0],
      ["lier les tâches", 1],
    ],
  );
});

test("a quote not found, or empty, is simply not marked", () => {
  assert.deepEqual(markRanges(TEXT, [{ item: 0, quote: "un export PDF" }, { item: 1, quote: "  " }]), []);
});

test("overlapping quotes: the longer wins, the other item's mark is skipped", () => {
  const ranges = markRanges(TEXT, [
    { item: 0, quote: "export CSV" },
    { item: 1, quote: "un export CSV du planning" },
  ]);
  assert.deepEqual(ranges.map((r) => r.item), [1]);
});

test("a paragraph's pieces: plain and marked, a mark cut at the paragraph's edge", () => {
  const ranges = markRanges(TEXT, [{ item: 0, quote: "planning. Et lier" }]);
  const first = piecesOf(TEXT, 0, 52, ranges); // « Bonjour. … du planning. »
  assert.deepEqual(first.at(-1), { text: "planning.", item: 0 });
  assert.equal(first.map((p) => p.text).join(""), TEXT.slice(0, 52));
  const second = piecesOf(TEXT, 53, TEXT.length - 53, ranges);
  assert.deepEqual(second[0], { text: "Et lier", item: 0 });
  assert.equal(second.map((p) => p.text).join(""), TEXT.slice(53));
});

// ── Pieces ──────────────────────────────────────────────────────────────────────────────────────────

test("the quote mark: a <mark> of the band's class, linked and hidden as data", () => {
  const html = render(
    <QuoteMark item={2} linked>
      un export
    </QuoteMark>,
  );
  assert.match(html, /^<mark data-slot="quote-mark" data-item="2" data-linked="true" class="quote-mark">un export<\/mark>$/);
  assert.doesNotMatch(render(<QuoteMark item={0}>x</QuoteMark>), /data-linked|data-hidden/);
  assert.match(render(<QuoteMark item={0} hidden>x</QuoteMark>), /data-hidden="true"/);
});

test("the evidence item: its violet number, the statement, the quote on a neutral rule that turns violet when linked", () => {
  const html = render(<EvidenceItem n={2} statement="Lier les tâches" quote="« lier les tâches »" lang="fr" />);
  assert.match(tag(html, ">2<"), /bg-ai-muted.*text-ai/);
  assert.match(html, /<p class="text-sm leading-5 font-medium" lang="fr">Lier les tâches<\/p>/);
  assert.match(tag(html, "« lier"), /border-l-2 .*border-border/);
  const linked = render(<EvidenceItem n={2} statement="s" quote="« q »" linked />);
  assert.match(tag(linked, "« q »"), /border-ai\b/);
  assert.match(tag(linked, 'data-slot="evidence-item"'), /data-linked="true"/);
});

test("the evidence item's quote is a button only when the panel can scroll to it; a note stands in for no quote", () => {
  assert.doesNotMatch(render(<EvidenceItem n={1} statement="s" quote="« q »" />), /<button/);
  const button = render(<EvidenceItem n={1} statement="s" quote="« q »" onQuote={() => {}} quoteLabel="Voir" />);
  assert.match(tag(button, "« q »"), /^<button type="button" aria-label="Voir"/);
  assert.match(render(<EvidenceItem n={1} statement="s" quoteNote="Pas de citation" />), /Pas de citation/);
});

test("the evidence item being written has the agent's border", () => {
  assert.match(tag(render(<EvidenceItem n={1} statement="s" writing />), 'data-slot="evidence-item"'), /border-ai\/40/);
});

test("the evidence item without a number: one column, its source line first, then the statement", () => {
  const html = render(<EvidenceItem source={<span>FB-465 · E-mail</span>} statement="Le SSO SAML" quote="« le SSO »" />);
  assert.doesNotMatch(html, /bg-ai-muted/, "no number: no violet badge");
  assert.match(tag(html, 'data-slot="evidence-item"'), /grid-cols-1/);
  assert.ok(html.indexOf("FB-465") < html.indexOf("Le SSO SAML"), "the source before the statement");
  assert.match(tag(render(<EvidenceItem n={1} statement="s" />), 'data-slot="evidence-item"'), /grid-cols-\[18px/);
});

test("the callout's footer shows under its sentence, folded or not", () => {
  const html = render(
    <Callout icon={Flag} title="t" more="long" moreLabel="m" footer={<span>FB-895</span>}>
      Une phrase.
    </Callout>,
  );
  assert.ok(html.indexOf("Une phrase.") < html.indexOf("FB-895"));
});

test("the quote: the source's words on a neutral rule, never violet, its cite line under them", () => {
  const html = render(<Quote cite={<span>FB-797 · E-mail</span>} lang="fr">« on ne peut pas »</Quote>);
  assert.match(tag(html, 'data-slot="quote"'), /border-l-2 border-border/);
  assert.match(html, /<blockquote class="text-sm leading-5" lang="fr">« on ne peut pas »<\/blockquote>/);
  assert.match(html, /<figcaption[^>]*>.*FB-797/);
  assert.doesNotMatch(html, /text-ai|border-ai/);
});

test("the fold: closed, its label and summary, not its content", () => {
  const html = render(<Fold label="Détails" summary="2 modifications">Le contenu</Fold>);
  assert.match(tag(html, "aria-expanded"), /aria-expanded="false"/);
  assert.match(html, /Détails/);
  assert.match(html, /2 modifications/);
  assert.doesNotMatch(html, /Le contenu/);
  const open = render(<Fold label="Détails" summary="2 modifications" defaultOpen>Le contenu</Fold>);
  assert.match(open, /Le contenu/);
  assert.doesNotMatch(open, /2 modifications/, "open: the summary gives way to the content");
});

test("the callout: its tone's box and ink, its sentence, closed with « Why? »", () => {
  const html = render(
    <Callout icon={Flag} title="Signalé" more="Le texte long." moreLabel="Pourquoi ?" lessLabel="Moins">
      Une phrase.
    </Callout>,
  );
  assert.match(tag(html, 'data-slot="callout"'), /role="note".*border-warn-line bg-warn-subtle/);
  assert.match(html, /text-warn[^>]*>.*Signalé/);
  assert.match(html, /Une phrase\./);
  assert.doesNotMatch(html, /Le texte long/, "folded: the long text waits behind « Pourquoi ? »");
  assert.match(tag(html, "aria-expanded"), /aria-expanded="false"/);
  assert.match(render(<Callout icon={Flag} title="t" more="Le texte long." moreLabel="m" defaultOpen>s</Callout>), /Le texte long/);
});

test("the tags: four tones, the neutral one bordered and firm", () => {
  assert.deepEqual(TAG_TONES, ["neutral", "muted", "attention", "ai"]);
  assert.match(TAG_TONE.neutral, /border-border.*text-foreground/);
  for (const tone of TAG_TONES) {
    assert.ok(tag(render(<Tag tone={tone}>x</Tag>), 'data-slot="tag"').includes(TAG_TONE[tone]), tone);
  }
});

test("the state marks: eight states, one glyph and ink each, only done and live in the agent's violet", () => {
  assert.deepEqual(MARK_STATES, ["unread", "to_decide", "partial", "done", "out", "claimed", "live", "failed"]);
  for (const state of MARK_STATES) {
    const html = render(<StateMark state={state} label={`label ${state}`} />);
    assert.match(tag(html, 'data-slot="state-mark"'), new RegExp(`data-state="${state}"`));
    assert.match(html, new RegExp(`label ${state}`));
    assert.equal(STATE_LOOK[state].glyphInk === "text-ai", state === "done" || state === "live", state);
  }
  assert.match(render(<StateMark state="unread" label="x" />), /text-info/);
  assert.match(render(<StateMark state="failed" label="x" />), /text-bad/);
  assert.match(render(<StateMark state="live" label="x" />), /data-motion="working"/, "live: the agent's mark waves");
  assert.match(render(<StateMark state="done" label="x" />), /data-motion="rest"/);
});

test("a state mark with its words hidden keeps them for screen readers and as its tooltip", () => {
  const html = render(<StateMark state="partial" label="Partiel" labelHidden size={12} />);
  assert.match(html, /title="Partiel"/);
  assert.match(html, /<span class="min-w-0 sr-only">Partiel<\/span>/);
});

test("the panel kit names no product and reads no product dictionary", () => {
  for (const name of readdirSync(import.meta.dirname).filter((n) => !n.endsWith(".test.tsx"))) {
    const text = readFileSync(join(import.meta.dirname, name), "utf8");
    assert.doesNotMatch(text, /René|Rene\b|Cadenza|@\/components\/locale|lib\/i18n/, name);
  }
});

test("the evidence item's own controls sit at the statement's end, shown on hover and focus; a block takes its place", () => {
  const html = render(<EvidenceItem n={1} statement="Lier les tâches" actions={<button type="button">⋯</button>} lang="fr" />);
  assert.match(tag(html, 'data-slot="evidence-actions"'), /opacity-0 .*group-hover\/evidence:opacity-100 .*group-has-\[:focus-visible\]\/evidence:opacity-100/);
  assert.ok(html.indexOf("Lier les tâches") < html.indexOf("⋯"), "the controls after the words");
  const editing = render(<EvidenceItem n={1} statement="Lier les tâches" statementBlock={<textarea defaultValue="x" />} />);
  assert.doesNotMatch(editing, /Lier les tâches/);
  assert.match(editing, /<textarea/);
  assert.match(render(<EvidenceItem n={1} statement="s" />), /<p class="text-sm leading-5 font-medium">s<\/p>/, "no controls: as before");
});
