"use client";

import { useQueries, useQuery } from "@tanstack/react-query";
import type { ChatEntry } from "@/lib/assistant";
import { api } from "@/lib/api";
import { cardWaits, threadCards } from "@/lib/card-wait";
import { GUIDED_KEY } from "@/lib/guided";

/**
 * Whether a card of the thread waits on the PO's decision now (`lib/card-wait.ts`): the composer's « Envoyer » waits
 * meanwhile. It reads what the cards themselves read, under the same keys (the live guided session, each proposal), so
 * it asks the API nothing more and follows each card as it closes. `enabled`: false where nothing is sent (a thread
 * only shown).
 */
export function useCardWaiting(entries: readonly ChatEntry[], enabled: boolean): boolean {
  const cards = threadCards(entries);
  const guided = useQuery({ queryKey: GUIDED_KEY, queryFn: api.guided, enabled: enabled && cards.analysis !== null });
  const proposals = useQueries({
    queries: cards.proposals.map((id) => ({
      queryKey: ["proposal", id],
      queryFn: () => api.proposal(id),
      retry: false,
      enabled,
    })),
  });
  if (!enabled) return false;
  const status = new Map(cards.proposals.map((id, i) => [id, proposals[i]?.data?.status]));
  return cardWaits(cards, { guided: guided.data, proposal: (id) => status.get(id) });
}
