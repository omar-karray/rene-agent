"use client";

import { useEffect, useRef } from "react";
import { isTyping } from "@/components/workspace/two-panes";

/*
 * The feed's keys, as a mail client's (design-2/flux/spec.md § 5): `j`/`k` move the cursor, Shift extends the
 * selection, `o` (or Enter off a button) opens, `u` toggles read (Shift: the whole view read), `x` checks, `a` sends
 * the checked to René's analysis, `/` searches, `?` tells them all. Never while typing, never with a modifier other
 * than Shift, never under a modal (a dialog, a menu): the same guard as the panes' `[` and `]`.
 */

export type FeedKeyActions = {
  move: (step: 1 | -1, extend: boolean) => void;
  open: () => void;
  toggleRead: () => void;
  markViewRead: () => void;
  check: () => void;
  analyse: () => void;
  search: () => void;
  help: () => void;
};

/** Whether a key event belongs to something else: a field, a modal dialog, a menu, a link or button Enter clicks. */
function elsewhere(event: KeyboardEvent): boolean {
  if (event.defaultPrevented || event.metaKey || event.ctrlKey || event.altKey || isTyping(event.target)) return true;
  const target = event.target instanceof Element ? event.target : null;
  return target?.closest('[aria-modal="true"], [role="menu"], [role="listbox"]') != null;
}

export function useFeedKeys(actions: FeedKeyActions, enabled: boolean): void {
  const latest = useRef(actions);
  useEffect(() => {
    latest.current = actions;
  });
  useEffect(() => {
    if (!enabled) return;
    function onKey(event: KeyboardEvent) {
      if (elsewhere(event)) return;
      const a = latest.current;
      const key = event.key;
      const run = (action: () => void) => {
        event.preventDefault();
        action();
      };
      if (key === "j" || key === "J") run(() => a.move(1, event.shiftKey));
      else if (key === "k" || key === "K") run(() => a.move(-1, event.shiftKey));
      else if (key === "o") run(a.open);
      else if (key === "Enter") {
        // Enter on a row, a button or a link is theirs (the row's click opens it already)
        const target = event.target instanceof Element ? event.target : null;
        if (!target?.closest("button, a[href], [role='button']")) run(a.open);
      } else if (key === "u") run(a.toggleRead);
      else if (key === "U") run(a.markViewRead);
      else if (key === "x") run(a.check);
      else if (key === "a") run(a.analyse);
      else if (key === "/") run(a.search);
      else if (key === "?") run(a.help);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [enabled]);
}
