/** René's thread in the bench's chat: its words (English, the console's, ADR-025). */
export const THREAD = {
  deleted: "This thread was deleted since; the answer the bench kept:",
  notAsked: (question: string) => `${question} was not asked in this conversation yet.`,
  turnOf: (question: string, turn: number) => `${question}: turn ${turn} of this conversation.`,
} as const;
