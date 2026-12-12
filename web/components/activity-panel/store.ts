"use client";

import { useQuery } from "@tanstack/react-query";
import { isAdmin } from "@/lib/account";
import { DEFAULT_PANEL_PREFS, parsePanelPrefs, type PanelPrefs } from "@/lib/activity-panel";
import { api } from "@/lib/api";
import { createLayoutStore } from "@/lib/layout-store";

/*
 * The activity window's prefs, one per browser (`lib/activity-panel.ts`): on or off (the account menu's toggle), open
 * or folded to its strip, its size and place, the last event seen. A versioned key of its own: René's window keeps
 * `po-copilot.chat-window.v2`.
 */

const PANEL_KEY = "po-copilot.activity-panel.v1";

export const panelStore = createLayoutStore<PanelPrefs>(PANEL_KEY, parsePanelPrefs, DEFAULT_PANEL_PREFS);

/** Changes the prefs; `transient` while a drag runs (the screen follows, nothing is stored). */
export function setPanelPrefs(patch: Partial<PanelPrefs>, options?: { transient?: boolean }): void {
  panelStore.write({ ...panelStore.read(), ...patch }, options);
}

/** Whether the signed-in person is an admin (`lib/account.ts`): nobody else ever gets the window or its toggle. */
export function useIsAdmin(): boolean {
  // the same query as the account menu's: one fetch per visit
  const me = useQuery({ queryKey: ["me"], queryFn: api.me, staleTime: Infinity });
  return me.data !== undefined && isAdmin(me.data);
}
