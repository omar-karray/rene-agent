"use client";

import { Plus } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { FieldSet, RadioRow } from "@/components/kit/console/fields";
import { InfoTip, type InfoItem, type InfoTipContent } from "@/components/kit/console/info-tip";
import { ModalFrame, ModalShell } from "@/components/kit/console/modal";
import { READ_ONLY_TITLE } from "@/lib/account";
import { SLOT_COLOR, type ChatIds } from "@/lib/bench-chats";
import { shownIn } from "@/lib/bench-sessions";
import type { Slot } from "@/lib/bench-workbench";
import type { Session, SessionRow } from "../api";
import { ActionHint } from "../action-hint";
import { BENCH } from "../dictionary";

const W = BENCH.workbench.chat;
const M = BENCH.workbench.chatModal;

/*
 * A chat's session (round 9, owner 2026-12-11: up to four chats; FigCraft « Bench · Components »: Slot mark, Chat
 * header's session, Chat session modal). The chat's letter is written, its colour beside it (`SlotMark`); its session
 * shows once, by name, in the header (`ChatSessionButton`): its model and description on the hover (`sessionTip`), a
 * click opens `ChatSessionModal` to show another. « + Chat » opens the same modal for the first free letter.
 */

/** What a session's hover says (a chat's header, its row in the Sessions card, the panel): its name, then its model
 * (fixed when it was made, or where a recorded conversation was recorded) and its description, as a key/value list. */
export function sessionTip(
  session: { name: string; provider?: string; model: string; recorded: boolean; description?: string | null },
  thread: string | null = null,
): InfoTipContent {
  const items: InfoItem[] = [
    { label: W.tipModel, value: session.provider ? `${session.provider} · ${session.model}` : session.model, mono: true },
  ];
  if (session.recorded) items.push({ label: W.tipRecorded, value: thread ?? W.tipRecordedHere });
  if (session.description) items.push({ label: W.tipDescription, value: session.description });
  return { title: session.name, items, body: session.recorded ? W.tipRecordedBody : W.tipFixed };
}

/** A chat's colour, a small square beside its letter (never alone: « Chat A » or « A » is always written by it). */
export function SlotMark({ slot, className }: { slot: Slot; className?: string }) {
  return (
    <span
      aria-hidden
      data-slot-mark={slot}
      className={className ?? "inline-block size-2.5 shrink-0 rounded-[3px]"}
      style={{ background: SLOT_COLOR[slot] }}
    />
  );
}

/** The chat's mark as a pane icon (its header, its rail): the colour square, centred in the icon's box. */
const slotIcon = (slot: Slot) =>
  function SlotIcon({ className }: { className?: string; "aria-hidden"?: boolean }) {
    return (
      <span aria-hidden className={`${className ?? ""} inline-flex items-center justify-center`}>
        <SlotMark slot={slot} />
      </span>
    );
  };
export const SLOT_ICONS: Record<Slot, ReturnType<typeof slotIcon>> = { a: slotIcon("a"), b: slotIcon("b"), c: slotIcon("c"), d: slotIcon("d") };

/** The session's name in the chat's header: truncated, its model on the hover, a click to show another session. */
export function ChatSessionButton({
  slot,
  session,
  recordedThread,
  onChange,
}: {
  slot: Slot;
  session: Session;
  recordedThread: string | null;
  onChange: () => void;
}) {
  return (
    <InfoTip {...sessionTip(session, recordedThread)} hintText={session.name} size="md" align="start">
      <button
        type="button"
        aria-label={W.session(slot)}
        onClick={onChange}
        className="min-w-0 truncate rounded px-1 font-mono text-[11px] text-muted-foreground outline-none hover:bg-muted hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring/25"
      >
        {session.name}
      </button>
    </InfoTip>
  );
}

/**
 * The session a chat shows, picked in the console's modal (owner: « the edit goes like the sessions in our modals »):
 * « + Chat » opens it for the first free letter, a header's session for its own chat. Each session of the set is a row
 * (its name, model, mode and answers); a session another chat shows is listed, never pickable (one session, one chat).
 * « New session… » starts one on a model instead, into the same chat.
 */
export function ChatSessionModal(props: ChatSessionProps) {
  return (
    <ModalShell open size="md" onOpenChange={(open) => !open && props.onClose()}>
      <ChatSessionFrame {...props} />
    </ModalShell>
  );
}

type ChatSessionProps = {
  slot: Slot;
  sessions: readonly SessionRow[];
  /** The session each chat shows now. */
  ids: ChatIds;
  canAct: boolean;
  onOpen: (id: number) => void;
  onNew: () => void;
  onClose: () => void;
};

/** The modal's frame (its title, the sessions, « New session… », the primary): what the static tests render. */
export function ChatSessionFrame({ slot, sessions, ids, canAct, onOpen, onNew, onClose }: ChatSessionProps) {
  const current = ids[slot];
  const [choice, setChoice] = useState<number | null>(null);
  return (
    <ModalFrame
      onClose={onClose}
      title={current === null ? M.addTitle(slot) : M.changeTitle(slot)}
      lead={M.lead}
      primary={{
        label: current === null ? M.openIn(slot) : M.change,
        blocked: choice === null ? (current === null ? M.none : M.unchanged) : null,
        onSubmit: () => {
          if (choice !== null) onOpen(choice);
          onClose();
        },
      }}
    >
      {sessions.length === 0 ? (
        <p className="text-sm text-muted-foreground">{M.noneYet}</p>
      ) : (
        <FieldSet label={M.sessions}>
          <div role="radiogroup" aria-label={M.sessions} className="flex flex-col gap-0.5">
            {sessions.map((s) => {
              const where = shownIn(s.id, ids);
              return (
                <RadioRow key={s.id} selected={choice === s.id} disabled={where !== null} onSelect={() => setChoice(s.id)} data-session={s.id}>
                  <span className="flex min-w-0 items-center gap-2">
                    <span className="min-w-0 truncate font-mono text-xs">{s.name}</span>
                    {where !== null && (
                      <span className="flex shrink-0 items-center gap-1 text-[11px] text-muted-foreground">
                        <SlotMark slot={where} /> {where === slot ? M.current : M.shownIn(where)}
                      </span>
                    )}
                  </span>
                  <span className="truncate font-mono text-[11px] text-muted-foreground">
                    {[`${s.provider} · ${s.model}`, s.mode, W.answers(s.answers ?? 0)].join(" · ")}
                  </span>
                </RadioRow>
              );
            })}
          </div>
        </FieldSet>
      )}
      <ActionHint hint={canAct ? M.newHint(slot) : READ_ONLY_TITLE} wrap className="mt-3">
        <Button type="button" size="sm" variant="outline" disabled={!canAct} onClick={onNew}>
          <Plus aria-hidden /> {M.newInstead}
        </Button>
      </ActionHint>
    </ModalFrame>
  );
}
