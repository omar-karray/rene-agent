/**
 * The save machinery of what the PO writes on the bench (a grade and its comment, a question's notes): one pure
 * reducer, no React, no network, so `node --test` runs it (`autosave.test.ts`). The hook (`use-autosave.ts`) runs its
 * effects.
 *
 * One value per unit (an answer's grade and comment together, a question's three notes together): every save sends
 * the whole value, so two fields never overwrite each other. One request in flight at a time: a save asked while one
 * flies is queued, and the queue holds one request only, the latest value (coalesced); when the flight lands, the
 * queued value goes if it still differs from what the server holds. A failure keeps the draft and offers a retry. A
 * page that hides, or a unit that goes, flushes the draft at once (`flush`, sent with `keepalive`).
 */

export type SaveStatus = "idle" | "saving" | "saved" | "failed";

export type AutosaveState<V> = {
  /** What the server holds, as it last answered. */
  saved: V;
  /** What the PO sees and types. */
  draft: V;
  /** The value of the request in flight; null: none. */
  inFlight: V | null;
  /** A save was asked while one flew: the draft goes when it lands. */
  queued: boolean;
  status: SaveStatus;
  error: string | null;
};

export type AutosaveEvent<V> =
  /** The PO typed: the draft moves, nothing is sent yet. */
  | { type: "edit"; value: V }
  /** Save the draft now: a blur, a pause in typing, Cmd/Ctrl+Enter, a retry. */
  | { type: "commit" }
  /** An edit saved at once (a grade's click): `edit` then `commit`. */
  | { type: "put"; value: V }
  /** The request in flight landed: the server's value (normalised: a comment trimmed, a blank one null). */
  | { type: "succeeded"; value: V }
  | { type: "failed"; error: string }
  /** Esc: back to what the server holds. */
  | { type: "revert" }
  /** The page hides or the unit goes: the draft is sent now if it differs, even while another request flies. */
  | { type: "flush" }
  /** The server's value read again (a refetch): taken while the PO has nothing pending. */
  | { type: "external"; value: V };

/** The next state, and the value to send now (null: nothing); `keepalive`: the request must outlive the page. */
export type Step<V> = { state: AutosaveState<V>; send: V | null; keepalive: boolean };

export type Same<V> = (a: V, b: V) => boolean;

export function initial<V>(value: V): AutosaveState<V> {
  return { saved: value, draft: value, inFlight: null, queued: false, status: "idle", error: null };
}

/** Whether the PO's draft differs from what the server holds or is being sent. */
export function dirty<V>(state: AutosaveState<V>, same: Same<V>): boolean {
  return !same(state.draft, state.inFlight ?? state.saved);
}

const none = <V>(state: AutosaveState<V>): Step<V> => ({ state, send: null, keepalive: false });

function start<V>(state: AutosaveState<V>, keepalive = false): Step<V> {
  return {
    state: { ...state, inFlight: state.draft, queued: false, status: "saving", error: null },
    send: state.draft,
    keepalive,
  };
}

function commit<V>(state: AutosaveState<V>, same: Same<V>): Step<V> {
  if (state.inFlight !== null) return none({ ...state, queued: !same(state.draft, state.inFlight) });
  if (same(state.draft, state.saved)) {
    return none(state.status === "failed" ? { ...state, status: "idle", error: null } : state);
  }
  return start(state);
}

export function step<V>(state: AutosaveState<V>, event: AutosaveEvent<V>, same: Same<V>): Step<V> {
  switch (event.type) {
    case "edit":
      return none({ ...state, draft: event.value, status: state.status === "saving" ? "saving" : "idle", error: null });
    case "commit":
      return commit(state, same);
    case "put":
      return commit({ ...state, draft: event.value, error: null }, same);
    case "succeeded": {
      // The draft untouched since it was sent takes the server's normalised value.
      const untouched = state.inFlight !== null && same(state.draft, state.inFlight);
      const landed = { ...state, saved: event.value, inFlight: null, draft: untouched ? event.value : state.draft };
      if (state.queued && !same(landed.draft, event.value)) return start(landed);
      return none({ ...landed, queued: false, status: "saved", error: null });
    }
    case "failed":
      return none({ ...state, inFlight: null, queued: false, status: "failed", error: event.error });
    case "revert":
      return none({
        ...state,
        draft: state.saved,
        queued: false,
        status: state.inFlight !== null ? "saving" : "idle",
        error: null,
      });
    case "flush":
      if (!dirty(state, same)) return none(state);
      return start(state, true);
    case "external":
      if (state.inFlight !== null || state.queued) return none(state);
      if (!same(state.draft, state.saved)) return none({ ...state, saved: event.value });
      return none({ ...state, saved: event.value, draft: event.value });
  }
}
