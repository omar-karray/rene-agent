"use client";

import { Annoyed, Frown, Laugh, Meh, Smile, type LucideIcon } from "lucide-react";
import type { GradeParts } from "@/lib/bench-results";
import { cn } from "@/lib/utils";
import { ActionHint } from "../action-hint";

/*
 * The PO's grade drawn as a face (owner, 2026-12-11: icons, not emojis): 1 frowns, 2 is annoyed, 3 is neutral, 4
 * smiles, 5 laughs. The meaning of each value (its word) is the API's scale (`GET /console/bench/grades`); the API
 * also serves an emoji per value for other clients, which the web never shows. The tone follows the dots of the
 * questions' rail: red for 1 and 2, amber for 3, green for 4 and 5.
 */

const FACES: Record<number, LucideIcon> = { 1: Frown, 2: Annoyed, 3: Meh, 4: Smile, 5: Laugh };

/** A grade's tone, as the rail's dots show it. */
export function gradeTone(value: number): string {
  return value <= 2 ? "text-bad" : value === 3 ? "text-warn" : "text-ok";
}

/** One grade's face; `toned`: in its colour (a grade given), else in the text's. */
export function GradeIcon({ value, toned = false, className }: { value: number; toned?: boolean; className?: string }) {
  const Face = FACES[value] ?? Meh;
  return <Face aria-hidden className={cn("size-3.5 shrink-0", toned && gradeTone(value), className)} />;
}

/** « graded 8 of 10 · (5) 2 (4) 5 · 88% at 4+ »: a group's grades in a line, each count beside its face, its word on
 * hover; « not graded » when none. */
export function GradeLine({ parts, none }: { parts: GradeParts | null; none: string }) {
  if (parts === null) return <span>{none}</span>;
  return (
    <span className="inline-flex flex-wrap items-center gap-x-1.5 gap-y-0.5">
      <span>{parts.graded}</span>
      {parts.counts.map((g) => (
        <ActionHint key={g.value} hint={`${g.value} · ${g.label}`}>
          <span className="inline-flex items-center gap-0.5 tabular-nums">
            <span aria-hidden>·</span>
            <GradeIcon value={g.value} toned className="size-3" />
            <span className="sr-only">{`${g.label}:`}</span>
            {g.count}
          </span>
        </ActionHint>
      ))}
      {parts.share && (
        <>
          <span aria-hidden>·</span>
          <span>{parts.share}</span>
        </>
      )}
    </span>
  );
}
