"use client";

import { MessagesSquare, Sparkles } from "lucide-react";
import type { ReactNode } from "react";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Pane } from "@/components/workspace/pane";
import { ofSession, type Activity, type SessionActivity } from "@/lib/bench-activity";
import type { Slot } from "@/lib/bench-workbench";
import { ActivityDot } from "../activity";
import type { Session, SessionRow } from "../api";
import { BENCH } from "../dictionary";
import { useTarget, type ChatView } from "../target";
import { SessionEdit } from "./session-edit";
import { PANE_LABELS } from "./workspace";

const W = BENCH.workbench.chat;
const NONE = "none";

/*
 * One of the workbench's two chat panes (TC.15, TC.17, ADR-120), A above and B below. Its header picks the session it
 * shows among the set's (a dot on those that run), names that session's model (fixed when it was made, never switched
 * here) or, on a recorded conversation, where it was recorded; its menu (`session-menu.tsx`) renames and describes it in
 * place, starts a new one, exports, deletes. Under the header, the session's description. The body is the target's own
 * thread (René's chat, read-only: the bench asks, the PO grades on the left): alone, the thread of the answer in view;
 * in conversation, the session's conversation, scrolled to the clicked question's turn.
 */

export type Folding = { collapsible: boolean; collapsed: boolean; onToggle: () => void };

/** A recorded session's header: what answered, and where; never a model picker. */
function RecordedLabel({ session, thread }: { session: Session; thread: string | null }) {
  const words = W.recordedWords(thread, session.model);
  return (
    <span className="flex min-w-0 items-center gap-1.5" title={words}>
      <Sparkles className="size-3 shrink-0 text-ai" aria-hidden />
      <span className="shrink-0 rounded border px-1.5 py-0.5 font-mono text-[10px] leading-none text-muted-foreground">{BENCH.common.recorded}</span>
      <span className="min-w-0 truncate font-mono text-[11px]">{session.model}</span>
      <span className="sr-only">{words}</span>
    </span>
  );
}

/** The session's model, named as the session holds it: fixed at its creation. */
function ModelLabel({ session }: { session: Session }) {
  return (
    <span className="flex min-w-0 items-center gap-1.5" title={W.modelFixed(session.provider, session.model)}>
      <Sparkles className="size-3 shrink-0 text-ai" aria-hidden />
      <span className="min-w-0 truncate font-mono text-[11px]">
        {session.provider} · {session.model}
      </span>
    </span>
  );
}

export function ChatPane({
  slot,
  sessions,
  session,
  recordedThread,
  activity,
  onPick,
  menu,
  view,
  answers,
  editing,
  onEdited,
  folding,
}: {
  slot: Slot;
  /** The set's sessions, for the picker. */
  sessions: SessionRow[] | undefined;
  /** The session the pane shows; null: none picked. */
  session: Session | null;
  /** A recorded session's source thread. */
  recordedThread: string | null;
  activity: readonly SessionActivity[];
  onPick: (id: number | null) => void;
  /** The pane's session menu. */
  menu: ReactNode;
  view: ChatView;
  /** The session's answers, every attempt. */
  answers: number;
  /** Rename or describe in place, from the menu; null: neither. */
  editing: "name" | "description" | null;
  onEdited: () => void;
  folding: Folding;
}) {
  const { Thread } = useTarget();
  const label = W.name(slot);
  const live: Activity = ofSession(activity, session?.id ?? null);
  const describing = session !== null && editing === "description";
  return (
    <Pane
      id={`bench-chat-${slot}`}
      label={label}
      title={label}
      icon={MessagesSquare}
      side={slot === "a" ? "top" : "bottom"}
      count={session ? answers : null}
      countLabel={session ? W.answers(answers) : null}
      meta={
        <span className="flex min-w-0 items-center gap-1.5">
          <ActivityDot activity={live} />
          {session !== null && editing === "name" ? (
            <SessionEdit session={session} field="name" onDone={onEdited} />
          ) : (
            <Select
              value={session ? String(session.id) : NONE}
              onValueChange={(v) => onPick(v === NONE ? null : Number(v))}
              disabled={!sessions?.length}
            >
              <SelectTrigger size="sm" aria-label={W.picker(slot)} title={session?.description ?? session?.name} className="h-7 max-w-64 min-w-0 font-mono text-[11px]">
                <SelectValue placeholder={W.noSession} />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value={NONE} className="text-xs text-muted-foreground">
                  {W.noSession}
                </SelectItem>
                {sessions?.map((s) => (
                  <SelectItem key={s.id} value={String(s.id)} className="text-xs" title={s.description ?? undefined}>
                    <ActivityDot activity={ofSession(activity, s.id)} />
                    <span className="min-w-0 truncate">{W.option(s.id, s.name, s.model, s.answers ?? 0, s.recorded)}</span>
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          )}
          {menu}
          {session && (session.recorded ? <RecordedLabel session={session} thread={recordedThread} /> : <ModelLabel session={session} />)}
        </span>
      }
      toolbar={
        describing ? (
          <div className="flex border-t px-4 py-1.5">
            <SessionEdit session={session} field="description" onDone={onEdited} />
          </div>
        ) : session?.description ? (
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
      labels={PANE_LABELS}
      scrolls={false}
    >
      {session ? (
        <Thread view={view} />
      ) : (
        <p className="flex flex-1 items-center justify-center p-4 text-center text-xs text-muted-foreground">{W.pickOrNew(slot)}</p>
      )}
    </Pane>
  );
}
