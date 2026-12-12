"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronDown, LogOut, Pin, PinOff } from "lucide-react";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { ApiError } from "@/lib/api";
import { assistantApi, type Assistant, type ThreadFocus } from "@/lib/assistant";
import type { Dictionary } from "@/lib/i18n/fr";
import { choiceOf, skillChip, skillErrorKind, type SkillChipView, type SkillErrorKind, type SkillPending } from "@/lib/skill-chip";
import { cn } from "@/lib/utils";
import { useSkills } from "./skill-bar";
import { COMPACT_WORDS, SkillIcon } from "./skill-icons";
import { focusKey } from "./subject-bar";

/*
 * The skill chip (rev 2 layer 5, plan L6.1), beside the model chip under the composer: the thread's skill, one click to
 * choose another (`POST …/skill`), a pin to keep it (`PATCH …/skill`), « Quitter » (`DELETE …/skill`; the routes are
 * `lib/skill-switch.ts`). It replaces the banner that sat above the composer. The rules (states, words, the calm line)
 * are `lib/skill-chip.ts`. A change René's code makes in a turn reaches it through the stream (`chat-context.tsx`).
 * Neutral ink: the skill is a method René follows; violet stays for what the model writes.
 */

export type SkillChipModel = {
  view: SkillChipView;
  current: string | null;
  choose: (name: string) => void;
  pin: (pinned: boolean) => void;
  leave: () => void;
};

function errorKind(e: unknown): SkillErrorKind {
  return skillErrorKind(e instanceof ApiError ? e.status : null);
}

/** The chip's state: the thread's focus (the subject bar's query), the skills' list, and the three changes. */
export function useSkillChip(assistant: Assistant, t: Dictionary): SkillChipModel {
  const { threadId, running, ensureThread } = assistant;
  const queryClient = useQueryClient();
  const [error, setError] = useState<SkillErrorKind | null>(null);
  const focus = useQuery({
    queryKey: focusKey(threadId ?? ""),
    queryFn: () => assistantApi.focus(threadId ?? ""),
    enabled: threadId !== null,
    retry: false,
  });
  const skills = useSkills(true);
  const read = threadId !== null && focus.data ? focus.data : null;
  const skill = read?.skill ?? null;

  const handlers = {
    onMutate: () => setError(null),
    onSuccess: ({ id, next }: { id: string; next: ThreadFocus }) => queryClient.setQueryData<ThreadFocus>(focusKey(id), next),
    onError: (e: unknown) => setError(errorKind(e)),
  };
  const start = useMutation({
    mutationFn: async (name: string) => {
      const id = await ensureThread();
      return { id, next: await assistantApi.startSkill(id, name) };
    },
    ...handlers,
  });
  const leave = useMutation({
    mutationFn: async (id: string) => ({ id, next: await assistantApi.leaveSkill(id) }),
    ...handlers,
  });
  const pin = useMutation({
    mutationFn: async ({ id, pinned }: { id: string; pinned: boolean }) => ({ id, next: await assistantApi.pinSkill(id, pinned) }),
    ...handlers,
  });

  const pending: SkillPending = start.isPending ? "start" : leave.isPending ? "leave" : pin.isPending ? "pin" : null;
  const view = skillChip(
    {
      skill,
      pinned: read?.pinned === true,
      running,
      pending,
      skills: skills.isError ? "failed" : skills.isPending ? "loading" : skills.data,
      error,
    },
    t.chat.skillChip,
  );
  return {
    view,
    current: skill?.name ?? null,
    choose: (name) => {
      if (view.locked === null && choiceOf(skill, name)) start.mutate(name);
    },
    pin: (pinned) => {
      if (view.canPin && threadId !== null) pin.mutate({ id: threadId, pinned });
    },
    leave: () => {
      if (view.canLeave && threadId !== null) leave.mutate(threadId);
    },
  };
}

/**
 * « Compétence ▾ » with no skill (muted, a ring: an offer, not a state), « Analyser les retours ▾ » with one, each
 * after its icon (`skill-icons.ts`), a pin icon before it when pinned; only the icons and the chevron when the composer
 * is narrow. The menu lists the skills (the current one checked), then Épingler / Désépingler and « Quitter », then one line on what a skill
 * does. While a turn runs it still opens, its choices closed with the reason on top.
 */
