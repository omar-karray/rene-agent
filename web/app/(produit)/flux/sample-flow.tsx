"use client";

import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { createLayoutStore } from "@/lib/layout-store";
import {
  SAMPLE_KEY,
  SAMPLE_OPTIONS_KEY,
  delivering,
  inModal,
  parseAfter,
  pollInterval,
  sameModel,
  type After,
  type GeneratorModel,
  type SampleSettings,
  type SampleView,
  type WriteDraft,
} from "@/lib/sample";

/*
 * « Recevoir un retour client » (ADR-109, `api/app/seedgen/sample.py`), as the Flux page drives it. The server holds
 * the flow (one at a time for the whole API); the page polls it while something runs there. The modal
 * (sample-dialog.tsx) holds every part: the settings and the prompt (« Générer ») or the tester's own text
 * (« Écrire »), the review, the delivery and the read, then, with « Lancer l'analyse », the analysis run the server
 * started (followed by its trace, as the pages show runs). Nothing is sent to the assistant's chat.
 *
 * `followed`: this tab saw the feedback on its way, so the end of the flow stays on screen here; a reload after the end
 * shows nothing by itself.
 */

/** « Après l'envoi », per browser; « Laisser non lu » until the tester picks the other. */
const afterStore = createLayoutStore<After>("flux.sample.after.v1", parseAfter, "unread");

export type SampleMode = "generate" | "write";
export type SampleFlow = ReturnType<typeof useSampleFlow>;

export function useSampleFlow() {
  const queryClient = useQueryClient();
  const query = useQuery({
    queryKey: SAMPLE_KEY,
    queryFn: api.sample,
    refetchInterval: (q) => pollInterval(q.state.data),
  });
  const view = query.data;
  // The modal is open: the PO pressed the button, or their own flow is going on (a reload mid-way).
  const [asked, setAsked] = useState(false);
  const mine = view !== undefined && inModal(view);
  const [wasMine, setWasMine] = useState(false);
  if (mine !== wasMine) {
    setWasMine(mine);
    if (mine) setAsked(true); // their flow appeared (another tab, a reload): show it; closing it stays closed
  }
  // This tab saw its feedback on its way: its end stays in the modal.
  const onItsWay = view !== undefined && view.yours && delivering(view);
  const [followed, setFollowed] = useState(false);
  if (onItsWay && !followed) setFollowed(true);

  const options = useQuery({ queryKey: SAMPLE_OPTIONS_KEY, queryFn: api.sampleOptions, enabled: asked });
  const [mode, setMode] = useState<SampleMode>("generate");
  // The settings and the model the tester changed; until then, the options' draw and default.
  const [changed, setChanged] = useState<SampleSettings | null>(null);
  const [picked, setPicked] = useState<GeneratorModel | null>(null);
  const settings = changed ?? options.data?.draw ?? null;
  const offered = options.data?.models ?? [];
  const model = (picked && offered.find((m) => sameModel(m, picked))) ?? options.data?.default ?? null;
  const [draft, setDraft] = useState<WriteDraft | null>(null);
  const after = afterStore.useLayout();

  const settle = (next: SampleView) => queryClient.setQueryData(SAMPLE_KEY, next);
  const start = useMutation({
    mutationFn: ({ s, m }: { s: SampleSettings; m: GeneratorModel }) => api.startSample(s, m),
    onSuccess: settle,
  });
  const write = useMutation({ mutationFn: api.writeSample, onSuccess: settle });
  const send = useMutation({ mutationFn: ({ text, then }: { text: string; then: After }) => api.sendSample(text, then), onSuccess: settle });
  const cancel = useMutation({ mutationFn: api.cancelSample, onSuccess: settle });
  const draw = useMutation({ mutationFn: api.drawSample, onSuccess: (next) => setChanged(next) });

  // Found: the new row is on top of the feed, with its unread dot.
  const found = view?.step === "done" ? view.feedback_id : null;
  useEffect(() => {
    if (found !== null) void queryClient.invalidateQueries({ queryKey: ["feed"] });
  }, [found, queryClient]);

  const resetErrors = () => {
    start.reset();
    write.reset();
    send.reset();
  };
  const ended = followed && view?.yours === true && view.step === "done";
  const generate = () => {
    if (!settings || !model) return;
    resetErrors();
    start.mutate({ s: settings, m: model });
  };

  return {
    view,
    open: asked,
    /** The end of the flow this tab followed: the feedback found, and the run « Lancer l'analyse » started. */
    ended,
    mode,
    setMode: (next: SampleMode) => {
      resetErrors();
      setMode(next);
    },
    options: options.data,
    optionsError: options.error,
    settings,
    setSettings: setChanged,
    model,
    setModel: setPicked,
    draft,
    setDraft,
    after,
    setAfter: (next: After) => afterStore.write(next),
    /** The header's button: the modal opens on the settings (nothing starts before « Générer » or « Relire »). */
    openModal: () => {
      resetErrors();
      setFollowed(false);
      setAsked(true);
    },
    /** « Générer », « Régénérer »: the generator writes it on the chosen model. */
    generate,
    /** « Relire »: the tester's text goes to the same review, no model. */
    submitWritten: (d: WriteDraft) => {
      resetErrors();
      write.mutate(d);
    },
    send: (text: string) => send.mutate({ text, then: after }),
    redraw: () => draw.mutate(),
    redrawing: draw.isPending,
    /** « Modifier les réglages »: the item is set aside, the settings (or the text) stay as they were. */
    backToSettings: () => {
      resetErrors();
      cancel.mutate();
    },
    /** « Réessayer » after a failure: a generated one is written again; a written one goes back to its text. */
    retry: () => {
      if (view?.item?.origin === "tester" || mode === "write") {
        resetErrors();
        cancel.mutate();
      } else generate();
    },
    /** « Annuler », « Fermer », Esc: a flow still in this person's hands is cancelled (nothing sent); one on its way goes on. */
    dismiss: () => {
      setAsked(false);
      setFollowed(false);
      resetErrors();
      const own = view?.yours && (view.step === "generating" || view.step === "review" || view.step === "error");
      if (own) cancel.mutate();
    },
    starting: start.isPending || write.isPending,
    sending: send.isPending,
    startError: start.error ?? write.error,
    sendError: send.error,
  };
}
