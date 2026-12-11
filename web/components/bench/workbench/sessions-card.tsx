"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Layers, ListRestart, LoaderCircle, LocateFixed, Play, Plus, Settings2, Square } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { GEN_ACTION } from "@/components/generated";
import { READ_ONLY_TITLE } from "@/lib/account";
import type { Activity } from "@/lib/bench-activity";
import { onlyOf, type CellRef } from "@/lib/bench-selection";
import { DEFAULT_RUN, type RunOptions } from "@/lib/bench-sessions";
import type { Slot } from "@/lib/bench-workbench";
import { cn } from "@/lib/utils";
import { READ_ONLY_HOVER, useCanAct } from "@/app/console/_components/can-act";
import { ActivityDot } from "../activity";
import { benchApi, type Session } from "../api";
import { BENCH } from "../dictionary";
import { RunOptionsButton } from "./run-options";
import { ActionHint } from "../action-hint";

const W = BENCH.workbench.sessionsCard;

/*
 * The Sessions card (the owner's round 1, 2026-12-11), above the workbench: « Sessions for: <set> », « Edit sessions »
 * (every session of the set, `sessions-sheet.tsx`) and « New session ». Under it, one row per chat in use (A, and B once
 * it shows a session): the session's name, its model, its mode, where its run stands, and its run controls, attached to
 * it: follow, the run options (`run-options.tsx`), « Launch all », « Relaunch » of its ticked questions, « Stop ». The
 * API runs every turn (a closed tab loses nothing); each control says why it is off, shows while it works, and says
 * what failed under its row.
 */

/** What a row needs of its chat: the session, how far it ran, its conversation's length. */
export type ChatRun = {
  slot: Slot;
  session: Session;
  progress: { queued: number; running: number };
  live: Activity;
  /** Questions with a done latest answer. */
  answered: number;
  /** The conversation's turns now (conversation mode); null: a new conversation. */
  turns: number | null;
  /** The ticked questions of this chat, in the set's order. */
  cells: CellRef[];
};

export function SessionsCard({
  setName,
  count,
  runs,
  questions,
  writes,
  follow,
  onFollow,
  onNew,
  onEdit,
  onSession,
  onRelaunched,
  emptyHint,
}: {
  /** The set's name, as its card shows it. */
  setName: string;
  /** The set's sessions (null while they load). */
  count: number | null;
  runs: ChatRun[];
  questions: number;
  writes: number;
  follow: Record<Slot, boolean>;
  onFollow: (slot: Slot, on: boolean) => void;
  onNew: () => void;
  onEdit: () => void;
  /** A run made a new session (passes, a relaunch into a new one): its chat shows it. */
  onSession: (slot: Slot, id: number) => void;
  /** A chat's ticked questions went out: their ticks clear. */
  onRelaunched: (slot: Slot) => void;
  emptyHint: string;
}) {
  const canAct = useCanAct();
  return (
    <section aria-label={W.label} className="rounded-xl border bg-background">
      <header className="flex flex-wrap items-center gap-2 px-3 py-2">
        <Layers aria-hidden className="size-4 shrink-0 text-muted-foreground" />
        <h2 className="flex min-w-0 items-baseline gap-1.5 text-sm font-medium">
          {W.title}
          <span className="min-w-0 truncate font-normal" title={setName}>
            {setName}
          </span>
        </h2>
        {count !== null && <span className="font-mono text-xs text-muted-foreground tabular-nums">{W.count(count)}</span>}
        <span className="ml-auto" />
        <ActionHint hint={count === 0 ? W.editNone : W.editHint}>
          <Button size="sm" variant="outline" disabled={count === null || count === 0} className={READ_ONLY_HOVER} onClick={onEdit}>
            <Settings2 aria-hidden /> {W.edit}
          </Button>
        </ActionHint>
        <ActionHint hint={canAct ? W.newHint : READ_ONLY_TITLE}>
          <Button
            size="sm"
            variant="outline"
            disabled={!canAct}
            className={cn(!canAct && READ_ONLY_HOVER)}
            onClick={onNew}
          >
            <Plus aria-hidden /> {W.newSession}
          </Button>
        </ActionHint>
      </header>
      {runs.length > 0 ? (
        <ul className="divide-y border-t">
          {runs.map((run) => (
            <SessionRunRow
              key={`${run.slot}-${run.session.id}`}
              run={run}
              questions={questions}
              writes={writes}
              follow={follow[run.slot]}
              onFollow={(on) => onFollow(run.slot, on)}
              onSession={(id) => onSession(run.slot, id)}
              onRelaunched={() => onRelaunched(run.slot)}
            />
          ))}
        </ul>
      ) : (
        <p className="border-t px-3 py-2 text-xs text-muted-foreground">{emptyHint}</p>
      )}
    </section>
  );
}

