/**
 * The person's mark, rendered on the server: named for screen readers, its tooltip saying who, in the person's colour
 * (never the agent's violet), and the chip carrying its word on the person's band.
 */
import assert from "node:assert/strict";
import { test } from "node:test";
import { renderToStaticMarkup } from "react-dom/server";
import { PersonChip, PersonMark } from "./person-mark";

test("the mark is a named image, its tooltip says who, in the person's colour", () => {
  const html = renderToStaticMarkup(<PersonMark label="Renommé par vous" size={12} />);
  assert.match(html, /role="img"/);
  assert.match(html, /aria-label="Renommé par vous"/);
  assert.match(html, /title="Renommé par vous"/);
  assert.match(html, /text-po/);
  assert.doesNotMatch(html, /text-ai|--ai/);
  assert.match(html, /width:12px/);
});

test("the chip carries its word and its tooltip on the person's band and ring, never violet", () => {
  const html = renderToStaticMarkup(<PersonChip word="Vous" title="Modifié par vous" />);
  assert.match(html, />Vous</);
  assert.match(html, /title="Modifié par vous"/);
  assert.match(html, /bg-po-subtle/);
  assert.match(html, /ring-po-line/);
  assert.doesNotMatch(html, /text-ai|bg-ai/);
});
