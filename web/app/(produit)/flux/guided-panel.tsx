"use client";

import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2, Pause, Play, SkipForward, Sparkles, X } from "lucide-react";
import { useLocale, useT } from "@/components/locale";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Pane } from "@/components/workspace/pane";
import { api } from "@/lib/api";
import { invalidateAfterWrite, type DecisionAction } from "@/lib/changes";
import {
  GUIDED_KEY,
  canStart,
  progressShare,
  resumesItself,
  tallyItems,
  type GuidedAction,
  type GuidedNote,
  type GuidedView,
} from "@/lib/guided";
import { formatDuration } from "@/lib/i18n/locale";
import { ProposalCard } from "../_components/chat/proposal-card";
import { RefChip } from "../_components/chat/refs";
import { ErrorNote } from "../_components/error-note";
import { Num } from "../_components/text";
import { useElapsed } from "../_components/working-note";

/*
 * « Analyser avec René » (P7, G10): the guided analysis in Flux's right pane, in place of the backlog while it is open.
 * René reads the unread feedback one by one and proposes where each need goes (a saved request, or a new one he
 * writes); each proposal is P3's card, and nothing changes until the PO answers it. The panel's buttons
 * (`POST /analysis/guided/…`) and René's chat (`/analyser`, TC.37) move the same session: code starts it, never the
 * model. A step from the chat refreshes this panel (`GUIDED_KEY`), and the other way round.
 *
 * One step at a time: « Commencer », an answer, « Passer » or « Reprendre » runs the session until it waits for the PO
 * again (a few model calls, synchronous), while the panel says René is working. A `quiet` pause (a step passed over a
 * few feedback with nothing to propose) is resumed at once by the panel, unless the PO asked to stop meanwhile.
 * Closing the panel leaves the session where it is: it lives on the server (`guided-analysis` thread).
 */

type Move = "start" | "resume" | "skip" | "stop";

type Props = {
  id: string;
  collapsible: boolean;
  collapsed: boolean;
  onToggle: () => void;
  onClose: () => void;
  /**
   * A feedback that just arrived (« Recevoir un retour client », ADR-109): the panel starts the session on it at once,
   * as « Commencer » would, read before the other unread ones; `onStarted` clears it. A session that waits is shown
   * as it is.
   */
  startOn?: number | null;
  onStarted?: () => void;
};

export function GuidedPanel({ id, collapsible, collapsed, onToggle, onClose, startOn = null, onStarted }: Props) {
  const t = useT();
  const g = t.flux.guided;
  const queryClient = useQueryClient();
  const session = useQuery({ queryKey: GUIDED_KEY, queryFn: api.guided });
  // The PO asked to stop while a step ran: the next quiet pause is not resumed by itself.
  const [halted, setHalted] = useState(false);

  // Each step may have read feedback, written proposals and applied the PO's answer: those screens go stale.
  const settle = (view: GuidedView) => {
    queryClient.setQueryData(GUIDED_KEY, view);
    if (view.status === "waiting") setHalted(false); // the session holds on the proposal anyway
    void invalidateAfterWrite(queryClient, "proposal");
    void queryClient.invalidateQueries({ queryKey: ["feed"] });
  };
  const move = useMutation({
    mutationFn: ({ kind, first }: { kind: Move; first?: number }): Promise<GuidedView> => {
      const proposal = session.data?.proposal_id ?? null;
      if (kind === "start") return api.startGuided(first);
      if (kind === "resume" || proposal === null) return api.resumeGuided();
      return api.decideGuided(proposal, kind);
    },
    onSuccess: settle,
  });
  const answer = useMutation({
    mutationFn: ({ proposal, action, title }: { proposal: number; action: GuidedAction; title?: string }) =>
      api.decideGuided(proposal, action, title),
    onSuccess: settle,
  });

  const view = session.data;
  const working = move.isPending || answer.isPending;
  const auto = resumesItself(view, halted);
  useEffect(() => {
    // Once per quiet pause: a failed resume (409, the server down) waits for the PO's « Reprendre ».
    if (auto && !working && !move.isError) move.mutate({ kind: "resume" });
  }, [auto, working, move]);

  const run = (kind: Move, first?: number) => {
    if (kind === "start" || kind === "resume") setHalted(false);
    if (kind === "stop") setHalted(true);
    move.mutate({ kind, first });
  };

  // The feedback that just arrived: code presses « Commencer » on it, once (never the model).
  const fresh = startOn !== null && view !== undefined && !working ? startOn : null;
  useEffect(() => {
    if (fresh === null || view === undefined) return;
    onStarted?.();
    if (view.status === "idle" || view.status === "done") move.mutate({ kind: "start", first: fresh });
  }, [fresh, view, onStarted, move]);
  const left = view?.status === "waiting" || view?.status === "paused" ? (view.progress?.left ?? 0) : (view?.unread ?? 0);

  return (
    <Pane
      id={id}
      label={g.title}
      title={g.title}
      icon={Sparkles}
      side="right"
      count={view ? left : null}
      countLabel={view ? g.left(left) : null}
      actions={
        <Button
          variant="ghost"
          size="icon-sm"
          aria-label={g.close}
          title={g.closeHint}
          onClick={onClose}
          className="text-muted-foreground hover:text-foreground"
        >
          <X aria-hidden />
        </Button>
      }
      collapsible={collapsible}
      collapsed={collapsed}
      onToggle={onToggle}
      labels={t.common.panes}
      shortcut="]"
    >
      <div className="flex flex-col gap-4 p-4 pb-24">
        {session.isPending ? (
          <PanelSkeleton />
        ) : session.isError ? (
          <ErrorNote error={session.error} />
        ) : (
          <>
            {view && view.progress && view.status !== "idle" && <Progress view={view} />}
            {working || auto ? (
              <Working halted={halted} onHalt={() => setHalted(true)} />
            ) : (
              view && (
                <Body
                  view={view}
                  halted={halted}
                  onMove={run}
                  onDecide={(proposal, action, title) => answer.mutateAsync({ proposal, action, title })}
                />
              )
            )}
            {move.isError && <ErrorNote error={move.error} byStatus={{ 409: g.busy }} />}
            {view && <Tally view={view} />}
            {view && <Seen view={view} />}
          </>
        )}
      </div>
    </Pane>
  );
}

