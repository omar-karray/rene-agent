import type { CardLook } from "@/components/kit/card/card-frame";

/**
 * Each chat card's look, in one place (the owner's picks, 2026-12-11): change one word to switch a card's look
 * (`raised`, `tinted`, `outline`: components/kit/card/card-frame.tsx). `footer`: the card has a footer band, where the
 * guided step bar goes (the dots, the feedback's key, « Proposition 1 sur 2 », Passer / Arrêter); without one, the bar
 * goes just below the card.
 *
 * - `guided`: the need's card of « Analyser les retours » (guided-step.tsx).
 * - `proposal`: every other card René writes in the chat (a rename, a move, a merge, a new request…).
 */
export const CHAT_CARD_LOOKS = {
  guided: { look: "outline", footer: true },
  proposal: { look: "raised", footer: false },
} as const satisfies Record<string, { look: CardLook; footer: boolean }>;

export type ChatCardKind = keyof typeof CHAT_CARD_LOOKS;
