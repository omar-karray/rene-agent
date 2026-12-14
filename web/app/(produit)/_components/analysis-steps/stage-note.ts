"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { ChangeView } from "@/lib/changes";
import { GUIDED_KEY, type GuidedStage, type NeedRoute, type RouteChoice } from "@/lib/guided";
import { useChat } from "../chat/chat-context";

/*
 * The two-step analysis (ADR-127): a step's card waits on one feedback, in René's chat and in its panel at once (one
 * reading, two places). A change the PO makes to one of its needs, from either place, is a turn of the thread: the
 * change is applied through `/changes` in that thread (so « Pendant ce temps » never tells it again), then sent as a
 * `note` the chat's code tells back (« Noté : vous avez reformulé le besoin 2. »), with no model call. A route chosen
 * in the panel is the card's own answer: sent in the thread when one is open, else straight to the session.
 */

/** The step waiting on `feedbackId` now, and how to tell the thread a change made to one of its needs. */
export type StageNote = {
  stage: GuidedStage;
  /** Step 2: each need's route, as the card shows it. */
  routes: NeedRoute[];
  /** The conversation the change is logged in; null: no thread open, the change is a page's. */
  threadId: string | null;
  /** Tells the thread the change (`said`: the PO's message, as the thread shows it). */
  note: (view: ChangeView, n: number, said: string) => void;
  /** Step 2: the PO's route for one need, from the panel. */
  route: (choice: RouteChoice, said: string) => void;
};

/** The step's card on `feedbackId`, if the PO's session waits on one there; null otherwise. */
export function useStageNote(feedbackId: number | null): StageNote | null {
  const chat = useChat();
  const queryClient = useQueryClient();
  const live = useQuery({ queryKey: GUIDED_KEY, queryFn: api.guided, enabled: feedbackId !== null });
  const view = live.data;
  if (feedbackId === null || !view || view.status !== "waiting" || !view.stage || view.feedback_id !== feedbackId) return null;
  const assistant = chat?.assistant ?? null;
  const stage = view.stage;
  const threadOpen = assistant !== null && assistant.threadId !== null;
  return {
    stage,
    routes: view.routes ?? [],
    threadId: assistant?.threadId ?? null,
    note: (change, n, said) => {
      if (!threadOpen) return;
      void assistant.send(said, null, null, { action: "note", change_id: change.id, n });
    },
    route: (choice, said) => {
      if (threadOpen) {
        void assistant.send(said, null, null, { action: "route", feedback_id: feedbackId, stage, route: choice });
        return;
      }
      void api
        .answerStage({ feedback_id: feedbackId, stage, action: "route", route: choice })
        .then((next) => queryClient.setQueryData(GUIDED_KEY, next));
    },
  };
}
