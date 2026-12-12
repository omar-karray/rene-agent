"use client";

import { useEffect, useRef, useState, type ReactElement } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Lock, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  assistantApi,
  type Assistant,
  type FocusItem,
  type FocusRef,
  type Ref,
  type Selection,
  type ThreadFocus,
} from "@/lib/assistant";
import type { Dictionary } from "@/lib/i18n/fr";
import { holder, removalStands } from "@/lib/subject-edit";
import { cn } from "@/lib/utils";
import { FadeRow } from "../fade-row";
import { KeyTitle } from "../object-chip";
import { ObjectHover } from "../object-hover";
import { useRefFace } from "./refs";

export const focusKey = (threadId: string) => ["assistant-focus", threadId] as const;

function same(a: FocusRef | null, b: FocusRef | null): boolean {
  return a !== null && b !== null && a.type === b.type && String(a.id) === String(b.id);
}

function bare({ type, id }: FocusRef): FocusRef {
  return { type, id };
}

/** A focus object as a chat ref; a module has no ref (its id is a key, not a number). */
function refOf(item: FocusRef): Ref | null {
  return item.type === "module" ? null : { type: item.type, id: Number(item.id) };
}

export type Subject = {
  /** The object the conversation is about, with its card; null: none chosen. */
  item: FocusItem | null;
  /** Makes `ref` the subject; a thread is created first when there is none. */
  choose: (ref: FocusRef) => void;
  clear: () => void;
  /** No chip may change the subject now: a turn runs (to choose), or an edit is on its way. */
  busy: boolean;
  /** The × waits: only an edit on its way (a turn running does not stop it). */
  clearing: boolean;
  /** The skill's mode when its skill holds the subject (`lib/subject-edit.ts`): the chip shows a lock, not ×. */
  heldBy: string | null;
  failed: string | null;
};

/**
 * The conversation's subject (ADR-061, amended 2026-12-07): read from the thread's focus, changed only by the PO (the
 * chips here, a key picked with `@`). An edit writes the focus (`PUT …/focus`) with René's working set sent back as it
 * was read: the PO changes the subject, never René's memory of its last list. Read again when a turn ends (a key
 * the PO wrote made its object the subject). Its × works during a turn too: the removal waits for the turn's end
 * (`lib/subject-edit.ts`); in a skill that holds its subject there is no ×.
 */
export function useSubject(assistant: Assistant): Subject {
  const { threadId, running, ensureThread } = assistant;
  const queryClient = useQueryClient();
  const focus = useQuery({
    queryKey: focusKey(threadId ?? ""),
    queryFn: () => assistantApi.focus(threadId ?? ""),
    enabled: threadId !== null,
    retry: false,
  });

  const edit = useMutation({
    mutationFn: async (primary: FocusRef | null) => {
      const id = await ensureThread();
      const kept = queryClient.getQueryData<ThreadFocus>(focusKey(id))?.working_set.map(bare) ?? [];
      return { id, focus: await assistantApi.setFocus(id, primary, kept) };
    },
    onSuccess: ({ id, focus: next }) => queryClient.setQueryData<ThreadFocus>(focusKey(id), next),
  });
  const { mutate } = edit;

  // A removal asked while a turn runs: the chip hides it at once; it is written once the focus is read after the turn,
  // if the subject is still the one removed (`lib/subject-edit.ts`).
  const [pending, setPending] = useState<FocusRef | null>(null);
  const pendingRef = useRef<FocusRef | null>(null);
  const wasRunning = useRef(running);
  useEffect(() => {
    if (wasRunning.current && !running && threadId) {
      void queryClient.invalidateQueries({ queryKey: focusKey(threadId) }).then(() => {
        const removed = pendingRef.current;
        if (removed === null) return;
        pendingRef.current = null;
        setPending(null);
        const now = queryClient.getQueryData<ThreadFocus>(focusKey(threadId))?.primary ?? null;
        if (removalStands(removed, now)) mutate(null);
      });
    }
    wasRunning.current = running;
  }, [running, threadId, queryClient, mutate]);

  const primary = focus.data?.primary ?? null;
  const held = holder(focus.data);
  const shown = threadId === null || (pending !== null && same(pending, primary)) ? null : primary;
  return {
    item: shown,
    choose: (ref) => edit.mutate(bare(ref)),
    clear: () => {
      if (held !== null || primary === null) return;
      if (!running) return edit.mutate(null);
      pendingRef.current = bare(primary);
      setPending(bare(primary));
    },
    busy: running || edit.isPending,
    clearing: edit.isPending,
    heldBy: held === null ? null : (held.mode ?? held.title),
    failed: edit.isError ? (edit.error instanceof Error ? edit.error.message : String(edit.error)) : null,
  };
}

/** The subject's words: its key, René's mark and title, or a module's type word and label. */
function SubjectFace({
  item,
  title,
  mark,
  po,
  t,
}: {
  item: FocusItem;
  title: string | null;
  mark: boolean;
  po: boolean;
  t: Dictionary;
}) {
  const ref = refOf(item);
  if (ref === null) {
    return (
      <span className="min-w-0 truncate font-medium" lang="fr">
        {t.chat.subject.types[item.type]} · {item.label ?? item.id}
      </span>
    );
  }
  return <KeyTitle value={ref} title={title} mark={mark} po={po} />;
}

