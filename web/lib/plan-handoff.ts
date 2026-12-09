/**
 * René's simulation, handed from the chat to the Priorisation screen (TU.12, « Voir sur le plan »). The chat lives in
 * the product layout and outlives every page; the screen comes and goes (React Activity hides a page left, and runs
 * its effect cleanups). So the screen registers while it is shown, and a simulation handed while it is away waits for
 * it: the last one wins, and it is delivered once. Types only from ./plan, so `node --test` runs it as it is.
 */
import type { WhatIfAsked } from "./plan";

type Receiver = (asked: WhatIfAsked) => void;

let pending: WhatIfAsked | null = null;
let receiver: Receiver | null = null;

/** Opens `asked` on the screen: at once if it is shown, else when it next is. */
export function handOffSimulation(asked: WhatIfAsked): void {
  if (receiver) receiver(asked);
  else pending = asked;
}

/** The screen takes the simulations handed to it (the waiting one first); returns its unregister, for the cleanup. */
export function receiveSimulations(next: Receiver): () => void {
  receiver = next;
  if (pending) {
    const waiting = pending;
    pending = null;
    next(waiting);
  }
  return () => {
    if (receiver === next) receiver = null;
  };
}
