"use client";

import { useQuery } from "@tanstack/react-query";
import { READ_ONLY_TITLE } from "@/lib/account";
import { api } from "@/lib/api";
import { BRAND } from "@/lib/brand";

/*
 * Whether the signed-in account may act from the console (ADR-107): `GET /api/me`'s `can_act`, the API's own rule
 * (an admin, or the local session without a gate). A reviewer reads every page and asks René in the chat; every
 * console action is greyed with why on hover (`actionTitle`), never hidden. The API refuses those actions anyway: this
 * only spares the click. Same query as the account menu (one fetch per visit). Until the answer comes, nothing acts.
 */
export function useCanAct(): boolean {
  const me = useQuery({ queryKey: ["me"], queryFn: api.me, staleTime: Infinity });
  return me.data?.canAct ?? false;
}

/**
 * Added to a greyed console `Button`: it keeps its hover, so its title says why (the Button's own
 * `disabled:pointer-events-none` would swallow it); the click stays off (a disabled button fires none).
 */
export const READ_ONLY_HOVER = "disabled:pointer-events-auto disabled:cursor-not-allowed";

/** The console header's discreet mark for a read-only account, beside the avatar; nothing for an admin. */
export function ReadOnlyChip() {
  const me = useQuery({ queryKey: ["me"], queryFn: api.me, staleTime: Infinity });
  if (!me.data || me.data.canAct) return null;
  return (
    <span
      title={`${READ_ONLY_TITLE}: you read every page and can ask ${BRAND.name} in the chat`}
      className="rounded-full border px-2 py-0.5 text-[11px] leading-none font-medium text-muted-foreground"
    >
      Read-only
    </span>
  );
}
