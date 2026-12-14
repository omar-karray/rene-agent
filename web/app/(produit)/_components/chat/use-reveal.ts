"use client";

import { useEffect, useLayoutEffect, useRef, useState, useSyncExternalStore } from "react";
import type { ChatEntry, ChatState } from "@/lib/assistant";
import { answerParts } from "@/lib/chat-view";
import {
  advance,
  CHUNK_MS,
  DEFAULT_RATE,
  finished,
  measuredRate,
  renderable,
  retarget,
  sampleTokens,
  startReveal,
  type RateSample,
  type Reveal,
} from "@/lib/reveal";

/**
 * The answer René's window is letting out (lib/reveal.ts): the turn it belongs to and its text cut where its Markdown
 * renders as it will stay. `checked`: the `answer` event landed, its refs are known (until then its keys are loading
 * chips). `held`: a draft code refused, kept on screen until its correction starts.
 */
export type RevealView = { turn: number; text: string; checked: boolean; held: boolean };

type Track = {
  /** The turn whose answer is revealed; null before the first live turn of this thread. */
  turn: number | null;
  /** That turn's answer was already in the thread when the turn was seen (a reload): it is drawn whole. */
  skip: boolean;
  rev: Reveal | null;
  /** The live text last read, so each token is counted once. */
  seen: string;
  sample: RateSample | null;
  /** The answer event landed for this turn. */
  landed: boolean;
};

const IDLE: Track = { turn: null, skip: false, rev: null, seen: "", sample: null, landed: false };

const QUERY = "(prefers-reduced-motion: reduce)";
function subscribeMotion(change: () => void): () => void {
  const query = window.matchMedia(QUERY);
  query.addEventListener("change", change);
  return () => query.removeEventListener("change", change);
}
const reducedNow = () => window.matchMedia(QUERY).matches;

/** prefers-reduced-motion: text in sentence-long steps, no shimmer (globals.css `.chip-shimmer`). */
export function useReducedMotion(): boolean {
  return useSyncExternalStore(subscribeMotion, reducedNow, () => false);
}

function answerOf(entries: readonly ChatEntry[], turn: number): Extract<ChatEntry, { kind: "answer" }> | null {
  for (let i = entries.length - 1; i >= 0; i--) {
    const e = entries[i];
    if (e.kind === "answer" && e.turn === turn) return e;
  }
  return null;
}

/**
 * One reveal for every answer of a live turn: the model's tokens as they stream, then its answer, or code's whole
 * answer (a fallback, a clarifying question), at the pace this turn's tokens measured, else the last one this thread
 * measured, else `DEFAULT_RATE`. Answers already in the thread when it opens are drawn whole; so is a guided step
 * (its card and buttons come with their data). Clock: `requestAnimationFrame`, sentence steps under reduced motion.
 */
/** The reveal now, and the pace this thread measured last (characters a second): what René's other lines are written at. */
export type Revealing = { view: RevealView | null; rate: number };

export function useReveal(chat: ChatState, threadId: string | null): Revealing {
  const reduced = useReducedMotion();
  const track = useRef<Track>(IDLE);
  const lastRate = useRef<number | null>(null);
  const [rate, setRate] = useState(DEFAULT_RATE);
  const thread = useRef(threadId);
  const [view, setView] = useState<RevealView | null>(null);
  const [running, setRunning] = useState(false);

  // The stream's state into the reveal, before paint: the frame that shows a token already holds it.
  useLayoutEffect(() => {
    if (thread.current !== threadId) {
      thread.current = threadId;
      track.current = IDLE;
      lastRate.current = null;
      setRate(DEFAULT_RATE);
    }
    const { entries, live } = chat;
    let s = track.current;
    if (live && live.turn !== null && s.turn !== live.turn) {
      s = { ...IDLE, turn: live.turn, skip: answerOf(entries, live.turn) !== null };
    }
    if (s.turn === null || s.skip) {
      track.current = s;
      setView(null);
      return;
    }
    const start = () => startReveal(lastRate.current ?? DEFAULT_RATE);
    const answer = answerOf(entries, s.turn);
    if (answer?.guided) {
      s = { ...s, rev: null, landed: true };
    } else if (answer && !s.landed) {
      const measured = measuredRate(s.sample);
      if (measured !== null) {
        lastRate.current = measured;
        setRate(measured);
      }
      // the model's part only: code's sentence for the turn's cards is drawn whole above it (René logic 1)
      s = { ...s, rev: retarget(s.rev ?? start(), answerParts(answer).why, true), landed: true };
    } else if (!answer && live && live.turn === s.turn && live.text !== s.seen) {
      const text = live.text;
      let rev = s.rev ?? start();
      let sample = s.sample;
      if (text.length > s.seen.length && text.startsWith(s.seen)) {
        sample = sampleTokens(sample, text.length - s.seen.length, performance.now());
        const measured = measuredRate(sample);
        if (measured !== null) rev = { ...rev, rate: measured };
      }
      s = { ...s, rev: retarget(rev, text, false), seen: text, sample };
    } else if (!answer && (live === null || live.turn !== s.turn)) {
      s = { ...s, rev: null }; // stopped, failed, lost: the thread's own entry says what was said
    }
    if (s !== track.current) {
      track.current = s;
      setView(viewOf(s));
      setRunning(s.rev !== null && !finished(s.rev));
    }
  }, [chat, threadId]);

  // The clock: steps the reveal at each frame while it has text to let out or more may come.
  useEffect(() => {
    if (!running) return;
    let frame = 0;
    let prev = performance.now();
    let owed = 0;
    const step = (now: number) => {
      const s = track.current;
      if (s.rev === null) return setRunning(false);
      let ms = Math.min(now - prev, 250); // a hidden tab's pause is no reason to dump the text
      prev = now;
      if (reduced) {
        owed += ms;
        if (owed < CHUNK_MS) {
          frame = requestAnimationFrame(step);
          return;
        }
        ms = owed;
        owed = 0;
      }
      const rev = advance(s.rev, ms, reduced);
      const moved = rev.shown !== s.rev.shown;
      track.current = { ...s, rev: finished(rev) ? null : rev };
      if (moved || finished(rev)) setView(viewOf(track.current));
      if (finished(rev)) return setRunning(false);
      frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [running, reduced]);

  return { view, rate };
}

function viewOf({ turn, rev }: Track): RevealView | null {
  if (turn === null || rev === null || finished(rev)) return null;
  if (rev.held !== null) return { turn, text: renderable(rev.held, rev.held.length, false).text, checked: false, held: true };
  return { turn, text: renderable(rev.target, rev.shown, rev.done).text, checked: rev.done, held: false };
}
