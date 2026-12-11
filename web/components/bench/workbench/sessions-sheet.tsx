"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Check, Copy, Download, LoaderCircle, MoreHorizontal, Pencil, Text, Trash2 } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { actionTitle, READ_ONLY_TITLE } from "@/lib/account";
import { ofSession, type SessionActivity } from "@/lib/bench-activity";
import { freeSlot, type ChatIds } from "@/lib/bench-chats";
import { sessionFigures, shownIn as chatOf } from "@/lib/bench-sessions";
import { cn } from "@/lib/utils";
import { READ_ONLY_HOVER, useCanAct } from "@/app/console/_components/can-act";
import { benchApi, type SessionRow } from "../api";
import { BENCH } from "../dictionary";
import { GradeIcon } from "../grading/grade-icon";
import { SessionEdit } from "./session-edit";
import { SlotMark } from "./chat-session";
import { ActionHint } from "../action-hint";

const W = BENCH.workbench.sessionsSheet;
const COPIED_MS = 1500;
const WHEN = new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeStyle: "short" });

/*
 * « Edit sessions » (the owner's round 1, 2026-12-11): every session of the set, in a side sheet, newest worked on first
 * (the API's order). Each says its name and description, its model and mode, when it was made, where it runs, and its
 * results as the API counts them (answered of the set, not answered, code's verdicts, the PO's grades and their mean).
 * Each opens in chat A or chat B (never in both: the other chat's session is offered disabled), and from its « ⋯ » is renamed and described in place, copied, exported, or deleted
 * after a confirmation in its own row (a running session is stopped first). The figures move as the list is read again.
 */

export function SessionsSheet({
  open,
  onOpenChange,
  setName,
  sessions,
  activity,
  inChat,
  onOpen,
  onRemoved,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  setName: string;
  sessions: SessionRow[];
  activity: readonly SessionActivity[];
  /** The session each chat shows. */
  inChat: ChatIds;
  /** « Open in a chat »: the first free chat shows it. */
  onOpen: (id: number) => void;
  /** A session deleted: a chat showing it shows none. */
  onRemoved: (id: number) => void;
}) {
  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent side="right" className="w-full gap-0 sm:max-w-xl">
        <SheetHeader className="border-b">
          <SheetTitle>{W.title}</SheetTitle>
          <SheetDescription>{W.lead(setName, sessions.length)}</SheetDescription>
        </SheetHeader>
        <ol className="scroll-thin min-h-0 flex-1 space-y-2 overflow-y-auto p-4" aria-label={W.title}>
          {sessions.length === 0 && <li className="text-sm text-muted-foreground">{W.none}</li>}
          {sessions.map((s) => (
            <SessionItem key={s.id} row={s} activity={activity} inChat={inChat} onOpen={onOpen} onRemoved={onRemoved} />
          ))}
        </ol>
      </SheetContent>
    </Sheet>
  );
}

