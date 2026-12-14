"use client";

import { useEffect } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { ACTIVITY_STREAM_URL } from "@/lib/activity";
import { api } from "@/lib/api";
import { invalidateAfterWrite, type ProposalView } from "@/lib/changes";
import { changedKind, parseHeard, type Heard } from "@/lib/heard";
import { rememberHeard } from "@/lib/live-store";

/*
 * The page hears every change, wherever and by whomever it was made: `GET /activity/stream` without a conversation.
 * - `after` (rev 2 L7.2): the signed-in PO's own (another tab, the Flux panel, the chat, René's card they accepted, a
 *   guided step's « Valider »): `change.applied`, `change.undone`, a story drafted, restored, deleted or edited. Each
 *   goes into the live memory (lib/live-store.ts), then the screens that show what it touched are refetched: the text
 *   that changes plays the change (live-text.tsx).
 * - `changed` (owner, 2026-12-14): every other change (a run's writes, another person's): refetched the same way.
 * - `notice`: a run of ingest, analysis or prioritize ended: everything it may have written is refetched.
 * What each refreshes is one table for every path (`lib/refresh.ts`). The stream carries keys only, never words (rule 11): for René's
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
    const changed = (message: Event) => {
      if (!(message instanceof MessageEvent) || typeof message.data !== "string") return;
      const kind = changedKind(message.data);
      if (kind !== null) void invalidateAfterWrite(queryClient, kind);
    };
    // a run's end (analysis, prioritize, ingest): what it wrote is not one change, every view is read again
    const ended = () => void invalidateAfterWrite(queryClient, "proposal");
    source.addEventListener("after", after);
    source.addEventListener("changed", changed);
    source.addEventListener("notice", ended);
    return () => {
      source.removeEventListener("after", after);
      source.removeEventListener("changed", changed);
      source.removeEventListener("notice", ended);
      source.close();
    };
  }, [queryClient]);
  return null;
}
