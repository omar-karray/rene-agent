"use client";

import { useEffect, useState } from "react";
import { ReneMark } from "@/components/kit/rene-mark";
import type { Dictionary } from "@/lib/i18n/fr";
import { cn } from "@/lib/utils";

/*
 * René at work in the chat's 24 px status row (owner, 2026-12-11): his mark at 16 px (the four, with the slow wave)
 * and what he does now. While the model only thinks or writes the answer, « René écrit… » then a playful phrase every
 * 2.5 s, cross-faded; a known step (a tool, the figures checked, a story's step, the queue, a retry) keeps its real
 * label: a phrase never claims a step René is not doing. Screen readers hear « René écrit… » once, never the phrases.
 * The row keeps its height and its words stack in one cell, so nothing moves as they change.
 */

/** What the running turn does now: the pure writing wait (the phrases), or a known step in the PO's words. */
export type WorkStatus = { writing: true } | { writing: false; label: string };

export const WRITING: WorkStatus = { writing: true };
export const step = (label: string): WorkStatus => ({ writing: false, label });

/** One phrase every this many ms; the cross-fade is 350 ms (no fade when less motion is asked). */
export const PHRASE_MS = 2500;
/** The announcement waits this long, so the live region is on screen before its text (it is then said once). */
const ANNOUNCE_MS = 150;

/**
 * Where the phrases are in this turn: the row is drawn again when the answer's first words come (the line under the
 * thread, then the answer's footer), and carries on from the phrase it showed instead of starting over.
 */
const cursor: { turn: number | null; index: number } = { turn: null, index: 0 };

/** The phrase shown now, and whether this row began the turn's writing (only that one is announced). */
function usePhrase(turn: number | null, count: number): { index: number; first: boolean } {
  const [first] = useState(() => cursor.turn !== turn);
  const [index, setIndex] = useState(() => (first ? 0 : cursor.index));
  useEffect(() => {
    if (cursor.turn !== turn) Object.assign(cursor, { turn, index: 0 });
    const id = setInterval(() => {
      cursor.index = (cursor.index + 1) % count;
      setIndex(cursor.index);
    }, PHRASE_MS);
    return () => clearInterval(id);
  }, [turn, count]);
  return { index: index % count, first };
}

/** The status row: the working mark, then the phrases or the step. `className` sizes its text. */
export function WorkingRow({
  status,
  turn,
  t,
  className,
}: {
  status: WorkStatus;
  turn: number | null;
  t: Dictionary;
  className?: string;
}) {
  return (
    <p className={cn("flex h-6 min-w-0 items-center gap-2 text-muted-foreground", className)}>
      <ReneMark size={16} motion="working" />
      {status.writing ? (
        <Phrases turn={turn} t={t} />
      ) : (
        <span className="truncate" title={status.label}>
          {status.label}
        </span>
      )}
    </p>
  );
}

function Phrases({ turn, t }: { turn: number | null; t: Dictionary }) {
  const w = t.chat.writing;
  const lines = [w.announce, ...w.phrases];
  const { index: shown, first } = usePhrase(turn, lines.length);
  const [said, setSaid] = useState(false);
  useEffect(() => {
    if (!first) return;
    const id = setTimeout(() => setSaid(true), ANNOUNCE_MS);
    return () => clearTimeout(id);
  }, [first]);
  return (
    <>
      <span role="status" className="sr-only">
        {said ? w.announce : ""}
      </span>
      <span aria-hidden className="grid min-w-0 flex-1">
        {lines.map((line, i) => (
          <span
            key={line}
            data-shown={i === shown || undefined}
            className={cn(
              "col-start-1 row-start-1 truncate transition-opacity duration-350 ease-in-out motion-reduce:transition-none",
              i === shown ? "opacity-100" : "opacity-0",
            )}
          >
            {line}
          </span>
        ))}
      </span>
    </>
  );
}
