"use client";

import { useCallback, useEffect, useId, useState, type KeyboardEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2, Sparkles, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { assistantApi, type Assistant, type SkillView, type ThreadFocus } from "@/lib/assistant";
import type { Dictionary } from "@/lib/i18n/fr";
import { cn } from "@/lib/utils";
import { focusKey } from "./subject-bar";

// The skills ship with the API (one SKILL.md each): they change with a deploy, never during a session.
const SKILLS_KEY = ["assistant-skills"] as const;
// What the composer holds while the `/` menu is open: a slash and the start of a command, nothing else yet.
const TYPING_COMMAND = /^\/([a-z_]*)$/;

// A message that starts with a command: `/point`, `/analyser FB-412`.
const COMMAND = /^\/([a-z_]+)(?=\s|$)/;

/**
 * The skill a `/command` starts, shown in the banner as the message leaves. The API sets it when the turn starts
 * (`prepare`, ADR-091), but the banner reads the thread's focus, re-read only when the turn ends: without this, it
 * kept the old skill through René's answer and switched after it. The focus read at the turn's end confirms it.
 */
export function useCommandSkill(threadId: string | null): (question: string) => void {
  const queryClient = useQueryClient();
  return useCallback(
    (question: string) => {
      const name = COMMAND.exec(question)?.[1];
      if (!name || threadId === null) return;
      const skill = queryClient.getQueryData<SkillView[]>(SKILLS_KEY)?.find((s) => s.command === `/${name}`);
      if (!skill) return;
      queryClient.setQueryData<ThreadFocus>(focusKey(threadId), (focus) => (focus ? { ...focus, skill } : focus));
    },
    [queryClient, threadId],
  );
}

/** The skills the composer's `/` menu offers (`GET /assistant/skills`), read once. */
export function useSkills(enabled: boolean) {
  return useQuery({
    queryKey: SKILLS_KEY,
    queryFn: assistantApi.skills,
    enabled,
    staleTime: Infinity,
    retry: false,
  });
}

export type SlashPicker = {
  open: boolean;
  listId: string;
  options: readonly SkillView[];
  active: number;
  activeId: string | undefined;
  status: "searching" | "failed" | "ready";
  choose: (skill: SkillView) => void;
  hover: (index: number) => void;
  /** ↑ ↓, Enter or Tab, Esc while the menu is open; true when the key was the menu's. */
  onKeyDown: (e: KeyboardEvent<HTMLTextAreaElement>) => boolean;
};

/**
 * The composer's `/` menu (ADR-091): while the whole message is a slash and the start of a command, the skills whose
 * command starts so, from the API. Choosing one writes its command and a space (`/organiser `): the PO may add a key
 * (`/organiser REQ-12`) and sends it as any message; the API reads the command in her message and starts the skill.
 * Only her typing opens it: René never starts a skill. Esc closes it until the slash is gone.
 */
export function useSlashPicker(value: string, onChange: (value: string) => void): SlashPicker {
  const listId = useId();
  const [closedAt, setClosedAt] = useState<string | null>(null); // the text Esc closed the menu on
  const [cursor, setCursor] = useState({ query: "", index: 0 });
  const typing = TYPING_COMMAND.test(value);
  const skills = useSkills(typing);
  const options = typing ? (skills.data ?? []).filter((s) => s.command.startsWith(value)) : [];
  // Closed by Esc until the text changes; a new query starts on its first row (no effect: derived from the text).
  const open = typing && closedAt !== value;
  const active = cursor.query === value ? Math.min(cursor.index, Math.max(options.length - 1, 0)) : 0;
  const setIndex = (index: number) => setCursor({ query: value, index });

  function choose(skill: SkillView) {
    onChange(`${skill.command} `);
  }

  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>): boolean {
    if (!open) return false;
    if (e.key === "Escape") {
      e.preventDefault();
      e.stopPropagation(); // the window's Esc (stop, then reduce) waits for the next press
      setClosedAt(value);
      return true;
    }
    const n = options.length;
    if (n === 0 || e.nativeEvent.isComposing) return false;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      setIndex((active + (e.key === "ArrowDown" ? 1 : n - 1)) % n);
      return true;
    }
    if ((e.key === "Enter" || e.key === "Tab") && !e.shiftKey) {
      e.preventDefault();
      choose(options[active]);
      return true;
    }
    return false;
  }

  return {
    open,
    listId,
    options,
    active,
    activeId: open && options.length > 0 ? `${listId}-${active}` : undefined,
    status: skills.isError ? "failed" : skills.isPending ? "searching" : "ready",
    choose,
    hover: setIndex,
    onKeyDown,
  };
}

