"use client";

import { useSyncExternalStore } from "react";
import { Sparkles } from "lucide-react";
import { useT } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { useChat } from "./chat-context";

const noSubscribe = () => () => {};
const isMac = () => /Mac|iPhone|iPad/.test(navigator.platform);

/** The header's button for the panel, with its shortcut; a dot while an answer streams (pulsing) or waits unread. */
export function ChatLauncher() {
  const chat = useChat();
  const t = useT();
  // Read in the browser only: the server does not know the PO's keyboard.
  const keys = useSyncExternalStore(noSubscribe, () => (isMac() ? "⌘K" : "Ctrl K"), () => null);
  if (!chat) return null;
  const { open, setOpen, unread, launcher } = chat;
  const running = chat.assistant.running;
  const state = running ? t.chat.streaming : unread ? t.chat.unread : null;
  return (
    <Button
      ref={launcher}
      variant={open ? "secondary" : "outline"}
      size="sm"
      onClick={() => setOpen(!open)}
      aria-expanded={open}
      aria-controls="chat-panel"
      aria-label={[open ? t.chat.close : t.chat.open, state].filter(Boolean).join(" · ")}
      title={keys ? t.chat.shortcut(keys) : undefined}
      className="relative"
    >
      <Sparkles aria-hidden />
      {t.chat.launcher}
      {keys && (
        <kbd className="hidden rounded border bg-muted px-1 font-mono text-[10px] text-muted-foreground sm:inline">{keys}</kbd>
      )}
      {state && (
        <span
          aria-hidden
          className={cn(
            "absolute -top-1 -right-1 size-2.5 rounded-full border-2 border-background",
            running ? "animate-pulse bg-sky-500" : "bg-emerald-500",
          )}
        />
      )}
    </Button>
  );
}
