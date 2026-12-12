"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { analysisRuns } from "@/lib/analysis-run";
import {
  LIVE_POLL_MS,
  IDLE_LIVE,
  LANDING_MAX_MS,
  giveUp,
  guidedFailed,
  nextLive,
  readingFields,
  revealAt,
  runFollow,
  type LiveState,
  type Revealed,
  type RevealedNeed,
} from "@/lib/feedback-panel";
import { GUIDED_KEY, GUIDED_READING_KEY } from "@/lib/guided";
import { formatKey } from "@/lib/keys";
import { DEFAULT_RATE } from "@/lib/reveal";
import { useRunTrace } from "@/lib/run-trace";
import { analyseCommand } from "@/lib/sample";
import { useChat } from "./chat/chat-context";
import { useReducedMotion } from "./chat/use-reveal";

/*
 * The analysis reaching the open feedback (spec § 4), with what exists today and no API change:
 * - René reads it in the chat (a guided step: « Analyser » here, or `/analyser FB-n` there): the chat's turn sets
 *   `GUIDED_READING_KEY` on its `status`, clears it and refetches the detail on its `answer`; the guided view
 *   (`GET /analysis/guided`) then says whether he could read it (`read_failed`, `reread_failed`).
 * - An analysis run reads it (the console, the Studio): while `GET /analysis/run` runs and the feedback is unread, its
 *   trace's `save_readings` steps refetch the detail; a poll every 2 s stands in when the trace is not live (a run of
 *   another process). It stops at the run's end.
 * The decisions are pure (lib/feedback-panel.ts `nextLive`, `runFollow`); this hook only wires them to the queries.
 */

/** The detail's facts the live state reads: whether it is read, and when it was fetched. */
export type DetailClock = { analysed: boolean; dataAt: number };

export function useFeedbackLive(id: number, detail: DetailClock | null): LiveState {
  const queryClient = useQueryClient();
  const reading = useQuery<number | null>({
    queryKey: GUIDED_READING_KEY,
    queryFn: () => null,
    initialData: null,
    staleTime: Infinity,
  });
  const run = useQuery({ queryKey: ["analysis-run"], queryFn: analysisRuns.status });
  const analysed = detail?.analysed ?? false;
  const running = run.data?.running === true;
  const runId = running && !analysed ? (run.data?.run_id ?? null) : null;

  const refetch = useCallback(() => {
    void queryClient.invalidateQueries({ queryKey: ["feedback", id] });
  }, [queryClient, id]);
  const trace = useRunTrace(runId, () => {
    refetch();
    void queryClient.invalidateQueries({ queryKey: ["analysis-run"] });
  });
  const follow = runFollow({ running, analysed, traceLost: trace.lost });

  // Each reading the run saves may be this one's: the detail is read again.
  const saves = trace.events.filter((e) => e.type === "node_end" && e.node === "save_readings").length;
  useEffect(() => {
    if (saves > 0) refetch();
  }, [saves, refetch]);
  // No live trace: the detail and the run's state, every 2 s, until it is read or the run ends.
  useEffect(() => {
    if (follow !== "poll") return;
    const timer = setInterval(() => {
      refetch();
      void queryClient.invalidateQueries({ queryKey: ["analysis-run"] });
    }, LIVE_POLL_MS);
    return () => clearInterval(timer);
  }, [follow, refetch, queryClient]);

  // The state, moved on during render from what the queries say (it settles: `nextLive` keeps an unchanged state).
  const [live, setLive] = useState<LiveState>(IDLE_LIVE);
  const guided = useQuery({ queryKey: GUIDED_KEY, queryFn: api.guided, enabled: live.source === "guided" });
  const next = nextLive(live, {
    guided: reading.data === id,
    run: follow !== "none",
    analysed,
    dataAt: detail?.dataAt ?? 0,
    guidedAt: guided.dataUpdatedAt,
    guidedFailed: guidedFailed(guided.data, id),
  });
  if (next !== live) setLive(next);

  // A landing whose refetches never come gives up.
  useEffect(() => {
    if (live.phase !== "landing") return;
    const timer = setTimeout(() => setLive(giveUp), LANDING_MAX_MS);
    return () => clearTimeout(timer);
  }, [live.phase]);
  return live;
}

/**
 * The landed reading revealed at the chat's pace (lib/typing.ts fields, `DEFAULT_RATE` characters a second), from the
 * moment it landed (`key`); null once whole, or at once when the PO asked for less motion.
 */
export function useReadingReveal(key: number | null, needs: readonly RevealedNeed[]): Revealed | null {
  const reduced = useReducedMotion();
  const fields = useMemo(() => readingFields(needs), [needs]);
  const total = fields.reduce((sum, f) => sum + f.len, 0);
  const [clock, setClock] = useState<{ key: number | null; budget: number }>({ key: null, budget: 0 });
  useEffect(() => {
    if (key === null || reduced) return;
    let frame = 0;
    let start: number | null = null;
    const step = (now: number) => {
      start ??= now;
      const budget = ((now - start) / 1000) * DEFAULT_RATE;
      setClock({ key, budget });
      if (budget < total) frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [key, reduced, total]);
  if (key === null || reduced) return null;
  const revealed = revealAt(fields, clock.key === key ? clock.budget : 0);
  return revealed.done ? null : revealed;
}

/**
 * « Analyser » / « Réanalyser » / « Décider avec René » / « Réessayer »: René's guided analysis on this feedback, in
 * the chat, by the path the chat already takes (`/analyser FB-n`, as Flux's « Recevoir un retour client »). A feedback
 * read already: René asks first whether to read it again. Null outside René's window.
 */
export function useAnalyseFeedback(id: number): (() => void) | null {
  const chat = useChat();
  return useMemo(() => (chat ? () => chat.ask(analyseCommand(formatKey("feedback", id))) : null), [chat, id]);
}