/**
 * The `/` menu's list, above the composer, as the `@` picker's (mention-picker.tsx): a listbox the textarea points
 * into, one row per skill, its command (IBM Plex Mono), its title and its description. Neutral ink: code lists these.
 */
export function SlashList({ picker, t }: { picker: SlashPicker; t: Dictionary }) {
  const { open, options, active, activeId, listId, status } = picker;
  const s = t.chat.skill;

  useEffect(() => {
    if (activeId) document.getElementById(activeId)?.scrollIntoView({ block: "nearest" });
  }, [activeId]);

  if (!open) return null;
  return (
    <div className="absolute inset-x-0 bottom-full z-10 mb-2 overflow-hidden rounded-xl border bg-popover text-popover-foreground shadow-[0_8px_24px_-12px_rgb(0_0_0/0.25)] dark:shadow-[0_12px_32px_-12px_rgb(0_0_0/0.8)]">
      <ul id={listId} role="listbox" aria-label={s.menuLabel} className="scroll-thin max-h-[min(16rem,40vh)] overflow-y-auto p-1">
        {options.map((skill, i) => (
          <li
            key={skill.name}
            id={`${listId}-${i}`}
            role="option"
            aria-selected={i === active}
            onMouseDown={(e) => {
              e.preventDefault(); // the textarea keeps the focus and the caret
              picker.choose(skill);
            }}
            onMouseMove={() => i !== active && picker.hover(i)}
            className={cn("flex cursor-pointer flex-col gap-0.5 rounded-lg px-2 py-1.5 text-sm", i === active && "bg-muted")}
          >
            <span className="flex items-baseline gap-2">
              <span className="font-mono text-xs">{skill.command}</span>
              <span className="font-medium" lang="fr">
                {skill.title}
              </span>
            </span>
            <span className="text-xs text-muted-foreground" lang="fr">
              {skill.description}
            </span>
          </li>
        ))}
      </ul>
      {options.length === 0 && (
        <p role="status" className="flex items-center gap-2 px-3 py-2 text-xs text-muted-foreground">
          {status === "searching" && <Loader2 className="size-3.5 animate-spin" aria-hidden />}
          {status === "failed" ? s.failed : status === "searching" ? null : s.none}
        </p>
      )}
      <p className="border-t px-3 py-1 text-[11px] text-muted-foreground max-sm:sr-only">{s.keys}</p>
    </div>
  );
}

/**
 * « <titre> · Quitter » above the composer while the thread is in a skill (the focus's `skill`, read from the same query
 * as the subject bar, refreshed when a turn ends). « Quitter » calls `DELETE …/skill` (409 while a turn runs: the
 * button waits for the answer); the focus it returns replaces the cached one.
 */
export function SkillBanner({ assistant, t }: { assistant: Assistant; t: Dictionary }) {
  const { threadId, running } = assistant;
  const queryClient = useQueryClient();
  const s = t.chat.skill;
  const focus = useQuery({
    queryKey: focusKey(threadId ?? ""),
    queryFn: () => assistantApi.focus(threadId ?? ""),
    enabled: threadId !== null,
    retry: false,
  });
  const leave = useMutation({
    mutationFn: (id: string) => assistantApi.leaveSkill(id),
    onSuccess: (next, id) => queryClient.setQueryData<ThreadFocus>(focusKey(id), next),
  });
  const skill = threadId === null ? null : (focus.data?.skill ?? null);
  if (skill === null) return null;
  return (
    <div className="mb-2 flex flex-col gap-1">
      <p
        role="status"
        title={s.activeHint}
        className="flex items-center gap-2 rounded-lg border bg-muted/40 px-2.5 py-1 text-xs"
      >
        <Sparkles className="size-3.5 shrink-0 text-ai" aria-hidden />
        <span className="sr-only">{s.active} :</span>
        <span className="min-w-0 truncate font-medium" lang="fr">
          {skill.title}
        </span>
        <span className="font-mono text-[11px] text-muted-foreground">{skill.command}</span>
        <span aria-hidden className="text-muted-foreground">
          ·
        </span>
        <Button
          type="button"
          size="xs"
          variant="ghost"
          className="ml-auto"
          disabled={running || leave.isPending}
          onClick={() => threadId && leave.mutate(threadId)}
          aria-label={s.leaveLabel(skill.title)}
        >
          <X aria-hidden />
          {leave.isPending ? s.leaving : s.leave}
        </Button>
      </p>
      {leave.isError && <p className="px-1 text-[11px] text-warn">{s.leaveFailed}</p>}
    </div>
  );
}
