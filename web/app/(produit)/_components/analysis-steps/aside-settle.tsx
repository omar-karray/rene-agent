"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { useLocale, useT } from "@/components/locale";
import { settleArgs, toSettle } from "@/lib/analysis-steps";
import { useApply } from "@/lib/changes";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatDayMonth, type Locale } from "@/lib/i18n/locale";
import type { NeedView } from "@/lib/product";
import { useShowDone } from "../edit/done";
import { RoutePicker, type RouteDraft } from "./route-picker";

/*
 * « n besoin(s) à traiter » (the two-step analysis, ADR-127, board 6): a need kept « plus tard » waits in its feedback,
 * with its reason (« Gardé pour plus tard par René le 13 déc. : aucune demande proche. »). The PO places it from the
 * panel without René: the same route as the chat's step 2 (`RoutePicker`), then « Ranger » applies it (`/changes`: a
 * request joined, a new one written, or « sans suite »); no model turn. « Traiter avec René » is the state line's.
 */

/** Why a need waits, in one sentence: who kept it, when, and René's reason when the route was his. */
export function asideReason(need: NeedView, t: Dictionary, locale: Locale): string | null {
  const aside = need.aside;
  if (!aside || aside.choice !== "later") return null;
  const by = aside.by === "pipeline" ? "rene" : aside.by;
  return t.chat.guided.stage.aside.reason(by, formatDayMonth(aside.at, locale), aside.why);
}

export function AsideSettle({ need }: { need: NeedView }) {
  const t = useT();
  const w = t.chat.guided.stage;
  const apply = useApply();
  const showDone = useShowDone();
  const [route, setRoute] = useState<RouteDraft | null>(null);
  const args = settleArgs(need, route);
  return (
    <div className="mt-1 flex flex-col gap-2">
      <div className="flex flex-col gap-2 rounded-md border bg-background p-2.5">
        <p className="text-xs text-muted-foreground">{w.aside.whereTo}</p>
        <RoutePicker
          id={`settle-${need.id}`}
          kind={need.kind}
          statement={need.statement}
          value={route}
          disabled={apply.isPending}
          onChange={setRoute}
        />
      </div>
      <div className="flex gap-2">
        <Button
          size="xs"
          disabled={args === null || apply.isPending}
          onClick={() =>
            args &&
            apply.mutate(args, {
              onSuccess: (view) => {
                showDone(view);
                setRoute(null);
              },
            })
          }
        >
          {w.aside.file}
        </Button>
        {route !== null && (
          <Button size="xs" variant="ghost" disabled={apply.isPending} onClick={() => setRoute(null)}>
            {t.changes.cancel}
          </Button>
        )}
      </div>
    </div>
  );
}

/** The panel's « Traiter avec René » and the reason of the first need to settle, for its state line. */
export function useAsideLine(needs: readonly NeedView[]): string | null {
  const t = useT();
  const locale = useLocale();
  const first = needs.find(toSettle);
  return first ? asideReason(first, t, locale) : null;
}
