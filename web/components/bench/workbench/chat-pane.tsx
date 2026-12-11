"use client";

import { MessagesSquare, Plus, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Pane } from "@/components/workspace/pane";
import { READ_ONLY_TITLE } from "@/lib/account";
import { otherChat } from "@/lib/bench-sessions";
import type { Slot } from "@/lib/bench-workbench";
import type { Session, SessionRow } from "../api";
import { BENCH } from "../dictionary";
import { useTarget, type ChatView } from "../target";
import { ActionHint } from "../action-hint";

const W = BENCH.workbench.chat;
const NONE = "none";

/*
 * One of the workbench's two chats (TC.15, TC.17, ADR-120), shown alone or A above B (`chat-switch.tsx`). Its header
 * is the chat's letter, then the session it shows, picked among the set's (by name; the owner, 2026-12-11: no « Chat A »
 * wording and no activity dot here, the Sessions card says what runs), its answers' count, and that session's model (fixed when it
 * was made, never switched here) or, on a recorded conversation, where it was recorded; under it, the session's
 * description. Renaming, describing, exporting and deleting live in « Edit sessions »; the run controls in the
 * Sessions card. The body is the target's own thread (René's chat, read-only: the bench asks, the PO grades on the
 * left): alone, the thread of the answer in view; in conversation, the session's conversation, scrolled to the clicked
 * question's turn. A chat with no session says how to get one, with « New session » at hand.
 */

export type Folding = { collapsible: boolean; collapsed: boolean; onToggle: () => void };

/** A recorded session's header: what answered, and where; never a model picker. */
function RecordedLabel({ session, thread }: { session: Session; thread: string | null }) {
  const words = W.recordedWords(thread, session.model);
  return (
    <ActionHint hint={words}>
      <span className="flex min-w-0 items-center gap-1.5">
        <Sparkles className="size-3 shrink-0 text-ai" aria-hidden />
        <span className="shrink-0 rounded border px-1.5 py-0.5 font-mono text-[10px] leading-none text-muted-foreground">{BENCH.common.recorded}</span>
        <span className="min-w-0 truncate font-mono text-[11px]">{session.model}</span>
        <span className="sr-only">{words}</span>
      </span>
    </ActionHint>
  );
}

/** The session's model, named as the session holds it: fixed at its creation. */
function ModelLabel({ session }: { session: Session }) {
  return (
    <ActionHint hint={W.modelFixed(session.provider, session.model)}>
      <span className="flex min-w-0 items-center gap-1.5">
        <Sparkles className="size-3 shrink-0 text-ai" aria-hidden />
        <span className="min-w-0 truncate font-mono text-[11px]">
          {session.provider} · {session.model}
        </span>
      </span>
    </ActionHint>
  );
}

export function ChatPane({
  slot,
  sessions,
  session,
  recordedThread,
  other,
  onPick,
  onNew,
  canAct,
  view,
  answers,
  folding,
}: {
  slot: Slot;
  /** The set's sessions, for the picker. */
  sessions: SessionRow[] | undefined;
  /** The session the pane shows; null: none picked. */
  session: Session | null;
  /** A recorded session's source thread. */
  recordedThread: string | null;
  /** The other chat's session: listed, never picked here (one session, one chat). */
  other: number | null;
  onPick: (id: number | null) => void;
  /** « New session », into this chat. */
  onNew: () => void;
  canAct: boolean;
  view: ChatView;
  /** The session's answers, every attempt. */
  answers: number;
  folding: Folding;
}) {
  const { Thread } = useTarget();
  const label = W.name(slot);
  return (
    <Pane
      id={`bench-chat-${slot}`}
      label={label}
      title={slot.toUpperCase()}
      icon={MessagesSquare}
      side={slot === "a" ? "top" : "bottom"}
      count={session ? answers : null}
      countLabel={session ? W.answers(answers) : null}
      meta={
        <span className="flex min-w-0 items-center gap-1.5">
          <Select
            value={session ? String(session.id) : NONE}
            onValueChange={(v) => onPick(v === NONE ? null : Number(v))}
            disabled={!sessions?.length}
          >
            <ActionHint hint={session?.description ?? session?.name}>
              <SelectTrigger size="sm" aria-label={W.picker(slot)} className="h-7 max-w-72 shrink-0 font-mono text-[11px]">
                <SelectValue placeholder={W.noSession}>{session?.name}</SelectValue>
              </SelectTrigger>
            </ActionHint>
            <SelectContent>
              <SelectItem value={NONE} className="text-xs text-muted-foreground">
                {W.noSession}
              </SelectItem>
              {sessions?.map((s) => (
                <SelectItem
                  key={s.id}
                  value={String(s.id)}
                  disabled={s.id === other}
                  className="text-xs"
                  title={s.id === other ? W.openElsewhere(otherChat(slot)) : (s.description ?? undefined)}
                >
                  <span className="min-w-0 truncate">{W.option(s.id, s.name, s.model, s.answers ?? 0, s.recorded)}</span>
                  {s.id === other && <span className="shrink-0 text-muted-foreground">· {W.openElsewhere(otherChat(slot))}</span>}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          {session && (session.recorded ? <RecordedLabel session={session} thread={recordedThread} /> : <ModelLabel session={session} />)}
        </span>
      }
      toolbar={
        session?.description ? (
          <p className="truncate border-t px-4 py-1 text-[11px] text-muted-foreground" title={session.description}>
            {session.description}
          </p>
        ) : undefined
      }
      actions={view.caption && <span className="max-w-40 truncate pr-1 font-mono text-[11px] text-muted-foreground">{view.caption}</span>}
      railNote={session ? (view.caption ?? session.name) : W.noSessionShort}
      collapsible={folding.collapsible}
      collapsed={folding.collapsed}
      onToggle={folding.onToggle}
      labels={W.paneLabels(slot)}
      scrolls={false}
    >
      {session ? (
        <Thread view={view} />
      ) : (
        <div className="flex flex-1 flex-col items-center justify-center gap-3 p-4 text-center text-xs text-muted-foreground">
          <p>{sessions?.length ? W.pickOrNew(slot) : W.noneYet}</p>
          <ActionHint hint={canAct ? W.newHint(slot) : READ_ONLY_TITLE} wrap>
            <Button size="sm" variant="outline" disabled={!canAct} onClick={onNew}>
              <Plus aria-hidden /> {W.newSession}
            </Button>
          </ActionHint>
        </div>
      )}
    </Pane>
  );
}