function wordsOf(item: FocusItem, title: string | null): string {
  return [item.ref, title ?? item.label].filter(Boolean).join(" · ");
}

/** Wraps a chip in its object's card (object-hover.tsx) when it has one; a module has none: its words say it all. */
function Hover({ value, hint, children }: { value: Ref | null; hint: string; children: ReactElement }) {
  return value ? (
    <ObjectHover value={value} hint={hint}>
      {children}
    </ObjectHover>
  ) : (
    children
  );
}

/**
 * « Sujet », above the composer: one solid chip, the subject (its × clears it); one dashed chip « À
 * l'écran », the object open on the page when it is not the subject: a click makes it the subject, its × stops
 * sending it with the next messages until another object is opened (`onDismissScreen`). Nothing when there is neither.
 * The chips sit on one line that scrolls sideways, so a long title never pushes the composer down. Each chip shows its
 * object's card on hover and focus (TU.9), in place of the browser's tooltip.
 * While a turn runs the × still takes the subject off (written at the turn's end) and « À l'écran » waits; in a skill
 * that holds its subject a lock stands for the ×, its reason in its tooltip, and « À l'écran » cannot replace it.
 */
export function SubjectBar({
  subject,
  selection,
  onDismissScreen,
  t,
}: {
  subject: Subject;
  selection: Selection | null;
  onDismissScreen?: () => void;
  t: Dictionary;
}) {
  const { item } = subject;
  const screen: Ref | null = selection && !same(selection, item) ? { type: selection.type, id: selection.id } : null;
  const subjectRef = item && refOf(item);
  const subjectFace = useRefFace(subjectRef, item?.label ?? null);
  const subjectTitle = subjectFace.title;
  const screenFace = useRefFace(screen);
  const screenTitle = screenFace.title;
  if (!item && !screen) return null;

  const subjectWords = item ? wordsOf(item, subjectTitle) : "";
  const screenWords = screen ? [t.chat.refTitles[screen.type](screen.id), screenTitle].filter(Boolean).join(" — ") : "";

  return (
    <div className="mb-3 flex min-w-0 items-center gap-1.5 text-xs" role="group" aria-label={t.chat.subject.label}>
      <span className="shrink-0 text-muted-foreground" title={t.chat.subject.hint}>
        {t.chat.subject.label}
      </span>
      <FadeRow
        as="div"
        align="start"
        deps={`${item?.ref ?? ""}|${screen ? `${screen.type}:${screen.id}` : ""}`}
        className="flex-1 gap-1.5 text-inherit"
      >
        {item && (
          // The card opens on the chip's hover and when its × takes the focus (focus events bubble to the chip).
          <Hover value={subjectRef} hint={subject.heldBy !== null ? t.chat.subject.held(subject.heldBy) : t.chat.subject.hint}>
            <span className="inline-flex h-6 max-w-64 min-w-0 shrink-0 items-baseline gap-1 rounded-md border border-foreground/25 bg-muted pl-1.5 leading-[22px] whitespace-nowrap">
              <SubjectFace item={item} title={subjectTitle} mark={subjectFace.mark} po={subjectFace.po} t={t} />
              {subject.heldBy !== null ? (
                <span
                  className="inline-flex size-6 shrink-0 items-center justify-center self-center text-muted-foreground"
                  role="img"
                  aria-label={t.chat.subject.held(subject.heldBy)}
                  title={t.chat.subject.held(subject.heldBy)}
                >
                  <Lock className="size-3" aria-hidden />
                </span>
              ) : (
                <Button
                  type="button"
                  variant="ghost"
                  size="icon-xs"
                  className="shrink-0 self-center text-muted-foreground"
                  disabled={subject.clearing}
                  onClick={subject.clear}
                  aria-label={t.chat.subject.clear(subjectWords)}
                >
                  <X aria-hidden />
                </Button>
              )}
            </span>
          </Hover>
        )}
        {screen && (
          <span
            className={cn(
              "inline-flex h-6 max-w-56 min-w-0 shrink-0 items-center rounded-md border border-dashed text-muted-foreground",
              !onDismissScreen && "pr-1.5",
            )}
          >
            <Hover value={screen} hint={t.chat.subject.choose(screenWords)}>
              <button
                type="button"
                disabled={subject.busy || subject.heldBy !== null}
                onClick={() => subject.choose(screen)}
                aria-label={t.chat.subject.choose(screenWords)}
                className="inline-flex h-full min-w-0 items-baseline gap-1 rounded-md pl-1.5 leading-[22px] whitespace-nowrap outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50 disabled:cursor-not-allowed"
              >
                <span className="shrink-0">{t.chat.subject.screen}</span>
                <KeyTitle value={screen} title={screenTitle} mark={screenFace.mark} po={screenFace.po} />
              </button>
            </Hover>
            {onDismissScreen && (
              <Button
                type="button"
                variant="ghost"
                size="icon-xs"
                className="shrink-0 text-muted-foreground"
                onClick={onDismissScreen}
                aria-label={t.chat.subject.dismiss(screenWords)}
                title={t.chat.subject.dismiss(screenWords)}
              >
                <X aria-hidden />
              </Button>
            )}
          </span>
        )}
      </FadeRow>
      {subject.failed && (
        <span className="text-bad" role="status" title={subject.failed}>
          {t.chat.subject.failed}
        </span>
      )}
    </div>
  );
}
