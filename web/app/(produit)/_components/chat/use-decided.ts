"use client";

import { useMemo } from "react";
import { useQueries } from "@tanstack/react-query";
import type { ChatEntry } from "@/lib/assistant";
import { api } from "@/lib/api";
import { LINED, chatProposals, type Decided } from "@/lib/chat-view";

/**
 * The thread's change cards the PO decided (René logic 1), each with when: its line goes in the thread at that time
 * (`segments`), live as on a reload. Read from the proposals the cards read already (the same query, `useProposal`):
 * a card decided here updates its query at the click (proposal-card.tsx), one decided elsewhere when the card reads it
 * again. One source, the proposal's own `decided_at`: no event of the tab, none the API would have to keep.
 */
export function useDecided(entries: readonly ChatEntry[]): readonly Decided[] {
  const ids = useMemo(() => chatProposals(entries), [entries]);
  const results = useQueries({
    queries: ids.map((id) => ({ queryKey: ["proposal", id], queryFn: () => api.proposal(id), retry: false })),
  });
  // « id at » of each decided card: the thread's layout is recomputed only when a decision changes
  const key = results
    .flatMap((r) => (r.data && LINED.has(r.data.status) && r.data.decided_at ? [`${r.data.id} ${r.data.decided_at}`] : []))
    .join("\n");
  return useMemo(
    () =>
      key === ""
        ? []
        : key.split("\n").map((line) => {
            const [id, at] = line.split(" ");
            return { proposalId: Number(id), at };
          }),
    [key],
  );
}
