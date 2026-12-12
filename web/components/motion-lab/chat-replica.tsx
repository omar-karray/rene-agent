import type { ReactNode } from "react";
import { ArrowUp, GripVertical, History, Maximize2, MessageSquarePlus, Minus, PanelLeft } from "lucide-react";
import { fr } from "@/lib/i18n/fr";
import { cn } from "@/lib/utils";

/*
 * Stand-ins for René's chat window, drawn with the classes of the product's own (app/(produit)/_components/chat/:
 * chat-window.tsx's floating window and header, chat-history.tsx's title, chat-entry.tsx's PO message, chat-thread.tsx's
 * composer). The real ones live inside the chat's provider, which streams from the API; the lab makes no call, so it
 * draws their look with static words. Nothing here is pressable.
 */

const t = fr;

const ICON_BUTTON = "inline-flex size-7 items-center justify-center rounded-md text-muted-foreground [&_svg]:size-4";

/** The floating window: its frame, the header (grip, title, buttons), the thread, the composer. */
export function ChatWindowReplica({
  title,
  children,
  className,
}: {
  /** The header's title: the mark and « René », and the conversation's title once it has one. */
  title: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex w-[400px] max-w-full flex-col overflow-hidden rounded-2xl border border-ai/25 bg-background shadow-[0_12px_40px_-12px_rgb(0_0_0/0.25),0_2px_6px_rgb(0_0_0/0.06)] dark:border-ai/30 dark:shadow-[0_16px_48px_-12px_rgb(0_0_0/0.8),0_2px_6px_rgb(0_0_0/0.4)]",
        className,
      )}
      data-replica="chat-window"
    >
      <header className="flex items-center gap-2 border-b py-2 pr-2 pl-1.5">
        <span className="flex h-7 w-5 items-center justify-center text-muted-foreground/70">
          <GripVertical className="size-4" aria-hidden />
        </span>
        <h3 className="flex min-w-0 flex-1 items-center gap-1.5 text-sm">{title}</h3>
        <div className="ml-auto flex shrink-0 items-center" aria-hidden>
          <span className={ICON_BUTTON}>
            <History />
          </span>
          <span className={ICON_BUTTON}>
            <MessageSquarePlus />
          </span>
          <span className={ICON_BUTTON}>
            <PanelLeft />
          </span>
          <span className={ICON_BUTTON}>
            <Maximize2 />
          </span>
          <span className={ICON_BUTTON}>
            <Minus />
          </span>
        </div>
      </header>
      <div className="flex min-h-0 flex-1 flex-col space-y-4 overflow-hidden px-4 py-4">{children}</div>
      <ComposerReplica />
    </div>
  );
}

/** « René · <title> », as the header says it once a conversation has a title. */
export function TitleWords({ title }: { title?: string }) {
  return (
    <>
      <span className="shrink-0 font-semibold">{t.chat.title}</span>
      {title && (
        <>
          <span aria-hidden className="shrink-0 text-muted-foreground">
            ·
          </span>
          <span className="min-w-0 truncate text-foreground/80" lang="fr">
            {title}
          </span>
        </>
      )}
    </>
  );
}

/** The PO's message, right-aligned in its bubble, with its time. */
export function PoMessage({ text, time }: { text: string; time: string }) {
  return (
    <div className="flex flex-col items-end gap-1">
      <p className="max-w-[85%] rounded-2xl rounded-br-md bg-bubble-user px-3 py-2 text-sm whitespace-pre-wrap text-foreground" lang="fr">
        {text}
      </p>
      <span className="text-[11px] text-muted-foreground tabular-nums">{time}</span>
    </div>
  );
}

function ComposerReplica() {
  return (
    <div className="border-t p-3">
      <div className="rounded-xl border bg-background">
        <p className="px-3 pt-2.5 pb-1 text-sm text-muted-foreground">{t.chat.placeholder}</p>
        <div className="flex items-center gap-2 px-2 pb-2">
          <span className="flex-1" />
          <span className="inline-flex size-7 items-center justify-center rounded-md bg-primary text-primary-foreground [&_svg]:size-4">
            <ArrowUp aria-hidden />
          </span>
        </div>
      </div>
    </div>
  );
}
