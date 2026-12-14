import assert from "node:assert/strict";
import { test } from "node:test";
import {
  READY_GRACE_S,
  countdown,
  limitBlocksSend,
  limitNotice,
  parseLimit,
  sameLocalDay,
  secondsLeft,
  waitsNot,
  type LimitKind,
  type ProviderLimitView,
} from "./provider-limit.ts";

const NOW = Date.parse("2026-12-14T15:00:00Z");

function limit(kind: LimitKind, until: string, over: Partial<ProviderLimitView> = {}): ProviderLimitView {
  return { provider: "google-ai-studio", label: "Google AI Studio", model: "gemma-4-26b-a4b-it", kind, retry_after: 42, until, ...over };
}
const user = (turn: number) => ({ kind: "user", turn });
const error = (turn: number, l: ProviderLimitView | null) => ({ kind: "error", turn, limit: l, question: "Quels retours ?" });
const MINUTE = limit("minute", "2026-12-14T15:00:42Z");
const DAY = limit("day", "2026-12-15T08:00:00Z", { retry_after: null });

test("a minute's limit counts down from the thread's last error", () => {
  const notice = limitNotice([user(1), error(1, MINUTE)], NOW);
  assert.deepEqual(notice, { limit: MINUTE, left: 42, canRetry: false, turn: 1, question: "Quels retours ?" });
  assert.equal(countdown(notice?.left ?? -1), "0:42");
  assert.equal(countdown(65), "1:05");
});

test("once its wait is over it offers « Réessayer » a while, then goes by itself", () => {
  const over = NOW + 43_000;
  assert.deepEqual(limitNotice([user(1), error(1, MINUTE)], over)?.canRetry, true);
  assert.equal(limitNotice([user(1), error(1, MINUTE)], over)?.left, 0);
  assert.equal(limitNotice([user(1), error(1, MINUTE)], Date.parse(MINUTE.until) + READY_GRACE_S * 1000), null);
});

test("an unnamed limit offers « Réessayer » at once and goes at its end", () => {
  const unknown = limit("unknown", "2026-12-14T15:01:00Z", { retry_after: null });
  assert.equal(limitNotice([error(1, unknown)], NOW)?.canRetry, true);
  assert.equal(limitNotice([error(1, unknown)], Date.parse(unknown.until)), null);
});

test("a busy provider is said apart: « Réessayer » at once, Send open, gone after its minute or on an answer", () => {
  const busy = limit("busy", "2026-12-14T15:01:00Z", { retry_after: null });
  const stored = JSON.parse(JSON.stringify(busy)) as unknown;
  assert.equal(parseLimit(stored)?.kind, "busy", "a thread read back keeps the kind");
  assert.deepEqual(limitNotice([user(1), error(1, busy)], NOW), {
    limit: busy,
    left: 60,
    canRetry: true,
    turn: 1,
    question: "Quels retours ?",
  });
  assert.equal(limitNotice([error(1, busy)], Date.parse(busy.until)), null, "no grace after its minute");
  assert.equal(limitNotice([error(1, busy), user(2), { kind: "answer", turn: 2 }], NOW), null, "a turn that went through");
  assert.equal(limitBlocksSend(limitNotice([error(1, busy)], NOW), null), false);
  assert.equal(waitsNot("busy") && waitsNot("unknown") && !waitsNot("minute") && !waitsNot("day"), true);
});

test("a message sent since, an answer after it, or the PO's × takes the notice away", () => {
  assert.equal(limitNotice([error(1, MINUTE), user(2)], NOW), null);
  assert.equal(limitNotice([error(1, MINUTE), user(2), { kind: "answer", turn: 2 }], NOW), null);
  assert.equal(limitNotice([error(1, MINUTE)], NOW, new Set([1])), null);
  assert.equal(limitNotice([error(1, null)], NOW), null, "another failure: no notice");
  assert.equal(limitNotice([], NOW), null);
});

test("a thread read back keeps it while its until is ahead; garbage is no limit", () => {
  const stored = JSON.parse(JSON.stringify([user(1), error(1, DAY)])) as { kind: string; turn: number; limit?: unknown }[];
  assert.equal(limitNotice(stored, NOW)?.limit.kind, "day");
  assert.equal(parseLimit({ kind: "day" }), null, "no until");
  assert.equal(parseLimit({ until: "soon" }), null);
  assert.equal(parseLimit({ until: "2026-12-15T08:00:00Z", kind: "hour", provider: "p" })?.kind, "unknown");
  assert.equal(parseLimit({ until: "2026-12-15T08:00:00Z", provider: "p" })?.label, "p", "no label: the provider's id");
});

test("Send waits only for a day's limit on the model the chat answers on", () => {
  const day = limitNotice([error(1, DAY)], NOW);
  assert.equal(limitBlocksSend(day, { provider: "google-ai-studio", model: "gemma-4-26b-a4b-it" }), true);
  assert.equal(limitBlocksSend(day, { provider: "google-ai-studio", model: null }), true, "its default model");
  assert.equal(limitBlocksSend(day, null), true, "nothing says the PO switched");
  assert.equal(limitBlocksSend(day, { provider: "local", model: "gemma-4" }), false, "another provider");
  assert.equal(limitBlocksSend(day, { provider: "google-ai-studio", model: "gemma-4-31b-it" }), false, "another model");
  assert.equal(limitBlocksSend(limitNotice([error(1, MINUTE)], NOW), null), false, "a minute's limit: Send stays open");
  assert.equal(limitBlocksSend(null, null), false);
});

test("the seconds left round up and stop at zero; the reset day is read in the PO's zone", () => {
  assert.equal(secondsLeft(limit("minute", "2026-12-14T15:00:00.300Z"), NOW), 1);
  assert.equal(secondsLeft(MINUTE, NOW + 60_000), 0);
  assert.equal(sameLocalDay("2026-12-14T15:30:00Z", NOW), true);
  assert.equal(sameLocalDay("2026-12-16T15:30:00Z", NOW), false);
});