/** What the session waits for: « Commencer », a proposal with « Passer » and « Arrêter », a pause, or the end. */
function Body({
  view,
  halted,
  onMove,
  onDecide,
}: {
  view: GuidedView;
  halted: boolean;
  onMove: (kind: Move) => void;
  onDecide: (proposal: number, action: DecisionAction, title?: string) => Promise<unknown>;
}) {
  const t = useT();
  const g = t.flux.guided;
  if (view.status === "waiting" && view.proposal_id !== null) {
    const proposal = view.proposal_id;
    return (
      <section className="flex flex-col gap-3" aria-label={g.current}>
        <Current view={view} />
        <ProposalCard
          key={proposal}
          proposalId={proposal}
          onDecide={(action, title) => onDecide(proposal, action, title)}
        />
        <div className="flex flex-wrap items-center gap-2">
          <Button size="sm" variant="outline" title={g.skipHint} onClick={() => onMove("skip")}>
            <SkipForward aria-hidden />
            {g.skip}
          </Button>
          <Button size="sm" variant="ghost" title={g.stopHint} onClick={() => onMove("stop")}>
            <Pause aria-hidden />
            {g.stop}
          </Button>
        </div>
      </section>
    );
  }
  if (view.status === "paused" && view.pause) {
    // A quiet pause the PO stopped is her stop: said as one. Shown otherwise only when its resume failed.
    const reason = view.pause.reason === "quiet" && halted ? "po" : view.pause.reason;
    return (
      <section className="flex flex-col gap-3">
        {view.feedback_id !== null && <Current view={view} />}
        <div className="flex flex-col gap-1 rounded-md border bg-muted/40 px-3 py-2 text-sm" role="status">
          <p>{g.paused[reason]}</p>
          {reason === "provider" && view.pause.detail && (
            <p className="text-xs text-muted-foreground" lang="en">
              {t.common.technicalDetail} {view.pause.detail}
            </p>
          )}
        </div>
        <Button size="sm" className="self-start" onClick={() => onMove("resume")}>
          <Play aria-hidden />
          {g.resume}
        </Button>
      </section>
    );
  }
  return (
    <section className="flex flex-col gap-3">
      <p className="text-sm text-muted-foreground">{view.status === "done" ? g.done : g.intro}</p>
      <p className="text-sm">{g.unread(view.unread)}</p>
      {canStart(view) && (
        <Button size="sm" className="self-start" onClick={() => onMove("start")}>
          <Sparkles aria-hidden />
          {view.status === "done" ? g.restart : g.start}
        </Button>
      )}
    </section>
  );
}

