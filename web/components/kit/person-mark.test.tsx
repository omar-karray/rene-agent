/**
 * The person's mark, rendered on the server: named for screen readers, its tooltip saying who, neutral ink (never the
 * agent's violet), and the chip carrying its word.
 */
import assert from "node:assert/strict";
import { test } from "node:test";
import { renderToStaticMarkup } from "react-dom/server";
import { PersonChip, PersonMark } from "./person-mark";

test("the mark is a named image, its tooltip says who, in neutral ink", () => {
  const html = renderToStaticMarkup(<PersonMark label="Renommé par vous" size={12} />);
  assert.match(html, /role="img"/);
  assert.match(html, /aria-label="Renommé par vous"/);
  assert.match(html, /title="Renommé par vous"/);
  assert.match(html, /text-muted-foreground/);
  assert.doesNotMatch(html, /text-ai|--ai/);
  assert.match(html, /width:12px/);
});

test("the chip carries its word and its tooltip, never violet", () => {
  const html = renderToStaticMarkup(<PersonChip word="Vous" title="Modifié par vous" />);
  assert.match(html, />Vous</);
  assert.match(html, /title="Modifié par vous"/);
  assert.doesNotMatch(html, /text-ai|bg-ai/);
});
