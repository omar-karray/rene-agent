"use client";

/**
 * A bench session's page (ADR-120, plan §4.3): its data, its polling and its actions, fed to the pure view
 * (`components/bench/session/session-layout.tsx`). While a turn of the session is queued or running, the session and
 * its turns are read again every second (live in the chat), and stop being read when it ends; its score and the
 * open turn's trace follow. Every action invalidates what it changes; an action refused by the API says why.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { benchApi, type Grading, type Notes } from "@/components/bench/api";
import { BENCH } from "@/components/bench/dictionary";
import { isLive, latestTurnOf } from "@/components/bench/session/chat-model";
import { SessionLayout, type OpenTurn } from "@/components/bench/session/session-layout";
import { useCanAct } from "../../_components/can-act";
import { QueryError } from "../../_components/status";
import { RelaunchDialog } from "./relaunch-dialog";

const W = BENCH.session;
const LIVE_MS = 1000;

export function SessionPage({ id }: { id: number }) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const canAct = useCanAct();
  const [openAnswer, setOpenAnswer] = useState<number | null>(null);

  const detail = useQuery({
    queryKey: ["bench", "session", id],
    queryFn: () => benchApi.session(id),
    refetchInterval: (q) => (isLive(q.state.data) ? LIVE_MS : false),
  });
  const live = isLive(detail.data);
  const turns = useQuery({ queryKey: ["bench", "turns", id], queryFn: () => benchApi.turns(id), refetchInterval: live ? LIVE_MS : false });
  const score = useQuery({ queryKey: ["bench", "score", id], queryFn: () => benchApi.score(id), refetchInterval: live ? 3 * LIVE_MS : false });
  const grades = useQuery({ queryKey: ["bench", "grades"], queryFn: benchApi.grades, staleTime: Infinity });
  const openTurn = turns.data?.turns.find((t) => t.id === openAnswer) ?? null;
  const followed = useQuery({
    queryKey: ["bench", "trace", openAnswer],
    queryFn: () => benchApi.trace(openAnswer as number),
    enabled: openAnswer !== null,
    refetchInterval: openTurn?.status === "running" ? LIVE_MS : false,
  });

  // The session just ended: its last turns and its score are read once more.
  useEffect(() => {
    if (!live) void queryClient.invalidateQueries({ queryKey: ["bench", "turns", id] });
    if (!live) void queryClient.invalidateQueries({ queryKey: ["bench", "score", id] });
  }, [live, id, queryClient]);

  const refresh = () => void queryClient.invalidateQueries({ queryKey: ["bench"] });
  const describe = useMutation({ mutationFn: (body: { name?: string; description?: string }) => benchApi.describe(id, body), onSuccess: refresh });
  const askAll = useMutation({ mutationFn: () => benchApi.askAll(id), onSuccess: refresh });
  const stop = useMutation({ mutationFn: () => benchApi.stop(id), onSuccess: refresh });
  const remove = useMutation({
    mutationFn: () => benchApi.remove(id),
    onSuccess: () => {
      refresh();
      router.push("/console/bench");
    },
  });
  const grade = useMutation({ mutationFn: (a: { answerId: number; body: Grading }) => benchApi.grade(id, a.answerId, a.body), onSuccess: refresh });
  const notes = useMutation({ mutationFn: (n: { questionId: string; body: Notes }) => benchApi.notes(id, n.questionId, n.body), onSuccess: refresh });
  const ask = useMutation({ mutationFn: (questionId: string) => benchApi.ask(id, questionId), onSuccess: refresh });
  const mutations = [describe, askAll, stop, remove, grade, notes, ask];
  const failed = mutations.find((m) => m.error)?.error ?? null;

  if (detail.error) return <QueryError error={detail.error} />;
  if (!detail.data || !turns.data) return <Skeleton className="h-96 w-full" />;
  const data = detail.data;

  const open: OpenTurn | null = openTurn && {
    turn: openTurn,
    followed: followed.data,
    askable: askableWhy(data.session.recorded, data.questions.find((q) => q.id === openTurn.question_id)?.pending ?? null),
    actions: {
      onClose: () => setOpenAnswer(null),
      onGrade: (body) => grade.mutate({ answerId: openTurn.id, body }),
      onNotes: (body) => notes.mutate({ questionId: openTurn.question_id, body }),
      onAskAgain: () => ask.mutate(openTurn.question_id),
    },
  };

  return (
    <div className="space-y-2">
      {failed && <p className="text-sm text-bad">{failed.message}</p>}
      <SessionLayout
        detail={data}
        turns={turns.data.turns}
        score={score.data}
        scale={grades.data ?? []}
        canAct={canAct}
        busy={mutations.some((m) => m.isPending)}
        exportUrl={(format) => benchApi.exportUrl(id, format)}
        selection={<RelaunchDialog session={data.session} canAct={canAct} />}
        header={{
          onDescribe: (body) => describe.mutate(body),
          onAskAll: () => askAll.mutate(),
          onStop: () => stop.mutate(),
          onRemove: () => {
            if (window.confirm(W.actions.confirmRemove(data.session.name))) remove.mutate();
          },
        }}
        open={open}
        onOpenAnswer={setOpenAnswer}
        onOpenQuestion={(questionId) => setOpenAnswer(latestTurnOf(turns.data.turns, questionId)?.id ?? null)}
      />
    </div>
  );
}

/** Why a question cannot be asked again now: a recorded session, or the question already queued or running. */
function askableWhy(recorded: boolean, pending: string | null): string | null {
  if (recorded) return W.actions.recordedHint;
  return pending ? W.panel.already(pending) : null;
}
