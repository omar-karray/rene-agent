/**
 * Whether a card in René's thread waits on the PO's decision (the owner, 2026-12-12): while one does, the composer
 * still takes their words but « Envoyer » waits, and so does Enter; the card is answered first. A card waits when its
 * answers are offered now:
 *
 * - the guided analysis's card: the thread's latest analysis step, still the session's current one, a card on screen
 *   (`stepButtons(…).decide`, the live session read from `GET /guided`);
 * - the backlog cleanup's card: the thread's latest entry, a card on screen (`cleanupButtons(…).decide`);
 * - a card René's tools brought (a rename, a move, a new request…) whose proposal still waits (`status: "waiting"`).
 *
 * A story or a bug sheet waiting for « Valider » is not one: the PO may ask René to correct it in their words.
 * Pure, so `card-wait.test.ts` runs it under Node; its imports name their files whole (`.ts`).
 */

import type { ChatEntry } from "./assistant";
import type { ProposalStatus } from "./changes";
import { cleanupButtons, isCleanup, type CleanupStep } from "./cleanup.ts";
import { stepButtons, type GuidedStep, type GuidedView } from "./guided.ts";

/** The cards of a thread that can wait on the PO, before their state is read. */
export type ThreadCards = {
  /** The thread's latest step of « Analyser les retours », if any. */
  analysis: GuidedStep | null;
  /** The cleanup step when it is the thread's latest entry (only that one answers). */
  cleanup: CleanupStep | null;
  /** The proposals René's tools brought, each once, in the thread's order. */
  proposals: number[];
};

/** The cards of `entries` (a switch line is not an entry René's question waits under: `chat-thread.tsx`'s rule). */
export function threadCards(entries: readonly ChatEntry[]): ThreadCards {
  let analysis: GuidedStep | null = null;
  const proposals: number[] = [];
  for (const e of entries) {
    if (e.kind === "answer" && e.guided && !isCleanup(e.guided)) analysis = e.guided;
    if (e.kind === "tool" && e.proposal_id != null && !proposals.includes(e.proposal_id)) proposals.push(e.proposal_id);
  }
  const last = entries.findLast((e) => e.kind !== "skill");
  const cleanup = last?.kind === "answer" && last.guided && isCleanup(last.guided) ? last.guided : null;
  return { analysis, cleanup, proposals };
}

/** What is read of the cards' state: the live guided session, each proposal's status (undefined while it loads). */
export type CardStates = {
  guided: GuidedView | undefined;
  proposal: (id: number) => ProposalStatus | undefined;
};

/** Whether one of the thread's cards waits on the PO's decision now. */
export function cardWaits(cards: ThreadCards, states: CardStates): boolean {
  if (cards.analysis && stepButtons(cards.analysis, states.guided).decide) return true;
  if (cards.cleanup && cleanupButtons(cards.cleanup, true).decide) return true;
  return cards.proposals.some((id) => states.proposal(id) === "waiting");
}

/**
 * Whether the composer sends: words to send, no turn running (the button is « Arrêter » then), and no card waiting.
 * `blocked` says why it does not when a card waits, for the reason shown beside the button.
 */
export function composerSend(draft: string, running: boolean, waiting: boolean): { can: boolean; blocked: boolean } {
  const blocked = waiting && !running;
  return { can: draft.trim() !== "" && !running && !waiting, blocked };
}
