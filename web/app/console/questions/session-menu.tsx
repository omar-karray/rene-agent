"use client";

import { Check, ChevronDown, Copy, Download, LoaderCircle, Plus, Settings2, Trash2 } from "lucide-react";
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
import { benchApi } from "./bench-api";

/*
 * The session in use's housekeeping, in one menu beside its picker (owner, 2026-12-09: « this part is messy for copying
 * ids… what needs to go under one button's dropdown »): copy its id, start a new session, export it (Markdown to read,
 * JSON complete), delete it. The bar keeps what runs a session in sight: Launch options, Launch all, Stop, Score,
 * Compare, History. A copy or a running action says so on the trigger.
 */

const COPIED_MS = 1500;

export function SessionMenu({
  sessionId,
  canAct,
  busy,
  creating,
  removing,
  onCreate,
  onRemove,
}: {
  sessionId: number | null;
  canAct: boolean;
  /** Questions run or wait in the session: it cannot be deleted. */
  busy: boolean;
  creating: boolean;
  removing: boolean;
  onCreate: () => void;
  onRemove: (id: number) => void;
}) {
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    if (!copied) return;
    const timer = setTimeout(() => setCopied(false), COPIED_MS);
    return () => clearTimeout(timer);
  }, [copied]);
  const copyId = (id: number) =>
    void navigator.clipboard
      .writeText(String(id))
      .then(() => setCopied(true))
      .catch(() => undefined); // the clipboard refused (permissions): nothing to say
  const pending = creating || removing;
  return (
    <DropdownMenu modal={false}>
      <DropdownMenuTrigger asChild>
        <Button size="sm" variant="outline" aria-live="polite">
          {pending ? <LoaderCircle className="animate-spin" aria-hidden /> : copied ? <Check aria-hidden /> : <Settings2 aria-hidden />}
          {copied ? "Session id copied" : "Session"}
          <ChevronDown aria-hidden />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start" className="w-72">
        {sessionId !== null && (
          <>
            <DropdownMenuLabel className="font-mono text-xs font-normal text-muted-foreground">session #{sessionId}</DropdownMenuLabel>
            <DropdownMenuItem onSelect={() => copyId(sessionId)}>
              <Copy aria-hidden /> Copy session id
            </DropdownMenuItem>
            <DropdownMenuSeparator />
          </>
        )}
        <DropdownMenuItem disabled={creating || !canAct} title={actionTitle(canAct)} onSelect={onCreate}>
          <Plus aria-hidden /> New session
        </DropdownMenuItem>
        {sessionId !== null && (
          <>
            <DropdownMenuItem asChild>
              <a href={benchApi.exportUrl(sessionId, "md")} download>
                <Download aria-hidden /> Export · Markdown (to read)
              </a>
            </DropdownMenuItem>
            <DropdownMenuItem asChild>
              <a href={benchApi.exportUrl(sessionId, "json")} download>
                <Download aria-hidden /> Export · JSON (complete, with the model calls)
              </a>
            </DropdownMenuItem>
            <DropdownMenuSeparator />
            <DropdownMenuItem
              disabled={busy || removing || !canAct}
              title={actionTitle(canAct, busy ? "Stop the session first" : "Delete this session, its notes and its answers (the runs stay)")}
              className="text-bad focus:text-bad"
              onSelect={() => {
                if (window.confirm("Delete this session, its notes and its answers? The runs and their model calls stay.")) onRemove(sessionId);
              }}
            >
              <Trash2 aria-hidden /> Delete this session
            </DropdownMenuItem>
          </>
        )}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