/** « running 2 · queued 5 », else « 12/20 answered », else « nothing asked yet »; a recorded session says so. */
function runLine(run: ChatRun, questions: number): string {
  if (run.session.recorded) return W.recorded;
  const { queued, running } = run.progress;
  if (queued + running > 0) return W.running(running, queued);
  return run.answered > 0 ? W.answered(run.answered, questions) : W.nothingYet;
}

function SessionRunRow({
  run,
  questions,
  writes,
  follow,
  onFollow,
  onSession,
  onRelaunched,
}: {
  run: ChatRun;
  questions: number;
  writes: number;
  follow: boolean;
  onFollow: (on: boolean) => void;
  onSession: (id: number) => void;
  onRelaunched: () => void;
}) {
  const queryClient = useQueryClient();
  const canAct = useCanAct();
  const { session, slot, cells } = run;
  const [options, setOptions] = useState<RunOptions>(DEFAULT_RUN);
  const busy = run.progress.queued + run.progress.running > 0;
  const conversation = session.mode === "conversation";
  const refresh = (id = session.id) => {
    void queryClient.invalidateQueries({ queryKey: ["bench", "session", id] });
    void queryClient.invalidateQueries({ queryKey: ["bench", "sessions"] });
  };

  // « Launch all » (TC.32): one pass asks in this session; several start new sessions on its model, the first shown.
  const launch = useMutation({
    mutationFn: async () => {
      if (options.repeat === 1) {
        const asked = await benchApi.askAll(session.id, { limit: options.limit, writes: options.writes });
        return { skipped: asked.skipped ?? [], made: null };
      }
      const made = await benchApi.create({
        set_id: session.set_id,
        provider: session.provider,
        model: session.model,
        mode: session.mode,
        limit: options.limit,
        writes: options.writes,
        repeat: options.repeat,
        description: session.description,
      });
      return { skipped: made.skipped, made: made.sessions[0]?.id ?? null };
    },
    onSuccess: ({ made }) => {
      if (made !== null) onSession(made);
    },
    onSettled: () => refresh(),
  });
  // « Relaunch » (TC.34 part 2): this chat's ticked questions, with this session's options.
  const relaunch = useMutation({
    mutationFn: () =>
      benchApi.relaunch(session.id, {
        only: onlyOf(cells, slot),
        replay: options.replay && conversation,
        new_session: options.newSession,
        writes: options.writes,
      }),
    onSuccess: (made) => {
      onRelaunched();
      if (made.session.id !== session.id) onSession(made.session.id);
      refresh(made.session.id);
    },
  });
  const stop = useMutation({ mutationFn: () => benchApi.stop(session.id), onSettled: () => refresh() });

  const launchWhy = !canAct
    ? READ_ONLY_TITLE
    : session.recorded
      ? W.recordedNever
      : W.launchHint(options.limit, options.repeat);
  const relaunchWhy = !canAct
    ? READ_ONLY_TITLE
    : cells.length === 0
      ? W.relaunchNone(slot)
      : session.recorded && !options.newSession
        ? W.relaunchRecorded
        : W.relaunchHint(cells.length, options.newSession);
  const stopWhy = !canAct ? READ_ONLY_TITLE : busy ? W.stopHint : W.stopIdle;
  const error = launch.error ?? relaunch.error ?? stop.error;
  const retry = launch.error ? () => launch.mutate() : relaunch.error ? () => relaunch.mutate() : () => stop.mutate();
  const skipped = [...(launch.data?.skipped ?? []), ...(relaunch.data?.skipped.map((s) => `${s.question} (${s.why})`) ?? [])];
  const mode = session.recorded ? null : conversation ? W.conversation(run.turns) : BENCH.common.mode.alone;

  return (
    <li className="flex flex-wrap items-center gap-x-3 gap-y-1.5 px-3 py-2 text-xs" aria-label={W.row(slot, session.name)}>
      <span className="flex min-w-0 flex-1 items-center gap-2">
        <ActionHint hint={W.chatOf(slot)}>
          <span className="shrink-0 rounded border px-1.5 py-0.5 font-mono text-[10px] leading-none text-muted-foreground">
            {slot.toUpperCase()}
          </span>
        </ActionHint>
        <span className="min-w-0 truncate font-mono" title={session.description ?? session.name}>
          {session.name}
        </span>
        <ActionHint hint={W.modelFixed}>
          <span className="hidden min-w-0 truncate font-mono text-[11px] text-muted-foreground sm:inline">
            {session.provider} · {session.model}
          </span>
        </ActionHint>
        {mode && <span className="shrink-0 text-muted-foreground">{mode}</span>}
        <span className="flex shrink-0 items-center gap-1.5 text-muted-foreground tabular-nums" aria-live="polite">
          <ActivityDot activity={run.live} />
          {runLine(run, questions)}
        </span>
      </span>
      <span className="flex shrink-0 items-center gap-1">
        <ActionHint hint={follow ? W.followOn : W.followOff} wrap>
          <Button
            size="sm"
            variant={follow ? "secondary" : "ghost"}
            aria-pressed={follow}
            aria-label={W.follow(slot)}
            disabled={session.recorded}
            onClick={() => onFollow(!follow)}
          >
            <LocateFixed aria-hidden /> {W.followShort}
          </Button>
        </ActionHint>
        <RunOptionsButton value={options} onChange={setOptions} name={session.name} questions={questions} writes={writes} conversation={conversation} />
        <ActionHint hint={launchWhy}>
          <Button
            size="sm"
            className={cn(GEN_ACTION, READ_ONLY_HOVER)}
            disabled={!canAct || session.recorded || launch.isPending}
            onClick={() => launch.mutate()}
          >
            {launch.isPending ? <LoaderCircle className="animate-spin" aria-hidden /> : <Play aria-hidden />}
            {W.launch}
            {options.limit !== null && ` · ${options.limit}`}
            {options.repeat > 1 && ` ×${options.repeat}`}
          </Button>
        </ActionHint>
        <ActionHint hint={relaunchWhy}>
          <Button
            size="sm"
            variant="outline"
            className={READ_ONLY_HOVER}
            disabled={!canAct || cells.length === 0 || (session.recorded && !options.newSession) || relaunch.isPending}
            onClick={() => relaunch.mutate()}
          >
            {relaunch.isPending ? <LoaderCircle className="animate-spin" aria-hidden /> : <ListRestart aria-hidden />}
            {W.relaunch}
            {cells.length > 0 && <span className="font-mono tabular-nums">{cells.length}</span>}
          </Button>
        </ActionHint>
        <ActionHint hint={stopWhy}>
          <Button
            size="sm"
            variant="outline"
            className={READ_ONLY_HOVER}
            disabled={!canAct || !busy || stop.isPending}
            onClick={() => stop.mutate()}
          >
            <Square className="fill-current" aria-hidden /> {W.stop}
          </Button>
        </ActionHint>
      </span>
      {error && (
        <p className="flex w-full items-center gap-2 text-bad" role="alert">
          {error.message}
          <Button size="xs" variant="outline" disabled={!canAct} onClick={retry}>
            {W.retry}
          </Button>
        </p>
      )}
      {!error && skipped.length > 0 && <p className="w-full text-warn">{W.skipped(skipped)}</p>}
      {!error && relaunch.data && (
        <p className="w-full text-muted-foreground">{W.queued(relaunch.data.queued, relaunch.data.followed.length, relaunch.data.session.name)}</p>
      )}
    </li>
  );
}
