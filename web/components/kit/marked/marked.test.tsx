/**
 * The marked text and field, rendered on the server: the person's words on their band in a `<mark>` said around its
 * words, the agent's in violet, removed words only while asked; the field a named textbox with its description.
 * English placeholder words: the kit names no product.
 */
import assert from "node:assert/strict";
import { test } from "node:test";
import { renderToStaticMarkup } from "react-dom/server";
import { MarkedEdit } from "./marked-edit";
import { MarkedText, pieces } from "./marked-text";
import { markedRuns } from "./runs";

const WORDS = { added: "added by you", end: "end", removed: "removed" };
const BASE = "Split the quotas by token or by service";
const VALUE = "Split the quotas between the tokens of one space";

test("the twin: the agent's words violet, the person's on the band, said around; removed words gone once saved", () => {
  const html = renderToStaticMarkup(<MarkedText base={BASE} value={VALUE} words={WORDS} lang="en" />);
  assert.match(html, /<span data-by="agent" class="text-ai">Split the quotas <\/span>/);
  assert.match(html, /<mark data-by="person" class="[^"]*bg-po-subtle[^"]*text-foreground[^"]*">/);
  assert.match(html, /<span class="sr-only">added by you <\/span>between the tokens of one space<span class="sr-only"> end<\/span><\/mark>/);
  assert.doesNotMatch(html, /by token or by service/);
  assert.doesNotMatch(html, /text-po[" ]/, "the person's words keep the text's ink, never the accent");
});

test("the twin shows removed words struck while an edit is open, and can leave the agent's words in the text's ink", () => {
  const open = renderToStaticMarkup(<MarkedText base={BASE} value={VALUE} words={WORDS} showDeleted />);
  assert.match(open, /<del data-by="deleted" class="[^"]*line-through[^"]*"><span class="sr-only">removed <\/span>by token or by service<\/del>/);
  const plain = renderToStaticMarkup(<MarkedText base={BASE} value={VALUE} words={WORDS} agentClassName="" />);
  assert.match(plain, /<span data-by="agent">Split the quotas <\/span>/);
});

test("the field: a named textbox, one line unless asked, its description from the word counts, the person's caret", () => {
  const html = renderToStaticMarkup(
    <MarkedEdit
      base={BASE}
      value={VALUE}
      onChange={() => {}}
      label="Need 2, written by the agent, editable"
      words={WORDS}
      describe={(c) => `${c.agent} words of the agent, ${c.person} added by you, ${c.deleted} removed`}
    />,
  );
  assert.match(html, /role="textbox"/);
  assert.match(html, /contentEditable="true"/);
  assert.match(html, /aria-label="Need 2, written by the agent, editable"/);
  assert.doesNotMatch(html, /aria-multiline/);
  assert.match(html, /caret-po/);
  assert.match(html, /focus-within:ring-po-line/);
  const id = /aria-describedby="([^"]+)"/.exec(html)?.[1];
  assert.ok(id);
  assert.match(html, new RegExp(`id="${id}" hidden="">3 words of the agent, 6 added by you, 5 removed<`));
  const long = renderToStaticMarkup(<MarkedEdit base="" value="" onChange={() => {}} label="x" words={WORDS} multiline invalid />);
  assert.match(long, /aria-multiline="true"/);
  assert.match(long, /aria-invalid="true"/);
});

test("a band and a strike start and end on a word: their edge spaces are drawn plain, the text unchanged", () => {
  const runs = markedRuns("when one reaches its quota", "when one reaches 80 % of its quota");
  assert.deepEqual(pieces(runs), [
    { by: "agent", text: "when one reaches ", edge: false },
    { by: "person", text: "80 % of", edge: false },
    { by: "person", text: " ", edge: true },
    { by: "agent", text: "its quota", edge: false },
  ]);
  assert.deepEqual(pieces(markedRuns("a b c", "a")), [
    { by: "agent", text: "a", edge: false },
    { by: "deleted", text: " ", edge: true },
    { by: "deleted", text: "b c", edge: false },
  ]);
  assert.deepEqual(pieces([{ by: "person", text: "  " }]), [{ by: "person", text: "  ", edge: true }]);
  const html = renderToStaticMarkup(<MarkedText base="when one reaches its quota" value="when one reaches 80 % of its quota" words={WORDS} />);
  assert.match(html, /80 % of<span class="sr-only"> end<\/span><\/mark><span> <\/span>/);
});
