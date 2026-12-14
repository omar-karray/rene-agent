"use client";

import { useState, type ReactNode } from "react";
import { MarkedEdit } from "@/components/kit/marked/marked-edit";
import type { MarkedWords } from "@/components/kit/marked/marked-text";

/*
 * A live marked field of `/kit-preview/marked-edit`: its own text, Enter and Esc logged under it instead of saving.
 * English captions; the sentences are the board's (French data).
 */

export const WORDS: MarkedWords = { added: "added by you", end: "end", removed: "removed" };

export function LiveField({
  base,
  initial,
  leading,
  multiline = false,
  id,
}: {
  base: string;
  initial: string;
  leading?: ReactNode;
  multiline?: boolean;
  id: string;
}) {
  const [value, setValue] = useState(initial);
  const [said, setSaid] = useState<string | null>(null);
  return (
    <div className="flex flex-col gap-1.5">
      <MarkedEdit
        base={base}
        value={value}
        onChange={(next) => {
          setValue(next);
          setSaid(null);
        }}
        onSubmit={() => setSaid("Enter: the caller saves")}
        onCancel={() => {
          setValue(initial);
          setSaid("Esc: the caller cancels");
        }}
        multiline={multiline}
        label={`Sample field ${id}, editable`}
        words={WORDS}
        describe={(c) => `${c.agent} words of the agent; ${c.person} added by you, ${c.deleted} removed.`}
        leading={leading}
        lang="fr"
        className="text-sm leading-5 font-medium"
      />
      <p className="text-[11px] text-muted-foreground" aria-live="polite">
        {said ?? (multiline ? "⌘Enter saves · Esc cancels · ⌘Z undoes" : "Enter saves · Esc cancels · ⌘Z undoes")}
      </p>
    </div>
  );
}
