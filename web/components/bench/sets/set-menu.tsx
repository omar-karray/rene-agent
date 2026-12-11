"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Check, ChevronDown, Copy, History, LoaderCircle, Pencil, type LucideIcon } from "lucide-react";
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
import { SETS_KEY, setName, setsApi, type SetSummary } from "./api";
import { ActionHint } from "../action-hint";

/*
 * The loaded set's actions, in one menu under its name (owner, 2026-12-09: « what needs to go under one button's
 * dropdown »; round 8: the name is the trigger, no separate « This set ▾ » button): copy its id or title, Edit set
 * (a set of the lead's is duplicated instead), Duplicate, the system under test's own actions (René: « Resolve on
 * today's state »), and the older versions in the manager's lists. The id is read here, in mono. A copy or a running
 * action says so beside the name.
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
  set,
  onEdit,
  onDuplicated,
  actions = [],
  superseded,
  older,
  onOlder,
}: {
  set: SetSummary;
  /** « Edit set… »; absent for a read-only set (the lead's). */
  onEdit?: () => void;
  onDuplicated: (copy: SetSummary) => void;
  /** The system under test's own actions, after Duplicate. */
  actions?: SetMenuAction[];
  /** How many older versions of the lead's sets the list hides; 0: no such entry. */
  superseded: number;
  older: boolean;
  onOlder: (next: boolean) => void;
}) {
  const canAct = useCanAct();
  const { set: setId, title } = set;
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
          <Button size="sm" variant="ghost" aria-label={W.trigger(setName(set))} className="min-w-0 gap-1 px-1.5" data-set-menu>
            <span lang="fr" className="truncate text-sm font-medium">
              {setName(set)}
            </span>
            <ChevronDown className="text-muted-foreground" aria-hidden />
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
          {onEdit && (
            <ActionHint hint={actionTitle(canAct)} wrap className="flex flex-col">
              <DropdownMenuItem disabled={!canAct} onSelect={onEdit}>
                <Pencil aria-hidden /> {W.edit}
              </DropdownMenuItem>
            </ActionHint>
          )}
          <ActionHint hint={actionTitle(canAct, W.duplicateHint)} wrap className="flex flex-col">
            <DropdownMenuItem disabled={busy || !canAct} onSelect={() => duplicate.mutate()}>
              <Copy aria-hidden /> {W.duplicate}
            </DropdownMenuItem>
          </ActionHint>
          {actions.map((a) => (
            <ActionHint key={a.key} hint={actionTitle(canAct, a.hint)} wrap className="flex flex-col">
              <DropdownMenuItem disabled={busy || !canAct} onSelect={a.onSelect}>
                <a.icon aria-hidden /> {a.label}
              </DropdownMenuItem>
            </ActionHint>
          ))}
          {superseded > 0 && (
            <>
              <DropdownMenuSeparator />
              <ActionHint hint={W.olderHint}>
                <DropdownMenuItem onSelect={() => onOlder(!older)}>
                  {older ? <Check aria-hidden /> : <History aria-hidden />}
                  {older ? W.olderShown(superseded) : W.showOlder(superseded)}
                </DropdownMenuItem>
              </ActionHint>
            </>
          )}
        </DropdownMenuContent>
      </DropdownMenu>
      {(busy || copied) && (
        <span className="flex items-center gap-1 text-xs text-muted-foreground" aria-live="polite">
          {busy ? <LoaderCircle className="size-3 animate-spin" aria-hidden /> : <Check className="size-3" aria-hidden />}
          {copied ? W.copied(copied) : duplicate.isPending ? W.duplicating : running?.pendingLabel}
        </span>
      )}
      {error && <span className="text-xs text-bad">{error.message}</span>}
    </>
  );
}
