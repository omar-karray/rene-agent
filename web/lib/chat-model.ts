/**
 * The PO's own model for René's chat (ADR-062, TC.14), kept by this browser: a provider and one of its models
 * (`chat-choice.ts`), or none (then the console's choice for the chat). It is a preference of the person at this
 * screen, not an admin setting: it travels with each message (`POST …/messages {provider, model}`), changes nothing
 * else (the batches follow the console) and survives a reload. The composer's chip, Réglages and the header badge
 * read the same value, so they never disagree; another tab follows through the `storage` event.
 *
 * A value stored before TC.14 (the bare provider, under the v1 key) still reads, as that provider with no model; the
 * next choice writes the v2 form and drops the old key.
 */
import { useMemo, useSyncExternalStore } from "react";
import { parseChoice, serializeChoice, type ChatChoice } from "./chat-choice";

const KEY = "rene.chat-model.v2";
const LEGACY_KEY = "rene.chat-model.v1"; // before TC.14: `local` or `mistral`
const listeners = new Set<() => void>();

/** The stored text, not its parse: `useSyncExternalStore` needs a snapshot that stays equal while nothing changed. */
function readRaw(): string | null {
  try {
    return window.localStorage.getItem(KEY) ?? window.localStorage.getItem(LEGACY_KEY);
  } catch {
    return null; // storage refused (private mode): the console's choice
  }
}

/** `null`: back to the console's choice for the chat. */
export function setChatModel(value: ChatChoice | null): void {
  try {
    window.localStorage.removeItem(LEGACY_KEY);
    if (value === null) window.localStorage.removeItem(KEY);
    else window.localStorage.setItem(KEY, serializeChoice(value));
  } catch {
    // storage refused: the choice lasts as long as nothing reads it again
  }
  listeners.forEach((listener) => listener());
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  const onStorage = (e: StorageEvent) => {
    if (e.key === KEY || e.key === LEGACY_KEY) listener();
  };
  window.addEventListener("storage", onStorage);
  return () => {
    listeners.delete(listener);
    window.removeEventListener("storage", onStorage);
  };
}

/** The PO's choice; null on the server and until the PO chooses. */
export function useChatModel(): ChatChoice | null {
  const raw = useSyncExternalStore(subscribe, readRaw, () => null);
  return useMemo(() => parseChoice(raw), [raw]);
}
