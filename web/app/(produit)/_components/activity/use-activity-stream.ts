"use client";

import { useEffect, useRef, useState } from "react";
import { ACTIVITY_STREAM_URL, parseNotice } from "@/lib/activity";
import { addLive, type LiveEvent } from "@/lib/activity-panel";
import { parseHeard } from "@/lib/heard";

/**
 * The activity stream as the developer's window hears it (`GET /activity/stream`, no `thread`): every run's end
 * (`notice`, whatever its graph: the chat tells only a prioritization's) and every line René hears of the signed-in
 * person (`after`), newest first, each kept once (`addLive`). `onEvent` hears each one as it comes (the window
 * refetches the feed). `connected`: the stream is open; EventSource reconnects by itself and resumes after its last
 * event (`Last-Event-ID`).
 */
export function useActivityStream(onEvent: () => void): { live: readonly LiveEvent[]; connected: boolean } {
  const [live, setLive] = useState<LiveEvent[]>([]);
  const [connected, setConnected] = useState(false);
  const listener = useRef(onEvent);
  useEffect(() => {
    listener.current = onEvent;
  }, [onEvent]);

  useEffect(() => {
    const source = new EventSource(ACTIVITY_STREAM_URL);
    const data = (message: Event) =>
      message instanceof MessageEvent && typeof message.data === "string" ? message.data : null;
    const receive = (next: LiveEvent | null) => {
      if (next === null) return;
      setLive((current) => addLive(current, next));
      listener.current();
    };
    const notice = (message: Event) => {
      const raw = data(message);
      const parsed = raw === null ? null : parseNotice(raw);
      receive(parsed && { kind: "notice", notice: parsed });
    };
    const after = (message: Event) => {
      const raw = data(message);
      const parsed = raw === null ? null : parseHeard(raw);
      receive(parsed && { kind: "heard", heard: parsed });
    };
    const opened = () => setConnected(true);
    const failed = () => setConnected(source.readyState === EventSource.OPEN);
    source.addEventListener("open", opened);
    source.addEventListener("error", failed);
    source.addEventListener("notice", notice);
    source.addEventListener("after", after);
    return () => {
      source.removeEventListener("open", opened);
      source.removeEventListener("error", failed);
      source.removeEventListener("notice", notice);
      source.removeEventListener("after", after);
      source.close();
    };
  }, []);

  return { live, connected };
}