/** The feedback being analysed (its key opens it in the side panel), its proposal's place, and what it left. */
function Current({ view }: { view: GuidedView }) {
  const g = useT().flux.guided;
  if (view.feedback_id === null) return null;
  return (
    <div className="flex flex-col gap-1.5">
      <p className="flex flex-wrap items-center gap-2 text-sm">
        <span className="text-xs text-muted-foreground">{g.current}</span>
        <RefChip value={{ type: "feedback", id: view.feedback_id }} />
        {view.step > 0 && <Num className="ml-auto text-xs text-muted-foreground">{g.step(view.step, view.steps)}</Num>}
      </p>
      <Notes notes={view.notes} />
    </div>
  );
}

function Notes({ notes }: { notes: readonly GuidedNote[] }) {
  const g = useT().flux.guided;
  if (notes.length === 0) return null;
  return (
    <ul className="flex flex-col gap-0.5 text-xs text-muted-foreground">
      {notes.map((note) => (
        <li key={note}>{g.notes[note]}</li>
      ))}
    </ul>
  );
}

/** « Retour 3 sur 12 » and a thin bar: code's count, neutral ink. */
function Progress({ view }: { view: GuidedView }) {
  const g = useT().flux.guided;
  const progress = view.progress;
  if (!progress) return null;
  const share = progressShare(progress);
  return (
    <div className="flex flex-col gap-1.5">
      <Num className="text-xs text-muted-foreground">{g.progress(progress.taken, progress.total)}</Num>
      <div
        role="progressbar"
        aria-label={g.progressLabel}
        aria-valuemin={0}
        aria-valuemax={progress.total}
        aria-valuenow={progress.taken}
        className="h-1 overflow-hidden rounded-full bg-muted"
      >
        <div className="h-full rounded-full bg-foreground/60 transition-[width]" style={{ width: `${share * 100}%` }} />
      </div>
    </div>
  );
}

/** René at work on a step: what runs, the time it takes, and « Arrêter après ce retour ». */
function Working({ halted, onHalt }: { halted: boolean; onHalt: () => void }) {
  const locale = useLocale();
  const g = useT().flux.guided;
  const seconds = useElapsed();
  return (
    <div
      role="status"
      aria-live="polite"
      className="flex flex-col gap-1.5 rounded-md border border-info-line bg-info-subtle px-3 py-2 text-sm text-info"
    >
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <Loader2 className="size-4 animate-spin" aria-hidden />
        <span className="font-medium">{g.working}</span>
        <span aria-hidden>
          <Num className="text-xs">{formatDuration(Math.max(seconds, 1), locale)}</Num>
        </span>
      </div>
      <p className="text-xs">{g.workingNote}</p>
      {halted ? (
        <p className="text-xs opacity-80">{g.stopping}</p>
      ) : (
        <Button size="xs" variant="ghost" className="self-start" onClick={onHalt}>
          <Pause aria-hidden />
          {g.stopAfter}
        </Button>
      )}
    </div>
  );
}

/** The PO's decisions over the session, by outcome: counts code keeps. */
function Tally({ view }: { view: GuidedView }) {
  const g = useT().flux.guided;
  const items = tallyItems(view.tally);
  if (items.length === 0) return null;
  return (
    <p className="flex flex-wrap items-center gap-x-2 gap-y-1 border-t pt-3 text-xs text-muted-foreground">
      <span className="font-medium text-foreground">{g.tallyLabel}</span>
      {items.map(({ outcome, n }, i) => (
        <Num key={outcome}>
          {i > 0 && "· "}
          {g.tally[outcome](n)}
        </Num>
      ))}
    </p>
  );
}

/** The last feedback the session took (the current one aside), each with its proposals and notes. */
function Seen({ view }: { view: GuidedView }) {
  const g = useT().flux.guided;
  const seen = view.seen.filter((s) => s.feedback_id !== view.feedback_id);
  if (seen.length === 0) return null;
  return (
    <section className="flex flex-col gap-2">
      <h3 className="text-xs font-medium text-muted-foreground">{g.seen}</h3>
      <ul className="flex flex-col gap-2">
        {seen.map((s) => (
          <li key={s.feedback_id} className="flex flex-col gap-0.5">
            <p className="flex flex-wrap items-center gap-2 text-sm">
              <RefChip value={{ type: "feedback", id: s.feedback_id }} />
              <Num className="text-xs text-muted-foreground">{g.proposals(s.proposals)}</Num>
            </p>
            <Notes notes={s.notes} />
          </li>
        ))}
      </ul>
    </section>
  );
}

function PanelSkeleton() {
  const g = useT().flux.guided;
  return (
    <div className="flex flex-col gap-3" role="status">
      <span className="sr-only">{g.loading}</span>
      <Skeleton className="h-4 w-2/3" />
      <Skeleton className="h-24 w-full" />
    </div>
  );
}
