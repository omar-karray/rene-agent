"use client";

import { useEffect } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { ACTIVITY_STREAM_URL } from "@/lib/activity";
import { api } from "@/lib/api";
import { invalidateAfterWrite, type ProposalView } from "@/lib/changes";
import { parseHeard, type Heard } from "@/lib/heard";
import { rememberHeard } from "@/lib/live-store";

/*
 * The page hears every change the signed-in PO makes, wherever they make it (another tab, the Flux panel, the chat):
 * `GET /activity/stream` without a conversation, its `change.applied` and `change.undone` (`after` events, rev 2 L7.2),
 * and a story drafted, restored, deleted or edited (its row in Stories).
 * Each goes into the live memory (lib/live-store.ts), then the screens that show what it touched are refetched: the
 * text that changes plays the change (live-text.tsx). The stream carries keys only, never words (rule 11): for René's
 * proposal the PO accepted, the proposal is read (`GET /proposals/{id}`) to know whose words were applied. The chat's
 * own stream (run-notices.tsx) is per conversation and only while one is open: this one is the page's.
 */

/** Whose words René's accepted proposal applied, read once; null when it cannot be read (the play stays neutral). */
async function proposalOf(heard: Heard, read: (id: number) => Promise<ProposalView>): Promise<ProposalView | null> {
  if (!heard.proposed || heard.proposalId === undefined) return null;
  try {
    return await read(heard.proposalId);
  } catch {
    return null;
  }
}

/** The story events whose rows come, go or change title (the Stories lane's rows, `lib/live-changes.ts`). */
const STORY_TYPES = new Set<Heard["type"]>(["story.drafted", "story.restored", "story.deleted", "story.edited"]);

export function LiveChangesStream() {
  const queryClient = useQueryClient();
  useEffect(() => {
    const source = new EventSource(ACTIVITY_STREAM_URL);
    const read = (id: number) =>
      queryClient.fetchQuery({ queryKey: ["proposal", id], queryFn: () => api.proposal(id), staleTime: 0 });
    const after = (message: Event) => {
      if (!(message instanceof MessageEvent) || typeof message.data !== "string") return;
      const heard = parseHeard(message.data);
      if (heard === null) return;
      const story = STORY_TYPES.has(heard.type);
      if (!story && heard.type !== "change.applied" && heard.type !== "change.undone") return;
      void proposalOf(heard, read).then((proposal) => {
        rememberHeard(heard, proposal);
        // after the memory holds it: the refetched text finds its change
        void invalidateAfterWrite(queryClient, story ? "story" : (heard.operation ?? "proposal"));
      });
    };
    source.addEventListener("after", after);
    return () => {
      source.removeEventListener("after", after);
      source.close();
    };
  }, [queryClient]);
  return null;
}
