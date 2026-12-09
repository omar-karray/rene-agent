"use client";

import { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { GUIDED_KEY } from "@/lib/guided";
import { SAMPLE_KEY, handOff, inModal, inPane, pollInterval, type SampleView } from "@/lib/sample";

/*
 * « Recevoir un retour client » (ADR-109, `api/app/seedgen/sample.py`), as the Flux page drives it. The server holds
 * the flow (one at a time for the whole API); the page polls it while something runs there, and shows each part
 * where it belongs: the writing and the review in a modal (sample-dialog.tsx), the delivery and the read in the right
 * pane (sample-pane.tsx), then the guided analysis started on the new feedback (guided-panel.tsx, by code: the
 * hand-off below, never the model).
 *
 * `followed`: this tab saw the feedback on its way (it sent it, or found it travelling after a reload), so the end of
 * the flow hands off to the guided analysis here; a reload after the end starts nothing by itself.
 */

type Callbacks = {
  /** The feedback is on its way: the right pane shows its progress. */
  onDelivering: () => void;
  /** Ingest saved it: the guided analysis starts on it (its key), in René's chat. */
  onFound: (feedbackKey: string) => void;
};

export type SampleFlow = ReturnType<typeof useSampleFlow>;

export function useSampleFlow({ onDelivering, onFound }: Callbacks) {
  const queryClient = useQueryClient();
  const query = useQuery({
    queryKey: SAMPLE_KEY,
    queryFn: api.sample,
    refetchInterval: (q) => pollInterval(q.state.data),
  });
  const view = query.data;
  // The PO pressed the button: the modal opens at once, before the server answers (and shows a refusal there).
  const [asked, setAsked] = useState(false);
  // This tab saw the feedback on its way: the end of the flow hands off to the guided analysis here.
  const followed = useRef(false);

  const settle = (next: SampleView) => queryClient.setQueryData(SAMPLE_KEY, next);
  const start = useMutation({ mutationFn: api.startSample, onSuccess: settle });
  const send = useMutation({
    mutationFn: api.sendSample,
    onSuccess: (next) => {
      settle(next);
      setAsked(false); // the modal closes into the right pane
    },
  });
  const cancel = useMutation({ mutationFn: api.cancelSample, onSuccess: settle });

  const callbacks = useRef({ onDelivering, onFound });
  useEffect(() => {
    callbacks.current = { onDelivering, onFound };
  });

  const delivering = view !== undefined && inPane(view);
  useEffect(() => {
    if (!delivering) return;
    followed.current = true;
    callbacks.current.onDelivering();
  }, [delivering]);

  const done = view?.step === "done" ? view.feedback_id : null;
  useEffect(() => {
    if (done === null) return;
    const found = handOff(view, followed.current);
    followed.current = false;
    if (found === null) return;
    void queryClient.invalidateQueries({ queryKey: ["feed"] }); // the new row, on top, with its unread dot
    void queryClient.invalidateQueries({ queryKey: GUIDED_KEY });
    callbacks.current.onFound(found);
  }, [done, view, queryClient]);

  const open = asked || (view !== undefined && inModal(view));

  return {
    view,
    open,
    /** « Recevoir un retour client », « Régénérer », « Réessayer ». */
    receive: () => {
      setAsked(true);
      start.mutate();
    },
    send: (text: string) => send.mutate(text),
    /** « Annuler », Esc: nothing is sent. A flow that is not this person's is left alone. */
    dismiss: () => {
      setAsked(false);
      start.reset();
      send.reset();
      const own = view?.yours && (view.step === "generating" || view.step === "review" || view.step === "error");
      if (own) cancel.mutate();
    },
    starting: start.isPending,
    sending: send.isPending,
    startError: start.error,
    sendError: send.error,
  };
}
