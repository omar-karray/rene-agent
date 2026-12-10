"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Check, ChevronDown, Copy, History, LoaderCircle, Pencil, Settings2, type LucideIcon } from "lucide-react";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useCanAct } from "@/app/console/_components/can-act";
import { actionTitle } from "@/lib/account";
import { BENCH } from "../dictionary";
import { SETS_KEY, setsApi, type SetSummary } from "./api";

/*
 * The set in use's actions, in one menu beside its title (owner, 2026-12-09: « this part is messy for copying ids…
 * what needs to go under one button's dropdown »): copy its id or title, Duplicate, Edit questions, the system under
 * test's own actions (René: « Resolve on today's state »), and the older versions in the picker. The bar keeps only
 * the picker, the title and « New set ▾ »; the id is read here, in mono, rather than squeezed beside the title. A copy
 * or a running action says so on the trigger.
 */

const W = BENCH.sets.menu;
const COPIED_MS = 1500;

/** An action the system under test adds to « Set ▾ » (René: « Resolve on today's state »), its state on the trigger. */
export type SetMenuAction = {
  key: string;
  label: string;
  /** Said on the trigger while it runs (« Resolving… »). */
  pendingLabel: string;
  hint: string;
  icon: LucideIcon;
  pending: boolean;
  error: Error | null;
  onSelect: () => void;
};

/** « Duplicate » (in the set menu): a copy of the set in use, the owner's to edit. */
export function useDuplicate(setId: string, onDuplicated: (copy: SetSummary) => void) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => setsApi.duplicate(setId),
    onSuccess: async (copy) => {
      await queryClient.invalidateQueries({ queryKey: [...SETS_KEY, "sets"] });
      onDuplicated(copy);
    },
  });
}

export function SetMenu({
  setId,
  title,
  editable,
  onEdit,
  onDuplicated,
  actions = [],
  superseded,
  older,
  onOlder,
}: {
  setId: string;
  title: string | null;
  /** The set takes « Edit questions »: not the lead's, not taken from a conversation. */
  editable: boolean;
  onEdit: () => void;
  onDuplicated: (copy: SetSummary) => void;
  /** The system under test's own actions, after Edit questions. */
  actions?: SetMenuAction[];
  /** How many older versions of the lead's sets the picker hides; 0: no such entry. */
  superseded: number;
  older: boolean;
  onOlder: (next: boolean) => void;
}) {
  const canAct = useCanAct();
  const duplicate = useDuplicate(setId, onDuplicated);
  const [copied, setCopied] = useState<string | null>(null);
  useEffect(() => {
    if (copied === null) return;
    const timer = setTimeout(() => setCopied(null), COPIED_MS);
    return () => clearTimeout(timer);
  }, [copied]);
  const copy = (text: string, what: string) =>
    void navigator.clipboard
      .writeText(text)
      .then(() => setCopied(what))
      .catch(() => undefined); // the clipboard refused (permissions): nothing to say
  const running = actions.find((a) => a.pending);
  const busy = duplicate.isPending || running !== undefined;
  const error = duplicate.error ?? actions.find((a) => a.error)?.error ?? null;
  return (
    <>
      <DropdownMenu modal={false}>
        <DropdownMenuTrigger asChild>
          <Button size="sm" variant="outline" aria-live="polite">
            {busy ? <LoaderCircle className="animate-spin" aria-hidden /> : copied ? <Check aria-hidden /> : <Settings2 aria-hidden />}
            {copied ? W.copied(copied) : duplicate.isPending ? W.duplicating : running ? running.pendingLabel : W.trigger}
            <ChevronDown aria-hidden />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="start" className="w-80">
          <DropdownMenuLabel className="font-mono text-xs font-normal break-all text-muted-foreground">{setId}</DropdownMenuLabel>
          <DropdownMenuItem onSelect={() => copy(setId, W.idWhat)}>
            <Copy aria-hidden /> {W.copyId}
          </DropdownMenuItem>
          {title && (
            <DropdownMenuItem onSelect={() => copy(title, W.titleWhat)}>
              <Copy aria-hidden /> {W.copyTitle}
            </DropdownMenuItem>
          )}
          <DropdownMenuSeparator />
          <DropdownMenuItem disabled={busy || !canAct} title={actionTitle(canAct, W.duplicateHint)} onSelect={() => duplicate.mutate()}>
            <Copy aria-hidden /> {W.duplicate}
          </DropdownMenuItem>
          {editable && (
            <DropdownMenuItem disabled={!canAct} title={actionTitle(canAct)} onSelect={onEdit}>
              <Pencil aria-hidden /> {W.edit}
            </DropdownMenuItem>
          )}
          {actions.map((a) => (
            <DropdownMenuItem key={a.key} disabled={busy || !canAct} title={actionTitle(canAct, a.hint)} onSelect={a.onSelect}>
              <a.icon aria-hidden /> {a.label}
            </DropdownMenuItem>
          ))}
          {superseded > 0 && (
            <>
              <DropdownMenuSeparator />
              <DropdownMenuItem title={W.olderHint} onSelect={() => onOlder(!older)}>
                {older ? <Check aria-hidden /> : <History aria-hidden />}
                {older ? W.olderShown(superseded) : W.showOlder(superseded)}
              </DropdownMenuItem>
            </>
          )}
        </DropdownMenuContent>
      </DropdownMenu>
      {error && <span className="text-xs text-bad">{error.message}</span>}
    </>
  );
}
