"use client";

import { useQuery } from "@tanstack/react-query";
import { activityText, dotState, type Activity } from "@/lib/bench-activity";
import { cn } from "@/lib/utils";
import { ActionHint } from "./action-hint";
import { benchApi } from "./api";

/*
 * What the bench runs now (TC.34 part 4): one poll of `GET /console/bench/activity`, shared by every picker and pane
 * of the page (one query key), and its dot. Green, gently pulsing: a turn runs; orange, steady: turns wait; nothing
 * when idle. A launch from `make eval-assistant` shows the same way: the API runs both.
 */

const POLL_ACTIVE_MS = 1000;
const POLL_IDLE_MS = 2000;

/** Every session with turns queued or running, polled while the page is mounted: every 2 s, every second while
 * anything runs. */
export function useBenchActivity() {
  return useQuery({
    queryKey: ["bench", "activity"],
    queryFn: benchApi.activity,
    refetchInterval: (q) => (q.state.data?.length ? POLL_ACTIVE_MS : POLL_IDLE_MS),
  });
}

/** The dot of a set or a session; its words (« 2 running · 5 queued ») are its label and its tooltip. Nothing when
 * idle. */
export function ActivityDot({ activity, className }: { activity: Activity; className?: string }) {
  const state = dotState(activity);
  const text = activityText(activity);
  if (state === null || text === null) return null;
  return (
    <ActionHint hint={text}>
      <span
        role="img"
        aria-label={text}
        className={cn(
          "inline-block size-2 shrink-0 rounded-full",
          state === "running" ? "animate-pulse bg-ok-dot motion-reduce:animate-none" : "bg-warn-dot",
          className,
        )}
      />
    </ActionHint>
  );
}
