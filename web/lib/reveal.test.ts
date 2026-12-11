import assert from "node:assert/strict";
import { test } from "node:test";
import {
  advance,
  CHUNK_MS,
  DEFAULT_RATE,
  finished,
  keyState,
  loadingShape,
  MAX_RATE,
  MAX_TAIL_S,
  measuredRate,
  MIN_RATE,
  paceOf,
  renderable,
  retarget,
  sampleTokens,
  startReveal,
  writtenKeys,
  type Reveal,
} from "./reveal.ts";

/** Steps `r` by `frame` ms until `ms` passed. */
function run(r: Reveal, ms: number, frame = 16, reduced = false): Reveal {
  let s = r;
  for (let t = 0; t < ms; t += frame) s = advance(s, Math.min(frame, ms - t), reduced);
  return s;
}

// ── The pace ──────────────────────────────────────────────────────────────────────────────────────────

test("rate: measured from the tokens' characters over their time, within bounds; null until enough came", () => {
  let sample = sampleTokens(null, 5, 1000);
  assert.equal(measuredRate(sample), null, "one token says nothing");
  sample = sampleTokens(sample, 30, 1100);
  assert.equal(measuredRate(sample), null, "too short a time");
  sample = sampleTokens(sample, 30, 1500);
  assert.equal(measuredRate(sample), 120, "60 characters after the first token, in 0.5 s");
  assert.equal(measuredRate({ firstAt: 0, lastAt: 1000, chars: 10_000 }), MAX_RATE, "a replayed burst is no pace");
  assert.equal(measuredRate({ firstAt: 0, lastAt: 10_000, chars: 30 }), MIN_RATE, "a stall is no pace either");
});

test("pace: a steady stream is let out at its rate, whatever the frame rate", () => {
  const text = "x".repeat(110); // within the lag: no catch-up
  const r = retarget(startReveal(100), text, false);
  assert.equal(run(r, 1000, 16).shown, 100);
  assert.equal(run(r, 1000, 33).shown, 100, "the carried fraction keeps the pace at 30 fps");
});

test("catch-up: a backlog past the lag is shown faster, smoothly, never in one jump", () => {
  const r = retarget(startReveal(100), "x".repeat(400), false);
  assert.ok(paceOf(r) > 100, "400 waiting at 100/s is more than the lag");
  const after = advance(r, 16);
  assert.ok(after.shown > 1 && after.shown < 20, `one frame shows a little more, not all (${after.shown})`);
  const settled = run(r, 1000);
  assert.ok(settled.shown >= 400 - 100 * 1.2 - 5, `within about a second the backlog is down to the lag (${settled.shown})`);
});

test("code's answer: paced like the model's, at the chat's last rate, its tail within the cap", () => {
  const answer = "Voici les trois demandes en tête du classement, dans l'ordre du plan.";
  const model = retarget(startReveal(150), answer, false);
  const code = retarget(startReveal(150), answer, true);
  assert.equal(run(model, 200).shown, run(code, 200).shown, "the same characters after the same time");
  assert.equal(retarget(startReveal(), answer, true).rate, DEFAULT_RATE, "no rate measured yet: the default");
  const long = retarget(startReveal(MIN_RATE), "x".repeat(5000), true);
  assert.ok(finished(run(long, MAX_TAIL_S * 1000 + 100)), "a long whole text ends within the cap");
});

test("finished: only once the source is done and every character is out", () => {
  let r = retarget(startReveal(1000), "Bonjour.", false);
  r = run(r, 1000);
  assert.equal(finished(r), false, "the stream may still bring more");
  r = retarget(r, "Bonjour.", true);
  assert.equal(finished(r), true);
});

test("retarget: the answer that follows the stream carries on; a different one parts where they differ", () => {
  let r = run(retarget(startReveal(1000), "Oui, REQ-240 entre", false), 1000);
  r = retarget(r, "Oui, REQ-240 entre dans le sprint.", true);
  assert.equal(r.shown, "Oui, REQ-240 entre".length, "nothing shown is drawn again");
  r = retarget(r, "Oui, REQ-240 sort du sprint.", true);
  assert.equal(r.shown, "Oui, REQ-240 ".length, "back to where they part, not to nothing");
});

test("reset: the refused draft stays on screen, held, until its correction carries on from what both say", () => {
  let r = run(retarget(startReveal(1000), "La demande REQ-12 est en tête", false), 1000);
  r = retarget(r, "", false); // `reset`
  assert.equal(r.held, "La demande REQ-12 est en tête", "no flash: the draft is still there");
  assert.equal(finished(r), false);
  r = retarget(r, "La dem", false);
  assert.equal(r.held, "La demande REQ-12 est en tête", "the correction's start says the same: still held, no rewind");
  r = retarget(r, "La demande REQ-14 est", false);
  assert.equal(r.held, null);
  assert.equal(r.shown, "La demande REQ-1".length, "the correction starts where it differs");
});

