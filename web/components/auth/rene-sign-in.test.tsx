/**
 * René's sign-in draws René's main intro (`intro-relay`, the owner's sealed set, 2026-12-12) in the auth kit's brand
 * slot: the eight beside the name, the name and the violet line in the intro's steps; the screen's layout is the
 * kit's, unchanged. Rendered on the server, as the first paint.
 */
import assert from "node:assert/strict";
import { test } from "node:test";
import { renderToStaticMarkup } from "react-dom/server";
import { fr } from "@/lib/i18n/fr";
import { ReneSignIn, SIGN_IN_MARK_PX } from "./rene-sign-in";

test("the sign-in renders René's hero: the eight playing the relay intro before the name, the words in its steps", () => {
  const html = renderToStaticMarkup(<ReneSignIn view="ready" returnTo={null} rd={null} />);
  const wordmark = html.slice(html.indexOf("data-wordmark"));
  const svg = wordmark.slice(wordmark.indexOf("<svg"), wordmark.indexOf(">", wordmark.indexOf("<svg")) + 1);
  assert.match(svg, /class="[^"]*\brene-intro rene-in-relay\b/);
  assert.match(svg, /data-shape="eight"/);
  assert.match(svg, new RegExp(`width="${SIGN_IN_MARK_PX}" height="${SIGN_IN_MARK_PX}"`));
  assert.match(svg, /aria-hidden="true"/);
  assert.ok(wordmark.indexOf("<svg") < wordmark.indexOf("<h1"), "the mark before the name, on its line");
  assert.match(wordmark, /<h1 class="[^"]*\brene-in-name\b[^"]*">René<\/h1>/);
  assert.match(wordmark, new RegExp(`<p class="[^"]*\\btext-ai rene-in-line\\b[^"]*">${fr.auth.tagline}</p>`));
  assert.doesNotMatch(html, /lucide-sparkles/, "the round-1 Sparkles is gone");
  assert.equal(SIGN_IN_MARK_PX >= 64 && SIGN_IN_MARK_PX <= 96, true, "the spec's intro sizes");
});
