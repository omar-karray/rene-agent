/**
 * The marked text's word diff (runs.ts): who wrote which words, computed by code. Placeholder sentences, no product
 * words: the kit names no product.
 */
import assert from "node:assert/strict";
import { test } from "node:test";
import { markedRuns, shownText, tokens, wordCounts, type Run } from "./runs";

const BASE = "Split the quotas by token or by service";

/** Both texts rebuild from the runs, whatever the edit. */
function assertRebuilds(base: string, value: string): Run[] {
  const runs = markedRuns(base, value);
  assert.equal(shownText(runs), value, "the shown runs give the edited text");
  const original = runs
    .filter((r) => r.by !== "person")
    .map((r) => r.text)
    .join("");
  assert.equal(original, base, "the agent's runs, deleted ones included, give the base");
  for (let i = 1; i < runs.length; i++) assert.notEqual(runs[i].by, runs[i - 1].by, "neighbours are merged");
  assert.ok(runs.every((r) => r.text !== ""), "no empty run");
  return runs;
}

test("no edit: the agent's words, one run; an empty text: no run", () => {
  assert.deepEqual(markedRuns(BASE, BASE), [{ by: "agent", text: BASE }]);
  assert.deepEqual(markedRuns("", ""), []);
});

test("words added at the end land in one person run", () => {
  assert.deepEqual(assertRebuilds("Split the quotas by token", "Split the quotas by token, by service or by client project"), [
    { by: "agent", text: "Split the quotas by token" },
    { by: "person", text: ", by service or by client project" },
  ]);
});

test("words replaced: the agent's struck first, then the person's, the shared space kept", () => {
  assert.deepEqual(assertRebuilds(BASE, "Split the quotas between the tokens of one space"), [
    { by: "agent", text: "Split the quotas " },
    { by: "deleted", text: "by token or by service" },
    { by: "person", text: "between the tokens of one space" },
  ]);
});

test("words removed at the end: one deleted run, nothing of the person's", () => {
  assert.deepEqual(assertRebuilds(BASE, "Split the quotas by token"), [
    { by: "agent", text: "Split the quotas by token" },
    { by: "deleted", text: " or by service" },
  ]);
});

test("a word inserted in the middle keeps the agent's words around it", () => {
  assert.deepEqual(assertRebuilds("Manage usage quotas per integration", "Manage usage quotas per token and per integration"), [
    { by: "agent", text: "Manage usage quotas per " },
    { by: "person", text: "token and per " },
    { by: "agent", text: "integration" },
  ]);
});

test("two separate edits stay two, the kept words between them the agent's", () => {
  const runs = assertRebuilds(
    "Given a space with three tokens, when one reaches its quota, then the admin is warned",
    "Given a space with three tokens, when one reaches 80 % of its quota, then the admin gets an e-mail",
  );
  assert.deepEqual(runs, [
    { by: "agent", text: "Given a space with three tokens, when one reaches " },
    { by: "person", text: "80 % of " },
    { by: "agent", text: "its quota, then the admin " },
    { by: "deleted", text: "is warned" },
    { by: "person", text: "gets an e-mail" },
  ]);
});

test("a space or a mark alone between two changes joins them: no chopped runs", () => {
  assert.deepEqual(assertRebuilds("one two three", "uno, dos three"), [
    { by: "deleted", text: "one two" },
    { by: "person", text: "uno, dos" },
    { by: "agent", text: " three" },
  ]);
});

test("a short kept word between two longer rewrites reads as rewritten", () => {
  const runs = assertRebuilds("alpha beta by gamma delta", "omega sigma by kappa lambda");
  assert.deepEqual(runs, [
    { by: "deleted", text: "alpha beta by gamma delta" },
    { by: "person", text: "omega sigma by kappa lambda" },
  ]);
});

test("an empty base: every word is the person's; an empty value: every word struck", () => {
  assert.deepEqual(assertRebuilds("", "Brand new words"), [{ by: "person", text: "Brand new words" }]);
  assert.deepEqual(assertRebuilds("Old words", ""), [{ by: "deleted", text: "Old words" }]);
});

test("accents, apostrophes, hyphens and lines survive the round trip", () => {
  assertRebuilds("Répartition des quotas d'usage par jeton", "Répartition des quotas d’usage, par jeton et par e-mail");
  assertRebuilds("first line\nsecond line", "first line\nsecond line, longer\nthird");
  assertRebuilds("  spaced   out  ", "spaced out");
});

test("a long text past the fine diff's size still rebuilds exactly, as one change", () => {
  const long = Array.from({ length: 1500 }, (_, i) => `w${i}`).join(" ");
  const other = Array.from({ length: 1500 }, (_, i) => `v${i}`).join(" ");
  const runs = assertRebuilds(long, other);
  assert.deepEqual(
    runs.map((r) => r.by),
    ["deleted", "person"],
  );
});

test("tokens keep words whole (inner apostrophe and hyphen), spaces and marks apart", () => {
  assert.deepEqual(tokens("l'admin reçoit un e-mail, 80 %"), ["l'admin", " ", "reçoit", " ", "un", " ", "e-mail", ",", " ", "80", " ", "%"]);
});

test("word counts per writer: marks and spaces are no words", () => {
  const runs = markedRuns(BASE, "Split the quotas between the tokens of one space");
  assert.deepEqual(wordCounts(runs), { agent: 3, deleted: 5, person: 6 });
  assert.deepEqual(wordCounts(markedRuns("a b", "a b, !")), { agent: 2, deleted: 0, person: 0 });
});

test("random edits (seeded): both texts always rebuild from the runs", () => {
  let seed = 7;
  const next = () => (seed = (seed * 1103515245 + 12345) % 2 ** 31) / 2 ** 31;
  const words = ["by", "token", "service", ",", "the", "quota", "é", "l'un", "e-mail", "  ", "\n", "80", "%"];
  const sentence = (n: number) => Array.from({ length: n }, () => words[Math.floor(next() * words.length)]).join(next() < 0.5 ? " " : "");
  for (let round = 0; round < 300; round++) {
    const base = sentence(Math.floor(next() * 14));
    const parts = tokens(base);
    const edited = parts.flatMap((part) => {
      const r = next();
      if (r < 0.15) return [];
      if (r < 0.3) return [part, " ", words[Math.floor(next() * words.length)]];
      if (r < 0.4) return [words[Math.floor(next() * words.length)]];
      return [part];
    });
    assertRebuilds(base, edited.join(""));
  }
});
