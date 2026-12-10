"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { initial, step, type AutosaveEvent, type AutosaveState, type Same } from "./autosave";

/*
 * The save machinery's effects (`autosave.ts` holds the rules): one unit of what the PO writes, saved whole. A pause
 * in typing saves it (`pauseMs`); the caller commits on blur and Cmd/Ctrl+Enter; the page hiding (`pagehide`, a
 * hidden tab) and the unit unmounting flush it with `keepalive`, so a typed comment outlives a closed tab. The server's
 * value, read again by a refetch, is taken while nothing is pending.
 */

export type Save<V> = (value: V, init: { keepalive: boolean }) => Promise<V>;

export type Autosave<V> = {
  state: AutosaveState<V>;
  /** The PO typed: the draft moves; it saves after the pause, or on commit. */
  edit: (value: V) => void;
  /** Save the draft now (a blur, Cmd/Ctrl+Enter, a retry). */
  commit: () => void;
  /** Change and save at once (a grade's click). */
  put: (value: V) => void;
  /** Back to what the server holds (Esc). */
  revert: () => void;
};

const PAUSE_MS = 1000;
const message = (e: unknown) => (e instanceof Error ? e.message : String(e));

export function useAutosave<V>({
  server,
  save,
  same,
  pauseMs = PAUSE_MS,
}: {
  /** The value as the server holds it now (the query's). */
  server: V;
  save: Save<V>;
  same: Same<V>;
  pauseMs?: number;
}): Autosave<V> {
  const [state, setState] = useState(() => initial(server));
  const current = useRef(state);
  const saver = useRef(save);
  const timer = useRef<number | null>(null);
  useEffect(() => {
    saver.current = save;
  });

  const clearTimer = () => {
    if (timer.current !== null) window.clearTimeout(timer.current);
    timer.current = null;
  };

  const dispatch = useCallback(
    function dispatch(event: AutosaveEvent<V>) {
      const next = step(current.current, event, same);
      current.current = next.state;
      setState(next.state);
      if (next.send === null) return;
      saver
        .current(next.send, { keepalive: next.keepalive })
        .then((value) => dispatch({ type: "succeeded", value }))
        .catch((e: unknown) => dispatch({ type: "failed", error: message(e) }));
    },
    [same],
  );

  const commit = useCallback(() => {
    clearTimer();
    dispatch({ type: "commit" });
  }, [dispatch]);
  const edit = useCallback(
    (value: V) => {
      dispatch({ type: "edit", value });
      clearTimer();
      timer.current = window.setTimeout(commit, pauseMs);
    },
    [dispatch, commit, pauseMs],
  );
  const put = useCallback(
    (value: V) => {
      clearTimer();
      dispatch({ type: "put", value });
    },
    [dispatch],
  );
  const revert = useCallback(() => {
    clearTimer();
    dispatch({ type: "revert" });
  }, [dispatch]);

  // The server's value read again (another tab, a refetch after a save): taken while nothing is pending.
  const serverRef = useRef(server);
  useEffect(() => {
    if (same(serverRef.current, server)) return;
    serverRef.current = server;
    dispatch({ type: "external", value: server });
  }, [server, same, dispatch]);

  // The page hides or the unit goes: what was typed is sent now, with keepalive.
  useEffect(() => {
    const flush = () => {
      clearTimer();
      dispatch({ type: "flush" });
    };
    const hidden = () => document.visibilityState === "hidden" && flush();
    window.addEventListener("pagehide", flush);
    document.addEventListener("visibilitychange", hidden);
    return () => {
      window.removeEventListener("pagehide", flush);
      document.removeEventListener("visibilitychange", hidden);
      flush();
    };
  }, [dispatch]);

  return { state, edit, commit, put, revert };
}