/** One session of the sheet: what it is, its figures, its actions (exported for its render check). */
export function SessionItem({
  row,
  activity,
  inChat,
  onOpen,
  onRemoved,
}: {
  row: SessionRow;
  activity: readonly SessionActivity[];
  inChat: ChatIds;
  /** « Open in a chat »: the first free chat shows it. */
  onOpen: (id: number) => void;
  onRemoved: (id: number) => void;
}) {
  const queryClient = useQueryClient();
  const canAct = useCanAct();
  const [editing, setEditing] = useState<"name" | "description" | null>(null);
  const [confirming, setConfirming] = useState(false);
  const [copied, setCopied] = useState<string | null>(null);
  useEffect(() => {
    if (copied === null) return;
    const timer = setTimeout(() => setCopied(null), COPIED_MS);
    return () => clearTimeout(timer);
  }, [copied]);
  const live = ofSession(activity, row.id);
  const running = row.state === "running" || live.queued + live.running > 0;
  const remove = useMutation({
    mutationFn: () => benchApi.remove(row.id),
    onSuccess: () => {
      onRemoved(row.id);
      void queryClient.invalidateQueries({ queryKey: ["bench", "sessions"] });
    },
  });
  const copy = (text: string, what: string) =>
    void navigator.clipboard
      .writeText(text)
      .then(() => setCopied(what))
      .catch(() => undefined); // the clipboard refused (permissions): nothing to say
  const f = sessionFigures(row);
  const shownIn = chatOf(row.id, inChat);
  const free = freeSlot(inChat);

  return (
    <li className="space-y-1.5 rounded-lg border p-3 text-xs" aria-label={row.name}>
      <div className="flex min-w-0 items-center gap-2">
        {editing === "name" ? (
          <SessionEdit session={row} field="name" onDone={() => setEditing(null)} />
        ) : (
          <span className="min-w-0 truncate font-mono text-sm" title={row.name}>
            {row.name}
          </span>
        )}
        <span className="shrink-0 font-mono text-[11px] text-muted-foreground">#{row.id}</span>
        {shownIn !== null && (
          <span className="flex shrink-0 items-center gap-1 rounded border px-1.5 py-0.5 font-mono text-[10px] leading-none text-muted-foreground">
            <SlotMark slot={shownIn} className="inline-block size-2 shrink-0 rounded-[2px]" />
            {W.shownIn(shownIn)}
          </span>
        )}
        <span className="ml-auto flex shrink-0 items-center gap-1">
          <ActionHint hint={shownIn !== null ? W.alreadyIn(shownIn) : free === null ? W.full : W.openInHint(free)}>
            <Button
              size="xs"
              variant="outline"
              disabled={shownIn !== null || free === null}
              className={READ_ONLY_HOVER}
              onClick={() => onOpen(row.id)}
            >
              {W.openIn}
            </Button>
          </ActionHint>
          <DropdownMenu modal={false}>
            <DropdownMenuTrigger asChild>
              <ActionHint hint={copied ? W.copied(copied) : W.menu(row.name)}>
                <Button size="icon-xs" variant="ghost" aria-live="polite" aria-label={copied ? W.copied(copied) : W.menu(row.name)}>
                  {remove.isPending ? <LoaderCircle className="animate-spin" aria-hidden /> : copied ? <Check aria-hidden /> : <MoreHorizontal aria-hidden />}
                </Button>
              </ActionHint>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="w-64">
              <ActionHint hint={actionTitle(canAct, W.renameHint)} wrap>
                <DropdownMenuItem disabled={!canAct} onSelect={() => setEditing("name")}>
                  <Pencil aria-hidden /> {W.rename}
                </DropdownMenuItem>
              </ActionHint>
              <ActionHint hint={actionTitle(canAct, W.describeHint)} wrap>
                <DropdownMenuItem disabled={!canAct} onSelect={() => setEditing("description")}>
                  <Text aria-hidden /> {row.description ? W.editDescription : W.describe}
                </DropdownMenuItem>
              </ActionHint>
              <DropdownMenuSeparator />
              <DropdownMenuItem onSelect={() => copy(String(row.id), W.idWord)}>
                <Copy aria-hidden /> {W.copyId}
              </DropdownMenuItem>
              <DropdownMenuItem onSelect={() => copy(row.name, W.nameWord)}>
                <Copy aria-hidden /> {W.copyName}
              </DropdownMenuItem>
              <DropdownMenuItem asChild>
                <a href={benchApi.exportUrl(row.id, "md")} download>
                  <Download aria-hidden /> {W.exportMd}
                </a>
              </DropdownMenuItem>
              <DropdownMenuItem asChild>
                <a href={benchApi.exportUrl(row.id, "json")} download>
                  <Download aria-hidden /> {W.exportJson}
                </a>
              </DropdownMenuItem>
              <DropdownMenuSeparator />
              <ActionHint hint={!canAct ? READ_ONLY_TITLE : running ? W.stopFirst : W.deleteHint} wrap>
                <DropdownMenuItem
                  disabled={!canAct || running}
                  className="text-bad focus:text-bad"
                  onSelect={() => setConfirming(true)}
                >
                  <Trash2 aria-hidden /> {W.delete}
                </DropdownMenuItem>
              </ActionHint>
            </DropdownMenuContent>
          </DropdownMenu>
        </span>
      </div>

      {editing === "description" ? (
        <SessionEdit session={row} field="description" onDone={() => setEditing(null)} />
      ) : (
        row.description && <p className="text-muted-foreground">{row.description}</p>
      )}

      <p className="flex flex-wrap gap-x-2 text-muted-foreground">
        <span className="font-mono text-[11px]">
          {row.provider} · {row.model}
        </span>
        <span>{row.recorded ? BENCH.common.recorded : BENCH.common.mode[row.mode]}</span>
        <span>{W.created(WHEN.format(new Date(row.created_at)))}</span>
        <span>{BENCH.common.state[row.state]}</span>
      </p>

      <dl className="grid grid-cols-2 gap-x-4 gap-y-1 rounded-md bg-muted/50 px-2.5 py-2 tabular-nums sm:grid-cols-4">
        <Figure label={W.answered} value={`${f.answered}/${f.questions}`} note={f.notAnswered ? W.notAnswered(f.notAnswered) : null} />
        <Figure label={W.code} value={W.codeLine(f.passed, f.partial, f.failed)} />
        <Figure label={W.graded} value={`${f.graded}/${f.answered}`} />
        <Figure
          label={W.mean}
          value={
            f.mean === null ? (
              BENCH.common.none
            ) : (
              <span className="inline-flex items-center gap-1">
                <GradeIcon value={Math.round(f.mean)} toned />
                {f.mean.toFixed(1)}
              </span>
            )
          }
        />
      </dl>

      {confirming && (
        <div role="alertdialog" aria-label={W.confirmLabel(row.name)} className="flex flex-wrap items-center gap-2 rounded-md border border-bad/40 px-2.5 py-2">
          <p className="min-w-0 flex-1">{W.confirm(row.name)}</p>
          <Button size="xs" variant="ghost" autoFocus onClick={() => setConfirming(false)}>
            {W.cancel}
          </Button>
          <ActionHint hint={running ? W.stopFirst : undefined}>
            <Button
              size="xs"
              variant="destructive"
              disabled={remove.isPending || running}
              className={cn(running && READ_ONLY_HOVER)}
              onClick={() => remove.mutate()}
            >
              {remove.isPending ? <LoaderCircle className="animate-spin" aria-hidden /> : <Trash2 aria-hidden />} {W.delete}
            </Button>
          </ActionHint>
        </div>
      )}
      {remove.error && <p className="text-bad">{remove.error.message}</p>}
    </li>
  );
}

function Figure({ label, value, note = null }: { label: string; value: ReactNode; note?: string | null }) {
  return (
    <div className="min-w-0">
      <dt className="text-[11px] text-muted-foreground">{label}</dt>
      <dd className="font-mono text-sm">{value}</dd>
      {note && <dd className="text-[11px] text-warn">{note}</dd>}
    </div>
  );
}