export function SkillChip({ chip, t }: { chip: SkillChipModel; t: Dictionary }) {
  const w = t.chat.skillChip;
  const { view } = chip;
  const closed = view.locked !== null;
  const title = view.state === "none" ? null : view.label;
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <button
          type="button"
          aria-label={view.ariaLabel}
          title={view.label}
          data-skill-state={view.state}
          className={cn(
            "inline-flex h-5 max-w-44 min-w-0 shrink items-center gap-1 rounded-full pr-1 pl-1.5 text-[11px] leading-5 ring-1 ring-inset transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring/60",
            view.state === "none"
              ? "text-muted-foreground ring-border hover:bg-muted hover:text-foreground data-[state=open]:bg-muted data-[state=open]:text-foreground"
              : "bg-muted font-medium text-foreground ring-border hover:bg-foreground/10 data-[state=open]:bg-foreground/10",
          )}
        >
          {view.pinned && <Pin className="size-3 shrink-0" aria-hidden />}
          <SkillIcon name={chip.current} className="size-3 shrink-0" />
          <span className={cn("truncate", COMPACT_WORDS)} lang={title ? "fr" : undefined}>
            {view.label}
          </span>
          <ChevronDown className="size-3 shrink-0 opacity-70" aria-hidden />
        </button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start" side="top" className="w-80">
        <DropdownMenuLabel>{w.menuTitle}</DropdownMenuLabel>
        {closed && (
          <p role="status" className="px-2 pb-1.5 text-[11px] leading-snug text-muted-foreground">
            {view.locked}
          </p>
        )}
        {view.listLine ? (
          <p role="status" className="px-2 py-1.5 text-xs text-muted-foreground">
            {view.listLine}
          </p>
        ) : (
          <DropdownMenuRadioGroup value={chip.current ?? ""} onValueChange={chip.choose}>
            {view.options.map((o) => (
              <DropdownMenuRadioItem key={o.name} value={o.name} disabled={closed} className="items-start">
                <span className="flex min-w-0 flex-col gap-0.5">
                  <span className="flex items-center gap-2">
                    <SkillIcon name={o.name} className="size-3.5 shrink-0 text-muted-foreground" />
                    <span className="font-medium" lang="fr">
                      {o.title}
                    </span>
                    <span className="font-mono text-[11px] text-muted-foreground">{o.command}</span>
                  </span>
                  <span className="line-clamp-2 text-[11px] leading-snug text-muted-foreground" lang="fr">
                    {o.description}
                  </span>
                </span>
              </DropdownMenuRadioItem>
            ))}
          </DropdownMenuRadioGroup>
        )}
        {title && (
          <>
            <DropdownMenuSeparator />
            <DropdownMenuItem disabled={!view.canPin} onSelect={() => chip.pin(!view.pinned)} className="items-start">
              {view.pinned ? <PinOff className="mt-0.5" aria-hidden /> : <Pin className="mt-0.5" aria-hidden />}
              <span className="flex min-w-0 flex-col gap-0.5">
                <span>{view.pinned ? w.unpin : w.pin}</span>
                <span className="text-[11px] leading-snug text-muted-foreground">{w.pinHint}</span>
              </span>
            </DropdownMenuItem>
            <DropdownMenuItem disabled={!view.canLeave} onSelect={chip.leave} aria-label={w.leaveLabel(title)}>
              <LogOut aria-hidden />
              {w.leave}
            </DropdownMenuItem>
          </>
        )}
        <DropdownMenuSeparator />
        <p className="px-2 py-1.5 text-[11px] leading-snug text-muted-foreground">{view.hint}</p>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

/** The calm line under the composer: the skill chip's after a refused change, the model chip's; nothing otherwise. */
export function ChipErrorLine({ line }: { line: string | null }) {
  if (line === null) return null;
  return (
    <p role="status" className="mt-1.5 px-1 text-[11px] text-warn">
      {line}
    </p>
  );
}
