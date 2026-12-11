"use client";

import { useEffect, useMemo, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Copy, History, Loader2, Pencil, Search, Trash2, X } from "lucide-react";
import { ReneMark } from "@/components/kit/rene-mark";
import { useLocale } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { assistantApi, TITLE_MAX, type Assistant, type AssistantEvent, type ThreadSummary } from "@/lib/assistant";
import type { Dictionary } from "@/lib/i18n/fr";
import { calendarDaysBetween, DICTIONARIES, formatAgo, formatDateTime, type Locale } from "@/lib/i18n/locale";
import { headerTitle } from "@/lib/skill-switch";
import { cn } from "@/lib/utils";
import { useSkills } from "./skill-bar";
import { focusKey } from "./subject-bar";

/*
 * René's conversations (owner, 2026-12-04), as in the Claude Code extension: a clock button beside « Nouvelle
 * conversation » opens the list inside the frame (the product's window or the console's panel), over the thread,
 * which stays mounted underneath. A search (debounced), the conversations grouped by when they last moved, each
 * with its title, how long ago, its number of exchanges, and a « console » tag when it was started there. Open one,
 * rename it in place, or delete it (its text is erased everywhere, api/app/assistant/threads.py). Arrows move in
 * the list, Enter opens, Esc closes. Titles, groups and times are code's: the API cuts the title, this file counts
 * the days.
 */

const KEY = ["assistant-threads"] as const;
const DEBOUNCE_MS = 200;
type Group = keyof Dictionary["chat"]["history"]["groups"];
const GROUPS: readonly Group[] = ["today", "yesterday", "week", "older"];

/** Which group a conversation falls in, by calendar days in the browser's time zone. */
export function groupOf(iso: string, now: Date): Group {
  const days = calendarDaysBetween(new Date(iso), now);
  return days <= 0 ? "today" : days === 1 ? "yesterday" : days < 7 ? "week" : "older";
}

/** The history, newest activity first; `q` filters it on the API (title or text, case and accents ignored). */
export function useThreadHistory(q: string, enabled = true) {
  return useQuery({ queryKey: [...KEY, q], queryFn: () => assistantApi.threads(q), enabled, staleTime: 10_000 });
}

/**
 * The current conversation's title, for the frame's header; null before its first question. A conversation named by a
 * skill's command (« /analyser ») follows the active skill (`headerTitle`): never the command of a skill René left.
 */
export function useThreadTitle(threadId: string | null): string | null {
  const on = threadId !== null;
  const list = useThreadHistory("", on);
  const skills = useSkills(on).data ?? [];
  const focus = useQuery({
    queryKey: focusKey(threadId ?? ""),
    queryFn: () => assistantApi.focus(threadId ?? ""),
    enabled: on,
    retry: false,
  });
  const title = list.data?.find((t) => t.id === threadId)?.title ?? null;
  return headerTitle(title, skills, focus.data?.skill ?? null);
}

/** For a frame's `onEvent`: the history moves when a question is recorded (its title) and when a turn ends. */
export function useHistorySync(): (event: AssistantEvent) => void {
  const queryClient = useQueryClient();
  return useMemo(
    () => (event: AssistantEvent) => {
      if (event.type === "user" || event.type === "done") void queryClient.invalidateQueries({ queryKey: KEY });
    },
    [queryClient],
  );
}

/**
 * A frame's header: « René · <the conversation's title> » in the product's window (TU.13), cut with « … » and whole on
 * hover, « René » alone before the first question. The console's bench shows the thread id instead (`show="id"`):
 * that is what a conversation is benched by (TC.31). Both keep the button that copies the id (owner, 2026-12-07).
 */
export function ChatTitle({ threadId, show = "title", t }: { threadId: string | null; show?: "title" | "id"; t: Dictionary }) {
  const title = useThreadTitle(show === "title" ? threadId : null);
  const label = show === "id" ? threadId : title;
  return (
    <h2 className="flex min-w-0 flex-1 items-center gap-1.5 text-sm">
      <ReneMark size={16} />
      <span className="shrink-0 font-semibold">{t.chat.title}</span>
      {threadId && label && (
        <>
          <span aria-hidden className="shrink-0 text-muted-foreground">
            ·
          </span>
          {show === "id" ? (
            <span className="min-w-0 truncate font-mono text-xs text-foreground/80" title={label}>
              {label}
            </span>
          ) : (
            <span className="min-w-0 truncate text-foreground/80" title={label} lang="fr">
              {label}
            </span>
          )}
        </>
      )}
      {threadId && <CopyThreadId threadId={threadId} t={t} />}
    </h2>
  );
}

