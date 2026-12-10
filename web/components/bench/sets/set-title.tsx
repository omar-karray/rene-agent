"use client";

import { Lock } from "lucide-react";
import { useState } from "react";
import { cn } from "@/lib/utils";
import { BENCH } from "../dictionary";
import { TITLE_CHARS, type SetSummary } from "./api";

const W = BENCH.sets.titleField;

/**
 * A set's title, edited in place: saved on Enter or when the field is left, blank clears it (the id then names the
 * set). The lead's sets are read-only, with a lock, so their sessions stay comparable; a reviewer reads it too.
 */
export function SetTitle({
  set,
  readOnly,
  canAct,
  error,
  onRename,
}: {
  set: Pick<SetSummary, "set" | "title">;
  readOnly: boolean;
  canAct: boolean;
  error?: string | null;
  onRename: (title: string | null) => void;
}) {
  const [value, setValue] = useState(set.title ?? "");
  const locked = readOnly || !canAct;
  const commit = () => {
    const trimmed = value.trim().replace(/\s+/g, " ");
    if (trimmed !== (set.title ?? "")) onRename(trimmed || null);
  };
  return (
    <span className="flex min-w-0 items-center gap-1">
      {readOnly && <Lock className="size-3 shrink-0 text-muted-foreground" aria-label={W.locked} role="img" />}
      <input
        lang="fr"
        value={value}
        maxLength={TITLE_CHARS}
        readOnly={locked}
        onChange={(e) => setValue(e.target.value)}
        onBlur={() => !locked && commit()}
        onKeyDown={(e) => {
          if (e.key === "Enter") e.currentTarget.blur();
        }}
        placeholder={W.placeholder}
        aria-label={W.label(set.set)}
        title={error ?? (readOnly ? W.readOnly : !canAct ? BENCH.common.readOnly : W.hint)}
        className={cn(
          "h-7 w-full min-w-40 rounded-md border border-transparent bg-transparent px-1.5 text-sm font-medium outline-none hover:border-border focus-visible:border-border focus-visible:ring-2 focus-visible:ring-ring/50",
          error && "border-bad",
        )}
      />
    </span>
  );
}
