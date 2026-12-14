"use client";

import { useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { useLocale, useT } from "@/components/locale";
import { api } from "@/lib/api";
import { routeNow, settleArgs, toSettle } from "@/lib/analysis-steps";
import type { Dictionary } from "@/lib/i18n/fr";
import { formatDayMonth, type Locale } from "@/lib/i18n/locale";
import { formatKey } from "@/lib/keys";
import type { NeedView } from "@/lib/product";
import { PoMark } from "../ai";
import { PreviewNote, useChangeFlow } from "../edit/change-dialog";
import { draftOf, RoutePicker, type RouteDraft } from "./route-picker";

/*
 * The routes card in the panel, at any time (the two-step analysis, ADR-127, board 6; owner, 2026-12-14): under every
 * need, whether or not a session runs, the same choice as the chat's step 2 (`RoutePicker`), with code's route on top
 * (`GET /analysis/routes/{feedback_id}`, no model call): « reste dans REQ-n » for a need already in a request (the
 * nearest other one beside it), the request the automated run would join it to, a new request in its own words, or
 * « Déjà possible » for a need the documentation answers. « Ranger » applies the PO's choice through `/changes` (a
 * request joined or changed, a new one written, « plus tard » or « sans suite »), previewed first: what the change
 * service refuses (`last_need`…) is said in the card, never applied. A need kept « plus tard » opens it at once, with
 * its reason in the state line; any other shows where it stands and a quiet « Ranger ». No model turn: the PO's own
 * change, heard by every screen like any other (`lib/refresh.ts`).
 */

/** Why a need waits, in one sentence: who kept it, when, and René's reason when the route was his. */
export function asideReason(need: NeedView, t: Dictionary, locale: Locale): string | null {
  const aside = need.aside;
  if (!aside || aside.choice !== "later") return null;
  const by = aside.by === "pipeline" ? "rene" : aside.by;
  return t.chat.guided.stage.aside.reason(by, formatDayMonth(aside.at, locale), aside.why);
}

/** Code's route for each need of one feedback (refreshed by every need's change: `VIEWS.routesCard`). */
export function useFeedbackRoutes(feedbackId: number, enabled = true) {
  return useQuery({
    queryKey: ["feedback-routes", feedbackId],
    queryFn: () => api.feedbackRoutes(feedbackId),
    enabled,
  });
}

/**
 * Under a need with no step's card waiting on it: where it stands (`standing`: its request's place, the
 * documentation's answer…) and « Ranger », which opens the routes card; a need « plus tard » shows the card at once.
 */
export function PanelRoute({ need, standing }: { need: NeedView; standing: ReactNode }) {
  const w = useT().chat.guided.stage;
  const waiting = toSettle(need);
  const [open, setOpen] = useState(false);
  if (waiting || open) return <AsideSettle need={need} onClose={waiting ? undefined : () => setOpen(false)} />;
  return (
    <div className="flex min-w-0 items-end justify-between gap-2">
      <div className="flex min-w-0 flex-col gap-0.5">{standing}</div>
      <Button size="xs" variant="ghost" className="shrink-0" title={w.routes.openHint} onClick={() => setOpen(true)}>
        {w.routes.open}
      </Button>
    </div>
  );
}

/** The routes card for one need: code's route on top, the PO's choice, what « Ranger » would change, « Ranger ». */
export function AsideSettle({ need, onClose }: { need: NeedView; onClose?: () => void }) {
  const t = useT();
  const w = t.chat.guided.stage;
  const routes = useFeedbackRoutes(need.feedback_id);
  const code = routes.data?.routes.find((r) => r.need === need.id) ?? null;
  const suggested = code?.suggested ?? null;
  // The PO's choice; none yet: code's route, or where the need stands while code's is read.
  const [chosen, setChosen] = useState<RouteDraft | null>(null);
  const value = chosen ?? (suggested ? draftOf(suggested) : routeNow(need));
  const flow = useChangeFlow(settleArgs(need, value));
  const yours = chosen !== null && suggested !== null && JSON.stringify(chosen) !== JSON.stringify(draftOf(suggested));
  // Its request's only need: every move out of it is refused (`last_need`), the card says so and offers none.
  const stuck = code !== null && code.alone && need.request_id !== null;
  const answered = suggested?.to === "answered";
  return (
    <div className="mt-1 flex flex-col gap-2">
      <div className="flex flex-col gap-2 rounded-md border bg-background p-2.5">
        <p className="text-xs text-muted-foreground">{w.aside.whereTo}</p>
        {stuck ? (
          <p role="note" className="text-xs text-warn">
            {w.routes.alone(formatKey("request", need.request_id ?? 0))}
          </p>
        ) : (
          <RoutePicker
            id={`settle-${need.id}`}
            kind={need.kind}
            statement={need.statement}
            suggested={suggested}
            why={answered ? need.reason : null}
            cited={answered ? need.cited : []}
            near={code?.near ?? null}
            current={need.request_id}
            byCode
            value={value}
            disabled={flow.apply.isPending}
            onChange={setChosen}
          />
        )}
        {yours && (
          <p className="flex items-center gap-1.5 text-[11px] text-muted-foreground">
            <PoMark />
            {w.yours}
          </p>
        )}
        <PreviewNote flow={flow} t={t} compact />
      </div>
      <div className="flex gap-2">
        {!stuck && (
          <Button size="xs" disabled={!flow.ready} onClick={() =>
              flow.confirm(() => {
                setChosen(null);
                onClose?.();
              })
            }
          >
            {w.aside.file}
          </Button>
        )}
        {chosen !== null && !onClose && (
          <Button size="xs" variant="ghost" disabled={flow.apply.isPending} onClick={() => setChosen(null)}>
            {t.changes.cancel}
          </Button>
        )}
        {onClose && (
          <Button size="xs" variant="ghost" disabled={flow.apply.isPending} onClick={onClose}>
            {w.routes.close}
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