const COPIED_MS = 1500;

/** Copies the whole thread id; a check mark for a moment once it is in the clipboard. */
function CopyThreadId({ threadId, t }: { threadId: string; t: Dictionary }) {
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    if (!copied) return;
    const timer = setTimeout(() => setCopied(false), COPIED_MS);
    return () => clearTimeout(timer);
  }, [copied]);
  const label = copied ? t.chat.threadIdCopied : t.chat.copyThreadId;
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <Button
          variant="ghost"
          size="icon-sm"
          className="size-6 shrink-0 text-muted-foreground"
          aria-label={label}
          onClick={() => void navigator.clipboard.writeText(threadId).then(() => setCopied(true))}
        >
          {copied ? <Check className="size-3.5" aria-hidden /> : <Copy className="size-3.5" aria-hidden />}
        </Button>
      </TooltipTrigger>
      <TooltipContent>{label}</TooltipContent>
    </Tooltip>
  );
}

/** The clock button that opens the list, beside « Nouvelle conversation ». */
export function HistoryButton({ open, onToggle, t }: { open: boolean; onToggle: () => void; t: Dictionary }) {
  return (
    <Button
      variant="ghost"
      size="icon-sm"
      onClick={onToggle}
      aria-expanded={open}
      aria-controls="chat-history"
      aria-label={t.chat.history.open}
      title={t.chat.history.open}
      className={cn(open && "bg-muted text-foreground")}
    >
      <History aria-hidden />
    </Button>
  );
}

/**
 * The list, over the thread (the parent is `relative`). `onOpened` runs once another conversation is current (the
 * frame puts the cursor in the composer); `onCleared` when the current one was deleted (the frame clears its draft).
 */
