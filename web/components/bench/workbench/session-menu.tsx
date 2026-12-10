"use client";

import { Check, ChevronDown, Copy, Download, LoaderCircle, Pencil, Plus, Settings2, Text, Trash2 } from "lucide-react";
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
import { benchApi, type Session } from "../api";
import { BENCH } from "../dictionary";

const W = BENCH.workbench.sessionMenu;

/*
 * A pane's session housekeeping, in one menu beside its picker (owner, 2026-12-09: « what needs to go under one
 * button's dropdown »): copy its id or name, rename it and describe it (in place, in the pane's header), start a new
 * session into this pane, export it (Markdown to read, JSON complete), delete it. A copy or a running action says so on
 * the trigger.
 */

const COPIED_MS = 1500;

export function SessionMenu({
  session,
  canAct,
  busy,
  removing,
  onNew,
  onRename,
  onDescribe,
  onRemove,
}: {
  session: Session | null;
  canAct: boolean;
  /** Questions run or wait in the session: it cannot be deleted. */
  busy: boolean;
  removing: boolean;
  onNew: () => void;
  onRename: () => void;
  onDescribe: () => void;
  onRemove: (id: number) => void;
}) {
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
  return (
    <DropdownMenu modal={false}>
      <DropdownMenuTrigger asChild>
        <Button size="xs" variant="outline" aria-live="polite" aria-label={W.trigger}>
          {removing ? <LoaderCircle className="animate-spin" aria-hidden /> : copied ? <Check aria-hidden /> : <Settings2 aria-hidden />}
          {copied ? W.copied(copied) : null}
          <ChevronDown aria-hidden />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start" className="w-72">
        {session !== null && (
          <>
            <DropdownMenuLabel className="font-mono text-xs font-normal break-all text-muted-foreground">
              #{session.id} · {session.name}
            </DropdownMenuLabel>
            <DropdownMenuItem onSelect={() => copy(String(session.id), W.idWord)}>
              <Copy aria-hidden /> {W.copyId}
            </DropdownMenuItem>
            <DropdownMenuItem onSelect={() => copy(session.name, W.nameWord)}>
              <Copy aria-hidden /> {W.copyName}
            </DropdownMenuItem>
            <DropdownMenuItem disabled={!canAct} title={actionTitle(canAct, W.renameHint)} onSelect={onRename}>
              <Pencil aria-hidden /> {W.rename}
            </DropdownMenuItem>
            <DropdownMenuItem disabled={!canAct} title={actionTitle(canAct, W.describeHint)} onSelect={onDescribe}>
              <Text aria-hidden /> {session.description ? W.editDescription : W.describe}
            </DropdownMenuItem>
            <DropdownMenuSeparator />
          </>
        )}
        <DropdownMenuItem disabled={!canAct} title={actionTitle(canAct, W.newHint)} onSelect={onNew}>
          <Plus aria-hidden /> {W.newSession}
        </DropdownMenuItem>
        {session !== null && (
          <>
            <DropdownMenuItem asChild>
              <a href={benchApi.exportUrl(session.id, "md")} download>
                <Download aria-hidden /> {W.exportMd}
              </a>
            </DropdownMenuItem>
            <DropdownMenuItem asChild>
              <a href={benchApi.exportUrl(session.id, "json")} download>
                <Download aria-hidden /> {W.exportJson}
              </a>
            </DropdownMenuItem>
            <DropdownMenuSeparator />
            <DropdownMenuItem
              disabled={busy || removing || !canAct}
              title={actionTitle(canAct, busy ? W.stopFirst : W.deleteHint)}
              className="text-bad focus:text-bad"
              onSelect={() => {
                if (window.confirm(W.confirmDelete)) onRemove(session.id);
              }}
            >
              <Trash2 aria-hidden /> {W.delete}
            </DropdownMenuItem>
          </>
        )}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
