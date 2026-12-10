"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Lock, Sparkles } from "lucide-react";
import { useState } from "react";
import { useCanAct } from "@/app/console/_components/can-act";
import { READ_ONLY_TITLE } from "@/lib/account";
import { cn } from "@/lib/utils";
import { BENCH } from "../dictionary";
import { SETS_KEY, setsApi, TITLE_CHARS, type QuestionSet } from "./api";

const W = BENCH.sets.title;

/** The set's title: the generator's words (amber spark) until the owner rewrites them; saved on Enter or blur. The
 * lead's sets (golden, shipped with each release, ADR-074; a lead source resolved, TC.32) are read-only, with a lock. */
export function SetTitle({ qs, readOnly: lead }: { qs: Pick<QuestionSet, "set" | "title" | "title_edited">; readOnly: boolean }) {
  const queryClient = useQueryClient();
  const canAct = useCanAct();
  const readOnly = lead || !canAct;
  const [value, setValue] = useState(qs.title ?? "");
  const rename = useMutation({
    mutationFn: (title: string | null) => setsApi.rename(qs.set, title),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: SETS_KEY }),
  });
  const trimmed = value.trim().replace(/\s+/g, " ");
  const commit = () => {
    if (trimmed !== (qs.title ?? "")) rename.mutate(trimmed || null);
  };
  const generated = qs.title !== null && !qs.title_edited;
  return (
    <span className="flex min-w-0 flex-1 items-center gap-1">
      {generated && <Sparkles className="size-3 shrink-0 text-gen" aria-label={W.generated} role="img" />}
      {lead && <Lock className="size-3 shrink-0 text-muted-foreground" aria-label={W.locked} role="img" />}
      <input
        lang="fr"
        value={value}
        maxLength={TITLE_CHARS}
        readOnly={readOnly}
        onChange={(e) => setValue(e.target.value)}
        onBlur={() => !readOnly && commit()}
        onKeyDown={(e) => {
          if (e.key === "Enter") e.currentTarget.blur();
        }}
        placeholder={W.placeholder}
        aria-label={W.label}
        title={!canAct ? READ_ONLY_TITLE : lead ? W.readOnly : (rename.error?.message ?? W.hint)}
        className={cn(
          "h-7 min-w-40 flex-1 rounded-md border border-transparent bg-transparent px-1.5 text-sm font-medium outline-none hover:border-border focus-visible:border-border focus-visible:ring-2 focus-visible:ring-ring/50",
          rename.error && "border-bad",
        )}
      />
    </span>
  );
}
