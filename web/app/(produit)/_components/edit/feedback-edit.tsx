"use client";

import { useState, type ReactNode } from "react";
import { ArchiveRestore, ArchiveX } from "lucide-react";
import { DropdownMenuItem } from "@/components/ui/dropdown-menu";
import { useHistory } from "@/lib/changes";
import type { FeedbackStatus } from "@/lib/flux";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatKey } from "@/lib/keys";
import { analysisBody, feedbackOut } from "@/lib/po-edits";
import { ChangeDialog } from "./change-dialog";

/*
 * A feedback out of the analysis and back (`exclude` / `include`, ADR-113), from the feedback panel's header « ⋯ »
 * (R5). The customer's words are never edited: the whole feedback leaves the « analyse » queue, what was read in it
 * stays where it is. Whether it is out now: Flux's row says it when the panel opens over Flux, else its change log
 * (only these two operations set it).
 */

/** The menu item (« Sortir de l'analyse… » or « Remettre dans l'analyse… ») and its dialog, held by the menu's owner. */
export function useAnalysisSwitch({
  feedback,
  status,
  t,
}: {
  feedback: number;
  /** Flux's row status, when the panel opens over Flux. */
  status: FeedbackStatus | undefined;
  t: Dictionary;
}): { item: ReactNode; dialog: ReactNode } {
  const m = t.changes.po.menu;
  const key = formatKey("feedback", feedback);
  const history = useHistory(key);
  const [open, setOpen] = useState(false);
  const out = status !== undefined ? status === "excluded" : (feedbackOut(history.data ?? []) ?? false);
  const Icon = out ? ArchiveRestore : ArchiveX;
  return {
    item: (
      <DropdownMenuItem onSelect={() => setOpen(true)} disabled={status === undefined && history.isPending}>
        <Icon aria-hidden />
        {out ? m.include : m.exclude}
      </DropdownMenuItem>
    ),
    dialog: open && (
      <ChangeDialog
        operation={out ? "include" : "exclude"}
        subject={key}
        args={analysisBody(feedback, out)}
        onOpenChange={setOpen}
        t={t}
      />
    ),
  };
}
