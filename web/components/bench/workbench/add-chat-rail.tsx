"use client";

import { Plus } from "lucide-react";
import { READ_ONLY_TITLE } from "@/lib/account";
import type { Slot } from "@/lib/bench-workbench";
import { cn } from "@/lib/utils";
import { ActionHint } from "../action-hint";
import { BENCH } from "../dictionary";
import { SlotMark } from "./chat-session";

const C = BENCH.workbench.chats;

/**
 * « + Chat » (round 9, owner 2026-12-11; FigCraft « Bench · Components », Add chat rail): a rail at the end of the chats'
 * row, naming the letter the new chat takes, its colour beside it. A click opens the console's modal to pick the
 * session it shows. Gone once four chats are open (a fifth is refused); greyed for a read-only account. With no chat
 * open, it is the row's one way in, a button in the empty row (`first`).
 */
export function AddChatRail({ slot, canAct, first, onAdd }: { slot: Slot; canAct: boolean; first: boolean; onAdd: () => void }) {
  const name = `${C.add} ${slot.toUpperCase()}`;
  return (
    <ActionHint hint={C.addHint(slot)} why={canAct ? null : READ_ONLY_TITLE} side="left" wrap className={cn(!first && "max-lg:hidden lg:shrink-0")}>
      <button
        type="button"
        aria-label={C.addLabel(slot)}
        disabled={!canAct}
        onClick={onAdd}
        className={cn(
          "flex items-center gap-2 text-xs font-medium text-muted-foreground outline-none hover:bg-muted hover:text-foreground focus-visible:bg-muted focus-visible:text-foreground disabled:pointer-events-none disabled:opacity-50",
          first ? "m-3 rounded-md border px-3 py-1.5" : "h-full w-11 flex-col border-l py-3",
        )}
      >
        <Plus aria-hidden className="size-4" />
        <SlotMark slot={slot} />
        <span className={cn(!first && "[writing-mode:vertical-rl]")}>{name}</span>
      </button>
    </ActionHint>
  );
}