export function ChatHistory({
  assistant,
  onClose,
  onOpened,
  onCleared,
}: {
  assistant: Assistant;
  onClose: () => void;
  onOpened: () => void;
  onCleared: () => void;
}) {
  const locale = useLocale();
  const t = DICTIONARIES[locale];
  const h = t.chat.history;
  const queryClient = useQueryClient();
  const [typed, setTyped] = useState("");
  const [q, setQ] = useState("");
  const [renaming, setRenaming] = useState<string | null>(null);
  const [confirming, setConfirming] = useState<string | null>(null);
  const [failure, setFailure] = useState<string | null>(null);
  const [opening, setOpening] = useState<string | null>(null);
  const list = useRef<HTMLUListElement>(null);
  const search = useRef<HTMLInputElement>(null);
  const now = useMemo(() => new Date(), []); // the panel's « now », fixed while it is open

  useEffect(() => {
    const timer = window.setTimeout(() => setQ(typed.trim()), DEBOUNCE_MS);
    return () => window.clearTimeout(timer);
  }, [typed]);
  useEffect(() => search.current?.focus(), []);

  const threads = useThreadHistory(q);
  const refresh = () => queryClient.invalidateQueries({ queryKey: KEY });
  const fail = (e: unknown) => setFailure(`${h.actionFailed} ${e instanceof Error ? e.message : String(e)}`);

  const rename = useMutation({
    mutationFn: ({ id, title }: { id: string; title: string }) => assistantApi.rename(id, title),
    onSuccess: () => {
      setRenaming(null);
      void refresh();
    },
    onError: fail,
  });
  const remove = useMutation({
    mutationFn: (id: string) => assistantApi.remove(id),
    onSuccess: (_, id) => {
      setConfirming(null);
      if (id === assistant.threadId) {
        assistant.reset();
        onCleared();
      }
      void refresh();
    },
    onError: fail,
  });

  async function open(id: string) {
    setFailure(null);
    setOpening(id);
    const done = await assistant.open(id).catch(() => false);
    setOpening(null);
    if (!done) {
      fail(new Error(h.failed));
      void refresh();
      return;
    }
    onClose();
    onOpened();
  }

  /** Arrows move between the rows (from the search field too); Esc closes, unless an edit takes it first. */
  function onKeyDown(e: KeyboardEvent<HTMLDivElement>) {
    if (e.key === "Escape") {
      e.preventDefault();
      e.stopPropagation(); // the frame's own Esc (stop, reduce) is not for this
      onClose();
      return;
    }
    if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return;
    if (e.target instanceof HTMLInputElement && e.target !== search.current) return; // a rename field
    const rows = Array.from(list.current?.querySelectorAll<HTMLButtonElement>("[data-history-row]") ?? []);
    if (rows.length === 0) return;
    e.preventDefault();
    const at = rows.indexOf(document.activeElement as HTMLButtonElement);
    if (at === -1) return rows[e.key === "ArrowDown" ? 0 : rows.length - 1].focus();
    const next = at + (e.key === "ArrowDown" ? 1 : -1);
    if (next < 0) return search.current?.focus();
    rows[Math.min(next, rows.length - 1)].focus();
  }

  const groups = GROUPS.map((g) => ({
    group: g,
    rows: (threads.data ?? []).filter((thread) => groupOf(thread.updated_at, now) === g),
  })).filter((g) => g.rows.length > 0);

  return (
    <div
      id="chat-history"
      role="region"
      aria-label={h.title}
      onKeyDown={onKeyDown}
      className="absolute inset-0 z-10 flex flex-col bg-background"
    >
      <div className="flex items-center gap-2 border-b px-3 py-2">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute top-1/2 left-2.5 size-3.5 -translate-y-1/2 text-muted-foreground" aria-hidden />
          <input
            ref={search}
            type="search"
            value={typed}
            onChange={(e) => setTyped(e.target.value)}
            placeholder={h.search}
            aria-label={h.search}
            aria-describedby="chat-history-keys"
            className="h-8 w-full rounded-lg border bg-transparent pr-2.5 pl-8 text-sm outline-none placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50"
          />
        </div>
        <Button variant="ghost" size="icon-sm" onClick={onClose} aria-label={h.close} title={h.close}>
          <X aria-hidden />
        </Button>
      </div>
      <p id="chat-history-keys" className="sr-only">
        {h.keys}
      </p>
      {failure && (
        <p role="alert" className="border-b border-bad-line bg-bad-subtle px-4 py-2 text-xs text-bad">
          {failure}
        </p>
      )}

      <div className="scroll-thin min-h-0 flex-1 overflow-y-auto px-2 py-2">
        {threads.isPending ? (
          <p className="flex items-center gap-2 px-2 py-3 text-xs text-muted-foreground">
            <Loader2 className="size-3.5 animate-spin" aria-hidden /> {h.loading}
          </p>
        ) : threads.isError ? (
          <p className="px-2 py-3 text-xs text-bad">{h.failed}</p>
        ) : groups.length === 0 ? (
          <p className="px-2 py-3 text-sm text-muted-foreground">{q ? h.noMatch(q) : h.empty}</p>
        ) : (
          <ul ref={list} className="flex flex-col gap-3">
            {groups.map(({ group, rows }) => (
              <li key={group}>
                <p className="px-2 pb-1 text-[11px] font-medium tracking-wide text-muted-foreground uppercase">
                  {h.groups[group]}
                </p>
                <ul className="flex flex-col gap-0.5">
                  {rows.map((thread) => (
                    <Row
                      key={thread.id}
                      thread={thread}
                      current={thread.id === assistant.threadId}
                      busy={thread.id === assistant.threadId && assistant.running}
                      opening={opening === thread.id}
                      now={now}
                      locale={locale}
                      t={t}
                      renaming={renaming === thread.id}
                      confirming={confirming === thread.id}
                      onOpen={() => void open(thread.id)}
                      onRename={() => {
                        setFailure(null);
                        setConfirming(null);
                        setRenaming(thread.id);
                      }}
                      onRenamed={(title) =>
                        title === thread.title ? setRenaming(null) : rename.mutate({ id: thread.id, title })
                      }
                      onCancel={() => {
                        setRenaming(null);
                        setConfirming(null);
                      }}
                      onRemove={() => {
                        setFailure(null);
                        setRenaming(null);
                        setConfirming(thread.id);
                      }}
                      onConfirm={() => remove.mutate(thread.id)}
                      saving={(rename.isPending && rename.variables?.id === thread.id) || (remove.isPending && remove.variables === thread.id)}
                    />
                  ))}
                </ul>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}

function Row({
  thread,
  current,
  busy,
  opening,
  now,
  locale,
  t,
  renaming,
  confirming,
  saving,
  onOpen,
  onRename,
  onRenamed,
  onCancel,
  onRemove,
  onConfirm,
}: {
  thread: ThreadSummary;
  current: boolean;
  busy: boolean;
  opening: boolean;
  now: Date;
  locale: Locale;
  t: Dictionary;
  renaming: boolean;
  confirming: boolean;
  saving: boolean;
  onOpen: () => void;
  onRename: () => void;
  onRenamed: (title: string) => void;
  onCancel: () => void;
  onRemove: () => void;
  onConfirm: () => void;
}) {
  const h = t.chat.history;
  const meta: ReactNode = (
    <span className="flex min-w-0 items-center gap-1.5 text-[11px] text-muted-foreground">
      <time dateTime={thread.updated_at} title={formatDateTime(thread.updated_at, locale) ?? undefined}>
        {formatAgo(thread.updated_at, now, locale)}
      </time>
      <span aria-hidden>·</span>
      <span>{h.exchanges(thread.turns)}</span>
      {thread.origin === "console" && (
        <span title={h.consoleTitle} className="rounded border border-dashed px-1 font-mono text-[10px] leading-4">
          {h.console}
        </span>
      )}
    </span>
  );

  if (renaming) {
    return (
      <li className="rounded-lg bg-muted/60 px-2 py-1.5">
        <RenameField title={thread.title} saving={saving} t={t} onSave={onRenamed} onCancel={onCancel} />
        <div className="mt-1 px-1">{meta}</div>
      </li>
    );
  }

  if (confirming) {
    return (
      <li role="alertdialog" aria-label={h.confirm} className="rounded-lg border border-bad-line bg-bad-subtle px-3 py-2">
        <p className="truncate text-sm font-medium" lang="fr">
          {thread.title}
        </p>
        <p className="mt-1 text-xs text-bad">{h.confirm}</p>
        <div className="mt-2 flex justify-end gap-1.5">
          <Button size="sm" variant="ghost" onClick={onCancel} autoFocus>
            {h.cancel}
          </Button>
          <Button size="sm" variant="destructive" onClick={onConfirm} disabled={saving}>
            {saving && <Loader2 className="animate-spin" aria-hidden />}
            {h.confirmYes}
          </Button>
        </div>
      </li>
    );
  }

  return (
    <li className="group relative">
      <button
        type="button"
        data-history-row
        onClick={onOpen}
        aria-current={current ? "true" : undefined}
        title={current ? `${thread.title} — ${h.current}` : thread.title}
        className={cn(
          "flex w-full flex-col items-start gap-0.5 rounded-lg py-2 pr-16 pl-3 text-left transition-colors outline-none hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring/50",
          current && "bg-muted",
        )}
      >
        <span className="flex w-full min-w-0 items-center gap-1.5">
          {current && <span aria-hidden className="size-1.5 shrink-0 rounded-full bg-foreground" />}
          <span className="min-w-0 truncate text-sm font-medium" lang="fr">
            {thread.title}
          </span>
          {opening && <Loader2 className="size-3.5 shrink-0 animate-spin text-muted-foreground" aria-hidden />}
        </span>
        {meta}
      </button>
      <span className="absolute top-1/2 right-1.5 flex -translate-y-1/2 items-center opacity-0 transition-opacity group-hover:opacity-100 group-focus-within:opacity-100">
        <Button variant="ghost" size="icon-xs" onClick={onRename} aria-label={h.renameOf(thread.title)} title={h.rename}>
          <Pencil aria-hidden />
        </Button>
        <Button
          variant="ghost"
          size="icon-xs"
          onClick={onRemove}
          disabled={busy}
          aria-label={h.removeOf(thread.title)}
          title={busy ? h.removeBusy : h.remove}
          className="hover:text-bad"
        >
          <Trash2 aria-hidden />
        </Button>
      </span>
    </li>
  );
}

function RenameField({
  title,
  saving,
  t,
  onSave,
  onCancel,
}: {
  title: string;
  saving: boolean;
  t: Dictionary;
  onSave: (title: string) => void;
  onCancel: () => void;
}) {
  const h = t.chat.history;
  const [value, setValue] = useState(title);
  const field = useRef<HTMLInputElement>(null);
  useEffect(() => field.current?.select(), []);
  const clean = value.replace(/\s+/g, " ").trim();
  const save = () => (clean ? onSave(clean) : onCancel());
  return (
    <input
      ref={field}
      value={value}
      maxLength={TITLE_MAX + 20}
      disabled={saving}
      aria-label={h.renameField}
      title={h.renameHint}
      aria-invalid={clean.length > TITLE_MAX}
      onChange={(e) => setValue(e.target.value)}
      onBlur={save}
      onKeyDown={(e) => {
        if (e.key === "Enter") {
          e.preventDefault();
          save();
        } else if (e.key === "Escape") {
          e.preventDefault();
          e.stopPropagation(); // cancels the edit, not the panel
          onCancel();
        }
      }}
      lang="fr"
      className="h-8 w-full rounded-md border bg-background px-2 text-sm font-medium outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 aria-invalid:border-bad"
    />
  );
}
