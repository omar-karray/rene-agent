"use client";

import { Check, ChevronDown, Copy, History, LoaderCircle, Pencil, RefreshCw, Settings2 } from "lucide-react";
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
import { actionTitle } from "@/lib/account";
import { useCanAct } from "../_components/can-act";
import type { ResolvedSet, SetSummary } from "./api";
import { useDuplicate, useResolve } from "./lead-sets";

/*
 * The set in use's actions, in one menu beside its title (owner, 2026-12-09: « this part is messy for copying ids…
 * what needs to go under one button's dropdown »): copy its id or title, Duplicate, Edit questions, Resolve on today's
 * state, and the older versions in the picker. The bar keeps only the picker, the title and « New set ▾ »; the id is
 * read here, in mono, rather than squeezed beside the title. A copy or a running action says so on the trigger.
 */

const COPIED_MS = 1500;

export function SetMenu({
  setId,
  title,
  editable,
  onEdit,
  onDuplicated,
  onResolved,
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
  onResolved: (resolved: ResolvedSet[]) => void;
  /** How many older versions of the lead's sets the picker hides; 0: no such entry. */
  superseded: number;
  older: boolean;
  onOlder: (next: boolean) => void;
}) {
  const canAct = useCanAct();
  const duplicate = useDuplicate(setId, onDuplicated);
  const resolve = useResolve(onResolved);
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
  const busy = duplicate.isPending || resolve.isPending;
  const error = duplicate.error ?? resolve.error;
  return (
    <>
      <DropdownMenu modal={false}>
        <DropdownMenuTrigger asChild>
          <Button size="sm" variant="outline" aria-live="polite">
            {busy ? <LoaderCircle className="animate-spin" aria-hidden /> : copied ? <Check aria-hidden /> : <Settings2 aria-hidden />}
            {copied ? `${copied} copied` : duplicate.isPending ? "Duplicating…" : resolve.isPending ? "Resolving…" : "Set"}
            <ChevronDown aria-hidden />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="start" className="w-80">
          <DropdownMenuLabel className="font-mono text-xs font-normal break-all text-muted-foreground">{setId}</DropdownMenuLabel>
          <DropdownMenuItem onSelect={() => copy(setId, "Set id")}>
            <Copy aria-hidden /> Copy set id
          </DropdownMenuItem>
          {title && (
            <DropdownMenuItem onSelect={() => copy(title, "Title")}>
              <Copy aria-hidden /> Copy title
            </DropdownMenuItem>
          )}
          <DropdownMenuSeparator />
          <DropdownMenuItem
            disabled={busy || !canAct}
            title={actionTitle(canAct, "A copy of this set, yours to edit: reword a question, correct what it expects, add or remove questions")}
            onSelect={() => duplicate.mutate()}
          >
            <Copy aria-hidden /> Duplicate
          </DropdownMenuItem>
          {editable && (
            <DropdownMenuItem disabled={!canAct} title={actionTitle(canAct)} onSelect={onEdit}>
              <Pencil aria-hidden /> Edit questions
            </DropdownMenuItem>
          )}
          <DropdownMenuItem
            disabled={busy || !canAct}
            title={actionTitle(
              canAct,
              "Bind every lead source (golden files, questions, focus, writes) on today's data, by code: each becomes a new version, the older ones stay",
            )}
            onSelect={() => resolve.mutate()}
          >
            <RefreshCw aria-hidden /> Resolve on today&apos;s state
          </DropdownMenuItem>
          {superseded > 0 && (
            <>
              <DropdownMenuSeparator />
              <DropdownMenuItem title="Earlier versions of the lead's sets, kept with their sessions" onSelect={() => onOlder(!older)}>
                {older ? <Check aria-hidden /> : <History aria-hidden />}
                {older ? "Older versions shown" : "Show older versions"} ({superseded})
              </DropdownMenuItem>
            </>
          )}
        </DropdownMenuContent>
      </DropdownMenu>
      {error && <span className="text-xs text-bad">{error.message}</span>}
    </>
  );
}