test("reduced motion: the text moves in whole sentences or lines, never letter by letter", () => {
  const text = "Première phrase. Deuxième, plus longue. Fin"; // within the lag at 40/s: no catch-up
  let r = retarget(startReveal(40), text, false);
  r = advance(r, CHUNK_MS, true);
  assert.equal(text.slice(0, r.shown), "Première phrase.");
  r = advance(r, CHUNK_MS, true);
  assert.equal(text.slice(0, r.shown), "Première phrase. Deuxième, plus longue.");
  r = advance(retarget(r, text, true), CHUNK_MS, true);
  assert.equal(r.shown, text.length, "a finished text ends anywhere");
  const streaming = retarget(startReveal(40), "Une phrase encore en cours d'écri", false);
  assert.equal(streaming.target.slice(0, advance(streaming, CHUNK_MS, true).shown), "Une phrase ", "no sentence end yet: whole words only");
});

// ── What can be drawn ────────────────────────────────────────────────────────────────────────────────

const at = (text: string, n: number, done = false) => renderable(text, n, done).text;

test("hold-back: a key cut mid-way waits, at any chunk boundary", () => {
  const text = "Voir FB-29 et REQ-240.";
  assert.equal(at(text, "Voir F".length), "Voir ");
  assert.equal(at(text, "Voir FB".length), "Voir ");
  assert.equal(at(text, "Voir FB-".length), "Voir ");
  assert.equal(at(text, "Voir FB-2".length), "Voir ", "« FB-2 » of « FB-29 »");
  assert.equal(at(text, "Voir FB-29".length), "Voir FB-29", "the next character says it is whole");
  assert.equal(at(text, "Voir FB-29 et RE".length), "Voir FB-29 et ");
  assert.equal(at(text, text.length, true), text);
  assert.equal(at("Fin FB-29", 9, false), "Fin ", "at the stream's end, what comes next is not known");
  assert.equal(at("Fin FB-29", 9, true), "Fin FB-29");
  assert.equal(at("Un Retour", 4), "Un Retour".slice(0, 4), "a word that is no key is shown");
});

test("hold-back: an open emphasis is closed for now; opened on nothing, it waits", () => {
  assert.equal(at("Elle est **indispensable** ici.", "Elle est **indisp".length), "Elle est **indisp**");
  assert.equal(at("Elle est **indispensable** ici.", "Elle est **".length), "Elle est ");
  assert.equal(at("Elle est **très importante** ici.", "Elle est **très ".length), "Elle est **très**", "no space before the closer");
  assert.equal(at("Un *mot* ici", "Un *mo".length), "Un *mo*");
  assert.equal(at("Le `code` ici", "Le `co".length), "Le `co`");
  assert.equal(at("snake_case_name ok", "snake_ca".length), "snake_ca", "an underscore inside a word is no emphasis");
});

test("hold-back: a half link waits for its end; brackets that are no link show", () => {
  const text = "Voir [la demande](REQ-12) ici.";
  assert.equal(at(text, "Voir [la dem".length), "Voir ");
  assert.equal(at(text, "Voir [la demande](REQ-1".length), "Voir ");
  assert.equal(at(text, "Voir [la demande](REQ-12)".length), "Voir [la demande](REQ-12)");
  assert.equal(at("Un [x] coché", "Un [x] c".length), "Un [x] c");
});

test("hold-back: a list marker or a heading alone waits for its first word", () => {
  const text = "Trois points :\n- premier\n- second\n12. douze";
  assert.equal(at(text, "Trois points :\n-".length), "Trois points :\n");
  assert.equal(at(text, "Trois points :\n- ".length), "Trois points :\n");
  assert.equal(at(text, "Trois points :\n- p".length), "Trois points :\n- p");
  assert.equal(at(text, "Trois points :\n- premier\n- second\n12".length), "Trois points :\n- premier\n- second\n");
  assert.equal(at("## Titre", 2), "");
});

test("hold-back: an open fence is closed on its own line", () => {
  assert.equal(at("```\nligne", 9), "```\nligne\n```");
});

test("written keys: each typed key once, in order; no lower case, no half", () => {
  assert.deepEqual(writtenKeys("FB-29, REQ-240 et FB-29 ; fb-3, FB-, TH-4."), ["FB-29", "REQ-240", "TH-4"]);
});

// ── The chips ─────────────────────────────────────────────────────────────────────────────────────────

test("chips: loading while the refs are unchecked, then filled if checked, plain if dropped or unresolved", () => {
  assert.equal(keyState("FB-29", null), "loading");
  const allowed = new Set(["FB-29", "REQ-240"]);
  assert.equal(keyState("FB-29", allowed), "chip", "loading → filled");
  assert.equal(keyState("FB-9999", allowed), "plain", "a key the API dropped or could not resolve → plain text");
  assert.equal(keyState("FB-29", new Set()), "plain", "an answer with no refs: every key plain");
});

test("chips: a loading chip holds the filled chip's shape", () => {
  assert.equal(loadingShape("Export CSV des factures", true), "title", "its title is known: the same width");
  assert.equal(loadingShape(null, true), "slot", "a request's title still to come: a fixed slot");
  assert.equal(loadingShape("", true), "slot");
  assert.equal(loadingShape(null, false), "key", "a feedback with no label: the key alone, as it will stay");
});
