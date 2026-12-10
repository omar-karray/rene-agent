"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { cn } from "@/lib/utils";
import { benchApi, type Session } from "../api";
import { BENCH } from "../dictionary";

const W = BENCH.workbench.sessionEdit;

/**
 * A session's name or description edited in place (from its menu's « Rename », « Describe »), as a set's title is:
 * Enter or leaving the field saves it, Esc cancels. The API normalises a name (lowercase, `-` for spaces) and refuses
 * one taken, said under the field; a blank description clears it.
 */
export function SessionEdit({
  session,
  field,
  onDone,
}: {
  session: Session;
  field: "name" | "description";
  onDone: () => void;
}) {
  const queryClient = useQueryClient();
  const [value, setValue] = useState(field === "name" ? session.name : (session.description ?? ""));
  const save = useMutation({
    mutationFn: (text: string) => benchApi.describe(session.id, field === "name" ? { name: text } : { description: text }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["bench", "sessions"] });
      void queryClient.invalidateQueries({ queryKey: ["bench", "session", session.id] });
      onDone();
    },
  });
  const commit = () => {
    const text = value.trim();
    const before = field === "name" ? session.name : (session.description ?? "");
    if (text === before || (field === "name" && text === "")) onDone();
    else save.mutate(text);
  };
  return (
    <span className="flex min-w-0 flex-1 flex-col">
      <input
        autoFocus
        value={value}
        maxLength={field === "name" ? 120 : 500}
        onChange={(e) => setValue(e.target.value)}
        onBlur={commit}
        onKeyDown={(e) => {
          if (e.key === "Enter") e.currentTarget.blur();
          if (e.key === "Escape") {
            e.preventDefault();
            onDone();
          }
        }}
        aria-label={field === "name" ? W.name : W.description}
        placeholder={field === "name" ? W.namePlaceholder : W.descriptionPlaceholder}
        title={W.hint}
        className={cn(
          "h-7 min-w-40 flex-1 rounded-md border bg-background px-1.5 text-xs outline-none focus-visible:ring-2 focus-visible:ring-ring/50",
          field === "name" && "font-mono",
          save.error && "border-bad",
        )}
      />
      {save.error && <span className="text-[11px] text-bad">{save.error.message}</span>}
    </span>
  );
}
