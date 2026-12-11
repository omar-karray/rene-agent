"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import { benchApi, type Session } from "../api";
import { BENCH } from "../dictionary";
import { ActionHint } from "../action-hint";

const W = BENCH.workbench.sessionEdit;

/**
 * A session's name or description edited in place (« Edit sessions »: its « ⋯ » menu's « Rename », « Describe »), as a
 * set's title is: Enter or leaving the field saves it, Esc cancels. The API normalises a name (lowercase, `-` for spaces) and refuses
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
      <ActionHint hint={W.hint}>
        <Input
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
          aria-invalid={save.isError}
          className={cn("h-7 min-w-40 flex-1 px-2 text-xs md:text-xs", field === "name" && "font-mono")}
        />
      </ActionHint>
      {save.error && <span className="text-[11px] text-bad">{save.error.message}</span>}
    </span>
  );
}
