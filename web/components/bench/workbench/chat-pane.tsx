"use client";

import { X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Pane } from "@/components/workspace/pane";
import { chatLine, type Slot } from "@/lib/bench-workbench";
import type { Session } from "../api";
import { BENCH } from "../dictionary";
import { useTarget, type ChatView } from "../target";
import { ActionHint } from "../action-hint";
import { ChatLine } from "./chat-line";
import { ChatSessionButton, SLOT_ICONS } from "./chat-session";

const W = BENCH.workbench.chat;
const C = BENCH.workbench.chats;

/*
 * One of the workbench's chats (TC.15, TC.17, ADR-120; round 9, owner 2026-12-11: up to four, A to D, side by side as
 * columns). Its header: the chat's colour and « Chat A », then the session it shows, once, by name (its model and
 * description on the hover; a click shows another session, in the console's modal), and × to close the chat (the
 * session stays in « Edit sessions »). Under the header, one quiet line that never wraps (`chatLine`): what the chat
 * shows now (« conversation · 20 turns », « q05 · following », « q22 · another conversation ») giving way on the left,
 * the session's answers counted in words on the right, the whole line on hover. Where the width cannot hold every chat
 * open (`chatColumns`), the chat is a rail (its colour, « Chat B », what it shows): a click brings it to the front. The
 * body is the target's own thread (René's chat, read-only: the bench asks, the PO grades in the question's panel):
 * alone, the thread of the answer in view; in conversation, the session's conversation, scrolled to the selected (or
 * followed) question's turn.
 */

export function ChatPane({
  slot,
  session,
  recordedThread,
  view,
  answers,
  railed,
  onFocus,
  onChange,
  onClose,
}: {
  slot: Slot;
  session: Session;
  /** A recorded session's source thread. */
  recordedThread: string | null;
  view: ChatView;
  /** The session's answers, every attempt. */
  answers: number;
  /** Shown as a rail: the width holds fewer chats than are open. */
  railed: boolean;
  /** The rail clicked: this chat to the front. */
  onFocus: () => void;
  /** The session's name clicked: another session in this chat. */
  onChange: () => void;
  onClose: () => void;
}) {
  const { Thread } = useTarget();
  const label = W.name(slot);
  const line = chatLine(view.caption, W.answers(answers), session.recorded ? BENCH.common.recorded : null);
  return (
    <Pane
      id={`bench-chat-${slot}`}
      label={label}
      title={label}
      icon={SLOT_ICONS[slot]}
      side="right"
      count={answers}
      countLabel={W.answers(answers)}
      countInHeader={false}
      meta={<ChatSessionButton slot={slot} session={session} recordedThread={recordedThread} onChange={onChange} />}
      actions={
        <ActionHint hint={C.closeHint}>
          <Button size="icon-sm" variant="ghost" aria-label={C.close(slot)} className="text-muted-foreground hover:text-foreground" onClick={onClose}>
            <X aria-hidden />
          </Button>
        </ActionHint>
      }
      toolbar={<ChatLine line={line} following={view.following === true} />}
      railNote={view.caption ?? session.name}
      collapsible={railed}
      collapsed={railed}
      onToggle={onFocus}
      labels={{ collapse: () => C.focus(slot), expand: () => C.focus(slot) }}
      scrolls={false}
    >
      <Thread view={view} />
    </Pane>
  );
}
